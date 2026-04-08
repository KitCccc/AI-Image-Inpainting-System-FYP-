import json
import os
from datetime import datetime

import openai
from fastapi import FastAPI, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session as DBSession

from config import UPLOAD_DIR
from db import Session, Iteration, get_db, init_db
from modules.llm import analyze_image, refine_prompt, refine_text_to_image_prompt
from modules.inpainting import generate as inpainting_generate, generate_from_text
from modules.evaluator import evaluate

app = FastAPI(title="LLM Inpainting API")


@app.exception_handler(openai.RateLimitError)
async def rate_limit_handler(request: Request, exc: openai.RateLimitError):
    return JSONResponse(
        status_code=429,
        content={"detail": "API quota exhausted — please wait a moment and try again."},
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


@app.on_event("startup")
def on_startup():
    init_db()


def _image_url(path):
    if not path:
        return None
    try:
        rel = os.path.relpath(path, UPLOAD_DIR).replace(os.sep, '/')
        return f"/uploads/{rel}"
    except ValueError:
        # Path on a different drive (Windows); return raw path
        return path


_ASPECT_KW = "[Keep the Aspect Ratio unchange]"


def _inject_aspect_kw(prompt: str) -> str:
    """Append the aspect-ratio keyword if not already present."""
    if "Keep the Aspect Ratio" not in prompt:
        return prompt.rstrip(" ,") + f", {_ASPECT_KW}"
    return prompt


def _parse_suggestions(value):
    """Safely parse the suggestions field — always returns a list."""
    if not value:
        return []
    try:
        result = json.loads(value)
        return result if isinstance(result, list) else []
    except (json.JSONDecodeError, ValueError):
        return []


# ---------------------------------------------------------------------------
# Session routes
# ---------------------------------------------------------------------------

@app.post("/api/sessions")
def create_session(db: DBSession = Depends(get_db)):
    session = Session()
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"session_id": session.id}


@app.get("/api/sessions")
def list_sessions(db: DBSession = Depends(get_db)):
    sessions = db.query(Session).order_by(Session.created_at.desc()).all()
    return [
        {
            "session_id": s.id,
            "created_at": s.created_at.isoformat(),
            "original_image_url": _image_url(s.original_image_path),
        }
        for s in sessions
    ]


@app.get("/api/sessions/{session_id}/history")
def get_history(session_id: str, db: DBSession = Depends(get_db)):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return [
        {
            "iteration_id": it.id,
            "created_at": it.created_at.isoformat(),
            "user_prompt": it.user_prompt,
            "refined_prompt": it.refined_prompt,
            "suggestions": _parse_suggestions(it.suggestions),
            "result_image_url": _image_url(it.result_image_path),
            "quality_score": it.quality_score,
            "aesthetic_score": it.aesthetic_score,
            "evaluation_feedback": it.evaluation_feedback,
        }
        for it in session.iterations
    ]


# ---------------------------------------------------------------------------
# AI Pipeline routes
# ---------------------------------------------------------------------------

@app.post("/api/sessions/{session_id}/analyze")
async def analyze(
    session_id: str,
    original_image: UploadFile = File(...),
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if not original_image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    contents = await original_image.read()
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image exceeds 10MB limit")

    session_dir = os.path.join(UPLOAD_DIR, session_id)
    os.makedirs(session_dir, exist_ok=True)
    image_path = os.path.join(session_dir, "original.png")
    with open(image_path, "wb") as f:
        f.write(contents)

    session.original_image_path = image_path
    db.commit()

    analysis = analyze_image(image_path)
    return {
        "session_id": session_id,
        "context": analysis.get("context", ""),
        "suggestions": analysis.get("suggestions", []),
    }


@app.post("/api/sessions/{session_id}/refine")
async def refine(
    session_id: str,
    user_prompt: str = Form(...),
    context: str = Form(""),
    masked_image: UploadFile = File(None),
    reference_images: list[UploadFile] = File(default=[]),
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session or not session.original_image_path:
        raise HTTPException(status_code=404, detail="Session not found or image not uploaded")

    session_dir = os.path.join(UPLOAD_DIR, session_id)

    masked_image_path = None
    if masked_image is not None:
        masked_contents = await masked_image.read()
        if masked_contents:
            os.makedirs(session_dir, exist_ok=True)
            masked_image_path = os.path.join(session_dir, "masked_region.png")
            with open(masked_image_path, "wb") as f:
                f.write(masked_contents)

    reference_image_paths = []
    for i, ref_img in enumerate(reference_images[:3]):
        ref_contents = await ref_img.read()
        if ref_contents:
            os.makedirs(session_dir, exist_ok=True)
            ref_path = os.path.join(session_dir, f"refine_ref_{i}.png")
            with open(ref_path, "wb") as f:
                f.write(ref_contents)
            reference_image_paths.append(ref_path)

    result = refine_prompt(
        session.original_image_path,
        _inject_aspect_kw(user_prompt),
        context,
        masked_image_path,
        reference_image_paths or None,
    )
    return {
        "refined_prompt": result.get("refined_prompt", user_prompt),
        "suggestions": result.get("suggestions", []),
    }


@app.post("/api/sessions/{session_id}/generate")
async def generate(
    session_id: str,
    refined_prompt: str = Form(...),
    user_prompt: str = Form(...),
    context: str = Form(""),
    mask_image: UploadFile = File(...),
    reference_images: list[UploadFile] = File(default=[]),
    model: str = Form("nano-banana-2"),
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session or not session.original_image_path:
        raise HTTPException(status_code=404, detail="Session not found or image not uploaded")

    session_dir = os.path.join(UPLOAD_DIR, session_id)
    os.makedirs(session_dir, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")

    mask_contents = await mask_image.read()
    mask_path = os.path.join(session_dir, f"mask_{timestamp}.png")
    with open(mask_path, "wb") as f:
        f.write(mask_contents)

    reference_image_paths = []
    for i, ref_img in enumerate(reference_images[:3]):
        ref_contents = await ref_img.read()
        if ref_contents:
            ref_path = os.path.join(session_dir, f"ref_{timestamp}_{i}.png")
            with open(ref_path, "wb") as f:
                f.write(ref_contents)
            reference_image_paths.append(ref_path)

    result_path = inpainting_generate(
        session.original_image_path,
        mask_path,
        _inject_aspect_kw(refined_prompt),
        reference_image_paths or None,
        session_dir,
        model,
    )

    iteration = Iteration(
        session_id=session_id,
        user_prompt=user_prompt,
        refined_prompt=refined_prompt,
        suggestions=json.dumps([]),
        mask_image_path=mask_path,
        reference_image_path=json.dumps(reference_image_paths) if reference_image_paths else None,
        result_image_path=result_path,
        quality_score=None,
        aesthetic_score=None,
        evaluation_feedback=None,
    )
    db.add(iteration)
    db.commit()
    db.refresh(iteration)

    return {
        "iteration_id": iteration.id,
        "session_id": session_id,
        "created_at": iteration.created_at.isoformat(),
        "user_prompt": iteration.user_prompt,
        "refined_prompt": iteration.refined_prompt,
        "suggestions": iteration.suggestions,
        "result_image_url": _image_url(result_path),
        "quality_score": iteration.quality_score,
        "aesthetic_score": iteration.aesthetic_score,
        "evaluation_feedback": iteration.evaluation_feedback,
    }


@app.post("/api/sessions/{session_id}/iterations/{iteration_id}/evaluate")
def evaluate_iteration(
    session_id: str,
    iteration_id: str,
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    iteration = (
        db.query(Iteration)
        .filter(Iteration.id == iteration_id, Iteration.session_id == session_id)
        .first()
    )
    if not iteration:
        raise HTTPException(status_code=404, detail="Iteration not found")

    result = evaluate(
        session.original_image_path,
        iteration.result_image_path,
        iteration.refined_prompt,
    )

    iteration.quality_score = result.get("quality_score")
    iteration.aesthetic_score = result.get("aesthetic_score")
    iteration.evaluation_feedback = result.get("feedback")
    db.commit()

    return {
        "quality_score": iteration.quality_score,
        "aesthetic_score": iteration.aesthetic_score,
        "feedback": iteration.evaluation_feedback,
    }


# ---------------------------------------------------------------------------
# Text-to-image routes
# ---------------------------------------------------------------------------

@app.post("/api/refine-text-prompt")
async def refine_text_prompt(
    user_prompt: str = Form(...),
    reference_images: list[UploadFile] = File(default=[]),
):
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
    t2i_refine_dir = os.path.join(UPLOAD_DIR, "t2i_refine", timestamp)

    reference_image_paths = []
    for i, ref_img in enumerate(reference_images[:3]):
        ref_contents = await ref_img.read()
        if ref_contents:
            os.makedirs(t2i_refine_dir, exist_ok=True)
            ref_path = os.path.join(t2i_refine_dir, f"reference_{i}.png")
            with open(ref_path, "wb") as f:
                f.write(ref_contents)
            reference_image_paths.append(ref_path)

    result = refine_text_to_image_prompt(_inject_aspect_kw(user_prompt), reference_image_paths or None)
    return {
        "refined_prompt": result.get("refined_prompt", user_prompt),
        "suggestions": result.get("suggestions", []),
    }


@app.post("/api/text-to-image")
async def text_to_image(
    prompt: str = Form(...),
    reference_images: list[UploadFile] = File(default=[]),
    model: str = Form("nano-banana-2"),
):
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
    t2i_dir = os.path.join(UPLOAD_DIR, "t2i", timestamp)
    os.makedirs(t2i_dir, exist_ok=True)

    reference_image_paths = []
    for i, ref_img in enumerate(reference_images[:3]):
        ref_contents = await ref_img.read()
        if ref_contents:
            ref_path = os.path.join(t2i_dir, f"reference_{i}.png")
            with open(ref_path, "wb") as f:
                f.write(ref_contents)
            reference_image_paths.append(ref_path)

    result_path = generate_from_text(_inject_aspect_kw(prompt), reference_image_paths or None, t2i_dir, model)
    return {"result_image_url": _image_url(result_path)}

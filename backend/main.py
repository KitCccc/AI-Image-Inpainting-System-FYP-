import json
import os
from datetime import datetime

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from config import UPLOAD_DIR
from db import Session, Iteration, get_db, init_db
from modules.llm import analyze_image, refine_prompt
from modules.inpainting import generate as inpainting_generate
from modules.evaluator import evaluate

app = FastAPI(title="LLM Inpainting API")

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

    context = analyze_image(image_path)
    return {"session_id": session_id, "context": context}


class RefineRequest(BaseModel):
    user_prompt: str
    context: str = ""


@app.post("/api/sessions/{session_id}/refine")
def refine(
    session_id: str,
    body: RefineRequest,
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session or not session.original_image_path:
        raise HTTPException(status_code=404, detail="Session not found or image not uploaded")

    result = refine_prompt(
        session.original_image_path,
        body.user_prompt,
        body.context,
    )
    return {
        "refined_prompt": result.get("refined_prompt", body.user_prompt),
        "suggestions": result.get("suggestions", []),
    }


@app.post("/api/sessions/{session_id}/generate")
async def generate(
    session_id: str,
    refined_prompt: str = Form(...),
    user_prompt: str = Form(...),
    context: str = Form(""),
    mask_image: UploadFile = File(...),
    reference_image: UploadFile = File(None),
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

    reference_image_path = None
    if reference_image is not None:
        ref_contents = await reference_image.read()
        if ref_contents:
            reference_image_path = os.path.join(session_dir, f"ref_{timestamp}.png")
            with open(reference_image_path, "wb") as f:
                f.write(ref_contents)

    result_path = inpainting_generate(
        session.original_image_path,
        mask_path,
        refined_prompt,
        reference_image_path,
        session_dir,
    )

    iteration = Iteration(
        session_id=session_id,
        user_prompt=user_prompt,
        refined_prompt=refined_prompt,
        suggestions=json.dumps([]),
        mask_image_path=mask_path,
        reference_image_path=reference_image_path,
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

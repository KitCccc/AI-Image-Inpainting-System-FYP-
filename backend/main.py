import io
import json
import os
import uuid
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
            "original_image_url": (
                f"/uploads/{os.path.relpath(s.original_image_path, UPLOAD_DIR).replace(os.sep, '/')}"
                if s.original_image_path else None
            ),
        }
        for s in sessions
    ]


@app.get("/api/sessions/{session_id}/history")
def get_history(session_id: str, db: DBSession = Depends(get_db)):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    def image_url(path):
        if not path:
            return None
        return f"/uploads/{os.path.relpath(path, UPLOAD_DIR).replace(os.sep, '/')}"

    return [
        {
            "iteration_id": it.id,
            "created_at": it.created_at.isoformat(),
            "user_prompt": it.user_prompt,
            "refined_prompt": it.refined_prompt,
            "suggestions": it.suggestions,
            "result_image_url": image_url(it.result_image_path),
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
    image: UploadFile = File(...),
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Save uploaded image
    session_dir = os.path.join(UPLOAD_DIR, session_id)
    os.makedirs(session_dir, exist_ok=True)
    image_path = os.path.join(session_dir, "original.png")
    contents = await image.read()
    with open(image_path, "wb") as f:
        f.write(contents)

    # Update session record
    session.original_image_path = image_path
    db.commit()

    # Analyze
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
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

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
    prompt: str = Form(...),
    mask: UploadFile = File(...),
    reference_image: UploadFile = File(None),
    db: DBSession = Depends(get_db),
):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    session_dir = os.path.join(UPLOAD_DIR, session_id)
    os.makedirs(session_dir, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")

    # Save mask
    mask_contents = await mask.read()
    mask_path = os.path.join(session_dir, f"mask_{timestamp}.png")
    with open(mask_path, "wb") as f:
        f.write(mask_contents)

    # Save reference image if provided
    reference_image_path = None
    if reference_image is not None:
        ref_contents = await reference_image.read()
        if ref_contents:
            reference_image_path = os.path.join(session_dir, f"ref_{timestamp}.png")
            with open(reference_image_path, "wb") as f:
                f.write(ref_contents)

    # Run inpainting
    result_path = inpainting_generate(
        session.original_image_path,
        mask_path,
        prompt,
        reference_image_path,
        session_dir,
    )

    # Run evaluation
    eval_result = evaluate(
        session.original_image_path,
        result_path,
        prompt,
    )

    # Persist iteration
    iteration = Iteration(
        session_id=session_id,
        user_prompt=prompt,
        refined_prompt=prompt,
        suggestions=json.dumps([]),
        mask_image_path=mask_path,
        reference_image_path=reference_image_path,
        result_image_path=result_path,
        quality_score=eval_result.get("quality_score"),
        aesthetic_score=eval_result.get("aesthetic_score"),
        evaluation_feedback=eval_result.get("feedback"),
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
        "suggestions": json.loads(iteration.suggestions) if iteration.suggestions else [],
        "mask_image_path": iteration.mask_image_path,
        "reference_image_path": iteration.reference_image_path,
        "result_image_path": iteration.result_image_path,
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

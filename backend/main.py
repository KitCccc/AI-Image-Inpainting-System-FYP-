import os
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session as DBSession

from config import UPLOAD_DIR
from db import Session, Iteration, get_db, init_db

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

import uuid
from datetime import datetime
from sqlalchemy import create_engine, Column, String, Float, Text, DateTime, ForeignKey
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker

from config import DATABASE_URL


class Base(DeclarativeBase):
    pass


class Session(Base):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime, default=datetime.utcnow)
    original_image_path = Column(String, nullable=True)

    iterations = relationship("Iteration", back_populates="session", order_by="Iteration.created_at")


class Iteration(Base):
    __tablename__ = "iterations"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("sessions.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    user_prompt = Column(String, nullable=False)
    refined_prompt = Column(String, nullable=True)
    suggestions = Column(Text, nullable=True)  # JSON-encoded list[str]
    mask_image_path = Column(String, nullable=True)
    reference_image_path = Column(String, nullable=True)
    result_image_path = Column(String, nullable=True)
    quality_score = Column(Float, nullable=True)
    aesthetic_score = Column(Float, nullable=True)
    evaluation_feedback = Column(Text, nullable=True)

    session = relationship("Session", back_populates="iterations")


engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

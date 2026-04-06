import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from db import Base, Session, Iteration


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def test_create_session(db_session):
    s = Session(original_image_path="/uploads/test/original.png")
    db_session.add(s)
    db_session.commit()
    assert s.id is not None
    assert s.created_at is not None


def test_create_iteration_links_to_session(db_session):
    s = Session(original_image_path="/uploads/test/original.png")
    db_session.add(s)
    db_session.commit()

    it = Iteration(
        session_id=s.id,
        user_prompt="add a sunset",
    )
    db_session.add(it)
    db_session.commit()

    assert it.id is not None
    assert it.session_id == s.id
    assert it.quality_score is None


def test_iteration_stores_scores(db_session):
    s = Session(original_image_path="/uploads/test/original.png")
    db_session.add(s)
    db_session.commit()

    it = Iteration(
        session_id=s.id,
        user_prompt="add a sunset",
        quality_score=8.5,
        aesthetic_score=7.9,
        evaluation_feedback="Looks good.",
    )
    db_session.add(it)
    db_session.commit()
    db_session.refresh(it)

    assert it.quality_score == 8.5
    assert it.aesthetic_score == 7.9

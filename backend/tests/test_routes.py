import os
import sys
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db import Base, get_db
from main import app

TEST_DB_URL = "sqlite:///:memory:"
test_engine = create_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
Base.metadata.create_all(bind=test_engine)


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def test_create_session_returns_id():
    response = client.post("/api/sessions")
    assert response.status_code == 200
    data = response.json()
    assert "session_id" in data
    assert len(data["session_id"]) > 0


def test_list_sessions_returns_list():
    client.post("/api/sessions")
    response = client.get("/api/sessions")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_history_returns_empty_for_new_session():
    session_resp = client.post("/api/sessions")
    sid = session_resp.json()["session_id"]
    response = client.get(f"/api/sessions/{sid}/history")
    assert response.status_code == 200
    assert response.json() == []


def test_history_returns_404_for_unknown_session():
    response = client.get("/api/sessions/nonexistent-id/history")
    assert response.status_code == 404

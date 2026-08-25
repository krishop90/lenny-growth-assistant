"""Smoke test for API contracts using FastAPI TestClient.

The agent is monkeypatched (no live model / vector calls) and only the
relational tables are created on in-memory SQLite, so these tests validate
request/response contracts and error handling in isolation."""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    from app import agent, main
    from app.database import Base, ChatSession, Message, engine

    # create only the relational tables (pgvector table is Postgres-only)
    Base.metadata.create_all(engine, tables=[ChatSession.__table__, Message.__table__])

    monkeypatch.setattr(main, "init_db", lambda: None)
    monkeypatch.setattr(agent, "run", lambda message, provider=None, history=None: {
        "content": "stub answer", "citations": [], "artifact": None,
        "intent": "qa", "provider": "ollama", "latency_ms": 5})
    monkeypatch.setattr(agent, "provider_reachable", lambda provider=None: True)
    return TestClient(main.app)


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_session_flow(client):
    r = client.post("/api/sessions", json={"title": "t"})
    assert r.status_code == 201
    sid = r.json()["id"]

    r = client.post(f"/api/sessions/{sid}/chat", json={"message": "hi"})
    assert r.status_code == 200
    assert r.json()["message"]["content"] == "stub answer"


def test_missing_session_404(client):
    r = client.post("/api/sessions/does-not-exist/chat", json={"message": "hi"})
    assert r.status_code == 404


def test_validation_error(client):
    r = client.post("/api/sessions", json={"title": "t"})
    sid = r.json()["id"]
    r = client.post(f"/api/sessions/{sid}/chat", json={"message": ""})
    assert r.status_code == 422

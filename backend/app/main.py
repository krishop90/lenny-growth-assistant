"""FastAPI app: sessions, chat, health. Clear contracts + structured errors."""
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import agent
from .config import get_settings
from .database import ChatSession, Message, SessionLocal, init_db
from .logging_conf import setup_logging
from .schemas import (ChatRequest, ChatResponse, HealthOut, MessageOut,
                      SessionCreate, SessionDetail, SessionOut)

setup_logging()
log = logging.getLogger("api")
settings = get_settings()

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
        log.info("db initialised", extra={"event": "startup"})
    except Exception as e:  # noqa
        log.error(f"db init failed: {e}", extra={"event": "startup_error"})
    yield


app = FastAPI(title="Lenny Growth Assistant API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/api/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)):
    db_ok = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:  # noqa
        db_ok = f"error: {e}"
    return HealthOut(
        status="ok", database=db_ok, provider=settings.llm_provider,
        model=agent.active_model(), llm_reachable=agent.provider_reachable())


@app.get("/api/config")
def config():
    return {"provider": settings.llm_provider,
            "model": agent.active_model(),
            "available_providers": ["ollama", "groq", "anthropic"]}


@app.post("/api/sessions", response_model=SessionOut, status_code=201)
def create_session(body: SessionCreate, db: Session = Depends(get_db)):
    s = ChatSession(user_id=body.user_id, title=body.title or "New chat",
                    provider=settings.llm_provider)
    db.add(s); db.commit(); db.refresh(s)
    return s


@app.get("/api/sessions", response_model=list[SessionOut])
def list_sessions(db: Session = Depends(get_db)):
    return db.query(ChatSession).order_by(ChatSession.updated_at.desc()).all()


@app.get("/api/sessions/{session_id}", response_model=SessionDetail)
def get_session(session_id: str, db: Session = Depends(get_db)):
    s = db.get(ChatSession, session_id)
    if not s:
        raise HTTPException(404, "Session not found")
    return s


@app.delete("/api/sessions/{session_id}", status_code=204)
def delete_session(session_id: str, db: Session = Depends(get_db)):
    s = db.get(ChatSession, session_id)
    if not s:
        raise HTTPException(404, "Session not found")
    db.delete(s); db.commit()


@app.post("/api/sessions/{session_id}/chat", response_model=ChatResponse)
def chat(session_id: str, body: ChatRequest, db: Session = Depends(get_db)):
    s = db.get(ChatSession, session_id)
    if not s:
        raise HTTPException(404, "Session not found")

    # Build history from prior turns (text only) BEFORE saving the new message,
    # capped to the last 8 turns to bound tokens for small local models.
    prior = (db.query(Message)
             .filter(Message.session_id == session_id)
             .order_by(Message.created_at)
             .all())
    history = [{"role": m.role, "content": m.content[:4000]}
               for m in prior if m.role in ("user", "assistant")][-8:]

    db.add(Message(session_id=session_id, role="user", content=body.message))
    db.commit()

    try:
        result = agent.run(body.message, provider=body.provider, history=history)
    except agent.ProviderError as e:
        raise HTTPException(503, str(e))
    except Exception as e:  # noqa
        log.error(f"agent failure: {e}", extra={"event": "agent_error"})
        raise HTTPException(500, "Internal error while generating the answer")

    msg = Message(session_id=session_id, role="assistant", content=result["content"],
                  citations=result["citations"], artifact=result["artifact"])
    db.add(msg)
    if s.title == "New chat":
        s.title = body.message[:60]
    db.commit(); db.refresh(msg)

    return ChatResponse(
        message=MessageOut.model_validate(msg), intent=result["intent"],
        provider=result["provider"], latency_ms=result["latency_ms"])

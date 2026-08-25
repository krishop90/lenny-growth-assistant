"""Request/response contracts with validation."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class Citation(BaseModel):
    ref: int
    episode_title: str
    source: str
    url: Optional[str] = None
    snippet: str


class Artifact(BaseModel):
    type: Literal["markdown", "html"]
    title: str
    content: str


class SessionCreate(BaseModel):
    user_id: Optional[str] = None
    title: Optional[str] = Field(default="New chat", max_length=200)


class SessionOut(BaseModel):
    id: str
    title: str
    provider: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    citations: Optional[list[Citation]] = None
    artifact: Optional[Artifact] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SessionDetail(SessionOut):
    messages: list[MessageOut] = []


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    provider: Optional[Literal["anthropic", "ollama", "groq"]] = None  # optional per-request override


class ChatResponse(BaseModel):
    message: MessageOut
    intent: str
    provider: str
    latency_ms: int


class HealthOut(BaseModel):
    status: str
    database: str
    provider: str
    model: str
    llm_reachable: bool


class ErrorOut(BaseModel):
    error: str
    detail: Optional[str] = None

from pydantic import BaseModel, Field
from typing import Optional


# ── Ingest ──────────────────────────────────────────────────────────────────

class IngestResponse(BaseModel):
    message: str
    collection: str
    chunks_stored: int
    session_id: str


# ── Chat ────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    session_id: str = Field(..., description="Unique session ID for conversation memory")
    collection_id: Optional[str] = Field(
        default=None,
        description="Optional Qdrant collection suffix for per-session PDF isolation"
    )


class ChatResponse(BaseModel):
    answer: str
    session_id: str
    sources: list[str] = Field(default_factory=list)


# ── Health ───────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    version: str
    qdrant: str
    llm_model: str

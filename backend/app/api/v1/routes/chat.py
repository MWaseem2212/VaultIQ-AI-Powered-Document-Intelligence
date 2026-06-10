from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
import json

from app.models.schemas import ChatRequest
from app.services.rag_service import stream_rag_response, clear_history
from app.core.config import get_settings
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)
settings = get_settings()


@router.post("/chat", tags=["Chat"])
async def chat(request: ChatRequest):
    """
    SSE streaming chat endpoint.

    - Retrieves relevant chunks from Qdrant using the session's collection
    - Injects conversation history from SQLite (multi-turn memory)
    - Streams Groq LLM tokens as Server-Sent Events (SSE)
    - Final SSE event contains source document references

    SSE format:
        data: <token>\\n\\n
        data: [SOURCES] <source1> ;; <source2>\\n\\n
        data: [DONE]\\n\\n
    """
    if not request.collection_id:
        raise HTTPException(
            status_code=400,
            detail="collection_id is required. Upload documents first via /ingest.",
        )

    logger.info(
        f"Chat request | session={request.session_id} | "
        f"collection={request.collection_id} | question='{request.question[:60]}...'"
    )

    async def event_generator():
        try:
            async for token in stream_rag_response(
                question=request.question,
                session_id=request.session_id,
                collection_name=request.collection_id,
            ):
                # Sources marker is sent as a special SSE event
                if token.startswith("||SOURCES||"):
                    sources_raw = token.replace("||SOURCES||", "")
                    sources_list = sources_raw.split(";;") if sources_raw else []
                    yield f"data: [SOURCES] {json.dumps(sources_list)}\n\n"
                else:
                    # Escape newlines in token for valid SSE
                    safe_token = token.replace("\n", "\\n")
                    yield f"data: {safe_token}\n\n"

            yield "data: [DONE]\n\n"

        except Exception as e:
            logger.error(f"Streaming error for session {request.session_id}: {e}")
            yield f"data: [ERROR] {str(e)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


@router.delete("/chat/{session_id}", tags=["Chat"])
async def clear_chat_history(session_id: str):
    """
    Clear conversation history for a session.
    Call this when user starts a new chat.
    """
    clear_history(session_id)
    return {"message": f"History cleared for session: {session_id}"}

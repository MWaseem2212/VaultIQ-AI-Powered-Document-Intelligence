from fastapi import APIRouter
from app.models.schemas import HealthResponse
from app.core.config import get_settings
from app.services.vector_service import check_qdrant_health

router = APIRouter()
settings = get_settings()


@router.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """
    Health check endpoint.
    Returns status of the API, Qdrant connection, and configured LLM model.
    """
    qdrant_status = check_qdrant_health()
    return HealthResponse(
        status="ok" if qdrant_status == "ok" else "degraded",
        version=settings.APP_VERSION,
        qdrant=qdrant_status,
        llm_model=settings.GROQ_MODEL,
    )

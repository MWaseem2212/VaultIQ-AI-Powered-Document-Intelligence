from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router
from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.vector_service import get_embedding_model, get_qdrant_client

logger = get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup: pre-load the embedding model and verify Qdrant connection.
    Shutdown: nothing to clean up (connections are stateless).
    """
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")

    # Pre-load embedding model into memory at startup (avoids cold-start on first request)
    logger.info("Pre-loading embedding model...")
    get_embedding_model()

    # Verify Qdrant is reachable
    logger.info("Verifying Qdrant connection...")
    try:
        client = get_qdrant_client()
        client.get_collections()
        logger.info("Qdrant connection OK")
    except Exception as e:
        logger.warning(f"Qdrant not reachable at startup: {e}. Will retry on first request.")

    logger.info("DocuMind AI backend ready.")
    yield
    logger.info("DocuMind AI backend shutting down.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered document intelligence — RAG over your PDFs",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allows Streamlit frontend to call FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all v1 routes
app.include_router(router)


@app.get("/", tags=["Root"])
async def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }
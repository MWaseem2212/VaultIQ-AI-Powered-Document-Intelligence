from langchain_qdrant import QdrantVectorStore
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

# ── Singleton embedding model (loaded once at startup) ──────────────────────
_embedding_model: HuggingFaceEmbeddings | None = None
_qdrant_client: QdrantClient | None = None


def get_embedding_model() -> HuggingFaceEmbeddings:
    global _embedding_model
    if _embedding_model is None:
        logger.info(f"Loading embedding model: {settings.EMBEDDING_MODEL}")
        _embedding_model = HuggingFaceEmbeddings(
            model_name=settings.EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
        )
    return _embedding_model


def get_qdrant_client() -> QdrantClient:
    global _qdrant_client
    if _qdrant_client is None:
        logger.info(f"Connecting to Qdrant at {settings.QDRANT_HOST}:{settings.QDRANT_PORT}")
        _qdrant_client = QdrantClient(
            host=settings.QDRANT_HOST,
            port=settings.QDRANT_PORT,
        )
    return _qdrant_client


def ensure_collection(collection_name: str) -> None:
    """Create Qdrant collection if it doesn't exist."""
    client = get_qdrant_client()
    existing = [c.name for c in client.get_collections().collections]

    if collection_name not in existing:
        # all-MiniLM-L6-v2 produces 384-dim vectors
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=384, distance=Distance.COSINE),
        )
        logger.info(f"Created Qdrant collection: '{collection_name}'")
    else:
        logger.info(f"Qdrant collection already exists: '{collection_name}'")


def upsert_documents(chunks: list[Document], collection_name: str) -> int:
    """Embed and upsert document chunks into Qdrant. Returns chunk count."""
    ensure_collection(collection_name)
    embeddings = get_embedding_model()

    vectorstore = QdrantVectorStore(
        client=get_qdrant_client(),
        collection_name=collection_name,
        embedding=embeddings,
    )
    vectorstore.add_documents(chunks)
    logger.info(f"Upserted {len(chunks)} chunks into '{collection_name}'")
    return len(chunks)


def get_retriever(collection_name: str):
    """Return a LangChain retriever for the given Qdrant collection."""
    ensure_collection(collection_name)
    embeddings = get_embedding_model()

    vectorstore = QdrantVectorStore(
        client=get_qdrant_client(),
        collection_name=collection_name,
        embedding=embeddings,
    )
    return vectorstore.as_retriever(
        search_type="similarity",
        search_kwargs={"k": settings.RETRIEVER_K},
    )


def check_qdrant_health() -> str:
    """Returns 'ok' or an error string — used by health endpoint."""
    try:
        client = get_qdrant_client()
        client.get_collections()
        return "ok"
    except Exception as e:
        logger.error(f"Qdrant health check failed: {e}")
        return f"error: {e}"

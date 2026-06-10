import uuid
from fastapi import APIRouter, UploadFile, File, HTTPException
from typing import List

from app.models.schemas import IngestResponse
from app.services.pdf_service import load_pdf_from_bytes, split_documents
from app.services.vector_service import upsert_documents
from app.core.config import get_settings
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)
settings = get_settings()

ALLOWED_CONTENT_TYPES = {"application/pdf"}
MAX_FILE_SIZE_MB = 50


@router.post("/ingest", response_model=IngestResponse, tags=["Ingest"])
async def ingest_pdfs(files: List[UploadFile] = File(...)):
    """
    Upload one or more PDF files.
    - Loads and chunks each PDF
    - Embeds chunks using HuggingFace sentence-transformers
    - Stores vectors in Qdrant (self-hosted)
    - Returns a session_id tied to this upload's Qdrant collection
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    # Each upload creates a unique collection so users don't pollute each other
    session_id = str(uuid.uuid4())
    collection_name = f"{settings.QDRANT_COLLECTION}_{session_id.replace('-', '_')}"

    all_chunks = []

    for upload in files:
        # Validate content type
        if upload.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=415,
                detail=f"'{upload.filename}' is not a PDF. Only PDF files are accepted.",
            )

        file_bytes = await upload.read()

        # Validate file size
        size_mb = len(file_bytes) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            raise HTTPException(
                status_code=413,
                detail=f"'{upload.filename}' exceeds {MAX_FILE_SIZE_MB}MB limit.",
            )

        logger.info(f"Processing file: {upload.filename} ({size_mb:.2f} MB)")

        try:
            docs = load_pdf_from_bytes(file_bytes, upload.filename)
            chunks = split_documents(docs)
            all_chunks.extend(chunks)
        except Exception as e:
            logger.error(f"Failed to process {upload.filename}: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to process '{upload.filename}': {str(e)}",
            )

    if not all_chunks:
        raise HTTPException(status_code=422, detail="No text could be extracted from uploaded PDFs.")

    try:
        chunks_stored = upsert_documents(all_chunks, collection_name)
    except Exception as e:
        logger.error(f"Qdrant upsert failed: {e}")
        raise HTTPException(status_code=500, detail=f"Vector store error: {str(e)}")

    logger.info(f"Ingestion complete. session_id={session_id}, chunks={chunks_stored}")

    return IngestResponse(
        message=f"Successfully processed {len(files)} file(s).",
        collection=collection_name,
        chunks_stored=chunks_stored,
        session_id=session_id,
    )

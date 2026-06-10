from fastapi import APIRouter
from app.api.v1.routes import health, ingest, chat

router = APIRouter(prefix="/api/v1")

router.include_router(health.router)
router.include_router(ingest.router)
router.include_router(chat.router)

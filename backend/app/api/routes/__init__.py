"""Aggregated API router."""

from fastapi import APIRouter

from backend.app.api.routes.audio import router as audio_router
from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.chat import router as chat_router
from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.vault import router as vault_router
from backend.app.api.routes.ws import router as ws_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(chat_router)
router.include_router(ws_router)
router.include_router(audio_router)
router.include_router(vault_router)
router.include_router(health_router)

__all__ = ["router"]

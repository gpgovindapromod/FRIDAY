"""Health, models, and situational briefing endpoints."""

from datetime import datetime, timezone as dt_timezone
from typing import Any
from fastapi import APIRouter, Depends, Query

from backend.app.ai.character import build_situational_briefing
from backend.app.api.deps import get_current_user_id, orchestrator
from backend.app.core.config import settings

router = APIRouter()


@router.get("/api/briefing")
def get_briefing(
    timezone: str | None = Query(default=None, max_length=64),
    lat: float | None = Query(default=None),
    lon: float | None = Query(default=None),
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    prefs = orchestrator.memory.get_preferences(user_id)
    tasks = orchestrator.memory.list_tasks(user_id, include_completed=False, limit=10)
    due = orchestrator.memory.pop_due_reminders(user_id)
    coords = {"lat": lat, "lon": lon} if (lat is not None and lon is not None) else None
    result = build_situational_briefing(prefs, tasks, due, timezone=timezone, coords=coords)
    return {"success": True, **result}


@router.get("/api/models")
def list_models() -> dict[str, Any]:
    return {
        "success": True,
        "ai_enabled": orchestrator.router.has_any_provider(),
        "models": orchestrator.router.available_models(),
        "realtime": {
            "gemini_live_configured": bool(settings.gemini_api_key),
            "gemini_live_model": settings.gemini_live_model,
            "openai_realtime_configured": bool(settings.openai_api_key),
        },
    }


@router.get("/api/health")
def health_check() -> dict[str, Any]:
    return {
        "status": "healthy",
        "version": "2.0.0",
        "environment": settings.environment,
        "ai_enabled": orchestrator.router.has_any_provider(),
        "configured_models": len(orchestrator.router.available_models()),
        "timestamp": datetime.now(dt_timezone.utc).isoformat(),
    }

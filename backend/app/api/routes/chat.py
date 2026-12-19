"""Chat and SSE streaming endpoints."""

from datetime import datetime, timezone as dt_timezone
import json
import re
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.app.ai.base import ImageAttachment
from backend.app.ai.orchestrator import AssistantRequest
from backend.app.api.deps import enforce_chat_rate_limit, get_current_user_id, orchestrator
from backend.app.core.security import decode_base64_bounded

router = APIRouter()


class ImagePayload(BaseModel):
    mime_type: str = Field(default="image/jpeg", pattern=r"^image/(jpeg|png|webp|gif)$")
    data_base64: str = Field(max_length=6_000_000)


class CommandPayload(BaseModel):
    command: str = Field(default="", max_length=4000)
    conversation_id: str | None = Field(default=None, max_length=64)
    model: str = Field(default="auto", max_length=80)
    platform: str = Field(default="web", pattern=r"^(web|android|desktop)$")
    timezone: str | None = Field(default=None, max_length=64)
    coords: dict[str, float] | None = None
    capabilities: list[str] = Field(default_factory=list, max_length=20)
    images: list[ImagePayload] = Field(default_factory=list, max_length=4)




def _to_request(payload: CommandPayload, user_id: str) -> AssistantRequest:
    validated_images: list[ImageAttachment] = []
    for img in payload.images:
        decode_base64_bounded(img.data_base64, settings.max_image_bytes)
        validated_images.append(ImageAttachment(img.mime_type, img.data_base64))

    return AssistantRequest(
        command=payload.command.strip(),
        user_id=user_id,
        conversation_id=payload.conversation_id,
        model=payload.model,
        platform=payload.platform,
        timezone=payload.timezone,
        coords=payload.coords,
        capabilities=payload.capabilities,
        images=validated_images,
    )




@router.post("/api/process_command")
async def process_command(
    body: CommandPayload,
    request: Request,
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    enforce_chat_rate_limit(request, user_id)
    if not body.command.strip() and not body.images:
        raise HTTPException(status_code=400, detail="No command provided")

    try:
        req = _to_request(body, user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    result = await orchestrator.process(req)
    return {
        "success": True,
        "response": result.get("reply", ""),
        "action": result.get("action"),
        "actions": result.get("actions", []),
        "model": result.get("model"),
        "provider": result.get("provider"),
        "conversation_id": result.get("conversation_id"),
        "tool_events": result.get("tool_events", []),
        "timestamp": datetime.now(dt_timezone.utc).isoformat(),
    }


@router.post("/api/chat/stream")
async def chat_stream(
    body: CommandPayload,
    request: Request,
    user_id: str = Depends(get_current_user_id),
) -> StreamingResponse:
    enforce_chat_rate_limit(request, user_id)
    if not body.command.strip() and not body.images:
        raise HTTPException(status_code=400, detail="No command provided")

    try:
        req = _to_request(body, user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    async def event_gen():
        async for ev in orchestrator.stream_events(req):
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


_BLANK_TRANSCRIPT_RE = re.compile(r"^[\[\(\s]*(?:blank_audio|silence|no_speech|music|\.+)?[\]\)\s]*$", re.IGNORECASE)



"""Audio transcription and TTS endpoints."""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.app.ai.media import stream_speech_friday, synthesize_speech_friday, transcribe_audio_bytes
from backend.app.api.deps import enforce_chat_rate_limit, get_current_user_id, orchestrator
from backend.app.core.security import decode_base64_bounded

router = APIRouter()


class AudioTranscribePayload(BaseModel):
    audio_base64: str = Field(max_length=14_000_000)
    filename: str = Field(default="voice.webm", max_length=64)
    mime_type: str = Field(default="audio/webm", max_length=64)




class SpeakPayload(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    voice_name: str | None = Field(default=None, pattern=r"^(Charon|Orus|Iapetus|Fenrir|Ryan)$")




@router.post("/api/audio/transcribe")
async def transcribe_audio(
    body: AudioTranscribePayload,
    request: Request,
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    enforce_chat_rate_limit(request, user_id)
    try:
        raw_bytes = decode_base64_bounded(body.audio_base64, settings.max_audio_bytes)
        if _is_silent_pcm_wav(raw_bytes, body.mime_type):
            return {"success": True, "text": ""}
        text = await transcribe_audio_bytes(raw_bytes, filename=body.filename, mime_type=body.mime_type)
        if _is_blank_transcript(text):
            return {"success": True, "text": ""}
        return {"success": True, "text": text}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Transcription failed: {exc}")


@router.post("/api/audio/speak")
async def speak_audio(
    body: SpeakPayload,
    request: Request,
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    enforce_chat_rate_limit(request, user_id)
    prefs = orchestrator.memory.get_preferences(user_id)
    chosen_voice = body.voice_name or prefs.get("voice_name") or "Charon"
    try:
        audio_b64, mime_type = await synthesize_speech_friday(body.text, voice_name=chosen_voice)
        return {
            "success": True,
            "voice_name": chosen_voice,
            "mime_type": mime_type,
            "audio_base64": audio_b64,
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Neural TTS unavailable: {exc}")


@router.post("/api/audio/stream")
async def stream_audio(
    body: SpeakPayload,
    request: Request,
    user_id: str = Depends(get_current_user_id),
) -> StreamingResponse:
    enforce_chat_rate_limit(request, user_id)
    prefs = orchestrator.memory.get_preferences(user_id)
    chosen_voice = body.voice_name or prefs.get("voice_name") or "Charon"
    try:
        mime_type, chunk_iter = await stream_speech_friday(body.text, voice_name=chosen_voice)
        return StreamingResponse(chunk_iter, media_type=mime_type)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Neural TTS unavailable: {exc}")



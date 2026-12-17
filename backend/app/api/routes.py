"""Hardened REST, SSE streaming, and WebSocket endpoints."""

import asyncio
from datetime import datetime, timezone as dt_timezone
import io
import json
import math
import re
import struct
from typing import Any
import uuid
import wave

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.app.ai.base import ImageAttachment
from backend.app.ai.character import PERSONA_MODES, build_situational_briefing
from backend.app.ai.media import (
    FRIDAY_VOICES,
    clean_speech_text,
    stream_speech_friday,
    synthesize_speech_friday,
    transcribe_audio_bytes,
)
from backend.app.ai.orchestrator import AssistantRequest
from backend.app.api.deps import (
    enforce_auth_rate_limit,
    enforce_chat_rate_limit,
    get_current_user_id,
    orchestrator,
    rate_limiter,
)
from backend.app.core.config import settings
from backend.app.core.security import (
    create_access_token,
    decode_access_token,
    decode_base64_bounded,
    hash_password,
    validate_password_strength,
    validate_username,
    verify_password,
)

router = APIRouter()


class AuthPayload(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=60)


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


class NotePayload(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=5000)


class TaskPayload(BaseModel):
    task: str = Field(min_length=1, max_length=500)
    priority: int = Field(default=1, ge=1, le=3)
    due_date: str = Field(default="", max_length=40)


class TaskUpdatePayload(BaseModel):
    completed: bool


class ContactPayload(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=120)


class ReminderPayload(BaseModel):
    task: str = Field(min_length=1, max_length=300)
    trigger_at: str = Field(min_length=1, max_length=64)


class MemoryPayload(BaseModel):
    fact: str = Field(min_length=1, max_length=1000)
    category: str = Field(default="general", pattern=r"^(preference|work|personal|general)$")


class AudioTranscribePayload(BaseModel):
    audio_base64: str = Field(max_length=14_000_000)
    filename: str = Field(default="voice.webm", max_length=64)
    mime_type: str = Field(default="audio/webm", max_length=64)


class PreferencesPayload(BaseModel):
    address_as: str | None = Field(default=None, min_length=1, max_length=40)
    persona_mode: str | None = Field(
        default=None,
        pattern=r"^(friday_classic|tactical_brief|deep_architect|witty_banter)$",
    )
    home_city: str | None = Field(default=None, max_length=80)
    voice_name: str | None = Field(default=None, pattern=r"^(Charon|Orus|Iapetus|Fenrir|Ryan)$")
    voice_rate: float | None = Field(default=None, ge=0.6, le=1.6)
    voice_pitch: float | None = Field(default=None, ge=0.6, le=1.5)
    proactive_briefings: bool | None = None


class SpeakPayload(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    voice_name: str | None = Field(default=None, pattern=r"^(Charon|Orus|Iapetus|Fenrir|Ryan)$")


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


@router.post("/api/auth/register")
def register(body: AuthPayload, request: Request) -> dict[str, Any]:
    enforce_auth_rate_limit(request)
    try:
        uname = validate_username(body.username)
        pwd = validate_password_strength(body.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if orchestrator.memory.get_user_by_username(uname):
        raise HTTPException(status_code=409, detail="Username already exists")

    user = orchestrator.memory.create_user(
        username=uname,
        password_hash=hash_password(pwd),
        display_name=body.display_name.strip() or uname,
    )
    token = create_access_token(user["id"], user["username"])
    return {"success": True, "token": token, "user": user}


@router.post("/api/auth/login")
def login(body: AuthPayload, request: Request) -> dict[str, Any]:
    enforce_auth_rate_limit(request)
    user = orchestrator.memory.get_user_by_username(body.username.strip().lower())
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(user["id"], user["username"])
    return {
        "success": True,
        "token": token,
        "user": {"id": user["id"], "username": user["username"], "display_name": user["display_name"]},
    }


@router.get("/api/auth/me")
def me(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    user = orchestrator.memory.get_user(user_id)
    return {"success": True, "user": user or {"id": "guest", "username": "guest", "display_name": "Guest"}}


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


def _is_blank_transcript(text: str) -> bool:
    stripped = (text or "").strip()
    if not stripped or _BLANK_TRANSCRIPT_RE.match(stripped):
        return True
    return sum(ch.isalnum() for ch in stripped) < 2


def _is_silent_pcm_wav(audio_bytes: bytes, mime_type: str) -> bool:
    """Reject ambient silence/room-hum WAV frames before STT to prevent Whisper hallucinations."""
    if "wav" not in mime_type.lower() or not audio_bytes.startswith(b"RIFF"):
        return False
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            if wf.getsampwidth() != 2 or wf.getnframes() == 0:
                return False
            frames = wf.readframes(min(wf.getnframes(), 48000))
        sample_count = len(frames) // 2
        if sample_count == 0:
            return True
        samples = struct.unpack(f"<{sample_count}h", frames[: sample_count * 2])
        rms = math.sqrt(sum(s * s for s in samples) / sample_count) / 32768.0
        peak = max(abs(s) for s in samples) / 32768.0
        return rms < 0.007 or peak < 0.024
    except Exception:
        return False


_ABBREV_END_RE = re.compile(r"(?:Mr|Mrs|Ms|Dr|St|Prof|vs|etc|e\.g|i\.e|U\.S)\.$", re.IGNORECASE)


def _pop_speakable_segment(buffer: str) -> tuple[str | None, str]:
    """Pop one complete natural sentence/clause from the streaming buffer for early TTS."""
    if "```" in buffer and buffer.count("```") % 2 == 1:
        return None, buffer
    match = re.search(r"(.{18,200}?[.!?])(?:\s+|$)", buffer, re.DOTALL)
    if match:
        candidate = match.group(1)
        tail = buffer[match.end():]
        if tail and not _ABBREV_END_RE.search(candidate.strip()):
            return candidate, tail
    clause = re.search(r"(.{55,200}?[;:])\s+", buffer, re.DOTALL)
    if clause:
        return clause.group(1), buffer[clause.end():]
    return None, buffer


@router.websocket("/ws/assistant")
async def ws_assistant(ws: WebSocket, token: str | None = Query(default=None)) -> None:
    """Full-duplex multiplexed WebSocket supporting concurrent barge-in, STT, LLM streaming, and pipelined TTS."""
    await ws.accept()
    user_id = "guest"
    if token:
        decoded = decode_access_token(token)
        if decoded and decoded.get("sub"):
            user_id = str(decoded["sub"])
        else:
            await ws.send_json({"type": "error", "error": "Invalid token"})
            await ws.close(code=4401)
            return
    elif not settings.allow_guest_mode:
        await ws.send_json({"type": "error", "error": "Authentication required"})
        await ws.close(code=4401)
        return

    send_lock = asyncio.Lock()
    active_task: asyncio.Task[None] | None = None
    active_turn_id: str | None = None
    ws_client_ip = ws.client.host if ws.client else "unknown"

    async def safe_send(payload: dict[str, Any]) -> None:
        async with send_lock:
            await ws.send_json(payload)

    async def cancel_active_turn() -> None:
        nonlocal active_task, active_turn_id
        task = active_task
        tid = active_turn_id
        active_task = None
        active_turn_id = None
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            if tid:
                await safe_send({"type": "interrupted", "turn_id": tid})
                await safe_send({"type": "turn_state", "turn_id": tid, "state": "idle"})

    async def synth_realtime_chunk(spoken: str, voice_name: str) -> tuple[str, str] | None:
        try:
            return await synthesize_speech_friday(spoken, voice_name=voice_name, realtime=True)
        except asyncio.CancelledError:
            raise
        except Exception:
            return None

    async def run_turn(turn_id: str, msg_type: str, raw: dict[str, Any]) -> None:
        tts_tasks: list[asyncio.Task[tuple[str, str] | None]] = []
        tts_queue: asyncio.Queue[tuple[int, asyncio.Task[tuple[str, str] | None]] | None] = asyncio.Queue()
        emitter_task: asyncio.Task[None] | None = None

        try:
            command_text = str(raw.get("command") or "").strip()
            if msg_type == "audio_turn":
                b64_audio = str(raw.get("audio_base64") or "")
                if not b64_audio:
                    await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "idle"})
                    return
                await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "transcribing"})
                audio_bytes = decode_base64_bounded(b64_audio, settings.max_audio_bytes)
                filename = str(raw.get("filename") or "turn.wav")[:64]
                mime_type = str(raw.get("mime_type") or "audio/wav")[:64]
                if _is_silent_pcm_wav(audio_bytes, mime_type):
                    await safe_send({"type": "transcript", "turn_id": turn_id, "text": ""})
                    await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "idle"})
                    return
                command_text = await transcribe_audio_bytes(audio_bytes, filename=filename, mime_type=mime_type)
                await safe_send({"type": "transcript", "turn_id": turn_id, "text": command_text})
                if _is_blank_transcript(command_text):
                    await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "idle"})
                    return

            payload = CommandPayload(
                command=command_text,
                conversation_id=raw.get("conversation_id"),
                model=str(raw.get("model") or "auto"),
                platform=str(raw.get("platform") or "web"),
                timezone=raw.get("timezone"),
                coords=raw.get("coords"),
                capabilities=raw.get("capabilities") or [],
                images=raw.get("images") or [],
            )
            if not payload.command.strip() and not payload.images:
                await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "idle"})
                return

            req = _to_request(payload, user_id)
            should_speak = bool(raw.get("speak", True))
            prefs = orchestrator.memory.get_preferences(user_id)
            voice_name = str(raw.get("voice_name") or prefs.get("voice_name") or "Charon")

            next_seq = 0
            total_spoken_chars = 0
            speaking_notified = False

            async def emit_ordered_audio() -> None:
                nonlocal speaking_notified
                while True:
                    item = await tts_queue.get()
                    if item is None:
                        break
                    seq, synth_task = item
                    res = await synth_task
                    if not res:
                        continue
                    b64, mime = res
                    if not speaking_notified:
                        speaking_notified = True
                        await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "speaking"})
                    await safe_send({
                        "type": "audio_chunk",
                        "turn_id": turn_id,
                        "seq": seq,
                        "mime_type": mime,
                        "audio_base64": b64,
                    })

            def enqueue_segment(raw_segment: str) -> None:
                nonlocal next_seq, total_spoken_chars
                if not should_speak or next_seq >= 4 or total_spoken_chars >= 460:
                    return
                remaining_budget = max(0, 460 - total_spoken_chars)
                spoken = clean_speech_text(raw_segment, max_chars=remaining_budget)
                if not spoken:
                    return
                total_spoken_chars += len(spoken)
                task = asyncio.create_task(synth_realtime_chunk(spoken, voice_name))
                tts_tasks.append(task)
                tts_queue.put_nowait((next_seq, task))
                next_seq += 1

            if should_speak:
                emitter_task = asyncio.create_task(emit_ordered_audio())

            await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "thinking"})
            raw_stream_buf = ""
            total_tokens = ""
            final_reply = ""

            async for ev in orchestrator.stream_events(req):
                ev_type = ev.get("type")
                if ev_type == "token":
                    chunk_text = str(ev.get("text") or "")
                    total_tokens += chunk_text
                    if should_speak:
                        raw_stream_buf += chunk_text
                        while True:
                            seg, rest = _pop_speakable_segment(raw_stream_buf)
                            if seg is None:
                                break
                            raw_stream_buf = rest
                            enqueue_segment(seg)
                elif ev_type == "done":
                    final_reply = str(ev.get("reply") or total_tokens)

                await safe_send({**ev, "turn_id": turn_id})

                if ev_type == "error":
                    await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "idle"})
                    return

            if should_speak:
                tail_text = raw_stream_buf.strip()
                if next_seq == 0 and final_reply:
                    tail_text = final_reply
                elif not tail_text and final_reply and len(final_reply) > len(total_tokens):
                    tail_text = final_reply[len(total_tokens):]
                if tail_text:
                    enqueue_segment(tail_text)
                if emitter_task is not None:
                    tts_queue.put_nowait(None)
                    await emitter_task

            await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "idle"})
        except ValueError as exc:
            await safe_send({"type": "error", "turn_id": turn_id, "error": str(exc)})
            await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "idle"})
        except Exception as exc:
            await safe_send({"type": "error", "turn_id": turn_id, "error": str(exc)})
            await safe_send({"type": "turn_state", "turn_id": turn_id, "state": "idle"})
        finally:
            for t in tts_tasks:
                if not t.done():
                    t.cancel()
            if emitter_task and not emitter_task.done():
                emitter_task.cancel()
            for t in [*tts_tasks, *( [emitter_task] if emitter_task else [] )]:
                if t.done():
                    continue
                try:
                    await t
                except asyncio.CancelledError:
                    pass

    await safe_send({
        "type": "ready",
        "protocol": "friday-duplex-v1",
        "due_reminders": orchestrator.memory.pop_due_reminders(user_id),
    })

    try:
        while True:
            raw = await ws.receive_json()
            msg_type = str(raw.get("type") or "")

            if msg_type == "ping":
                await safe_send({"type": "pong", "due_reminders": orchestrator.memory.pop_due_reminders(user_id)})
                continue

            if msg_type == "barge_in":
                await cancel_active_turn()
                continue

            if msg_type not in {"audio_turn", "text_turn"}:
                # Backward-compatible direct CommandPayload support
                if "command" in raw:
                    msg_type = "text_turn"
                else:
                    await safe_send({"type": "error", "error": f"Unsupported WebSocket frame type: {msg_type}"})
                    continue

            if not rate_limiter.allow(f"ws:{user_id}:{ws_client_ip}", settings.rate_limit_chat_per_min, window_sec=60):
                await safe_send({"type": "error", "error": "Rate limit exceeded. Please wait a minute."})
                continue

            await cancel_active_turn()
            turn_id = str(raw.get("turn_id") or uuid.uuid4().hex[:12])
            active_turn_id = turn_id
            active_task = asyncio.create_task(run_turn(turn_id, msg_type, raw))
    except WebSocketDisconnect:
        if active_task and not active_task.done():
            active_task.cancel()
        return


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


@router.get("/api/notes")
def list_notes(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "notes": orchestrator.memory.list_notes(user_id)}


@router.post("/api/notes")
def create_note(body: NotePayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "note": orchestrator.memory.save_note(user_id, body.title, body.content)}


@router.delete("/api/notes/{note_id}")
def delete_note(note_id: int, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": orchestrator.memory.delete_note(user_id, note_id)}


@router.get("/api/tasks")
def list_tasks(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "tasks": orchestrator.memory.list_tasks(user_id, include_completed=True)}


@router.post("/api/tasks")
def create_task(body: TaskPayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "task": orchestrator.memory.add_task(user_id, body.task, body.priority, body.due_date)}


@router.patch("/api/tasks/{task_id}")
def update_task(task_id: int, body: TaskUpdatePayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": orchestrator.memory.complete_task(user_id, task_id, body.completed)}


@router.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": orchestrator.memory.delete_task(user_id, task_id)}


@router.get("/api/contacts")
def list_contacts(q: str = "", user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "contacts": orchestrator.memory.find_contacts(user_id, q)}


@router.post("/api/contacts")
def create_contact(body: ContactPayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "contact": orchestrator.memory.add_contact(user_id, body.name, body.phone, body.email)}


@router.get("/api/reminders")
def list_reminders(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    due = orchestrator.memory.pop_due_reminders(user_id)
    pending = orchestrator.memory.list_reminders(user_id, pending_only=True)
    return {"success": True, "reminders": pending, "due_now": due}


@router.post("/api/reminders")
def create_reminder(body: ReminderPayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "reminder": orchestrator.memory.add_reminder(user_id, body.task, body.trigger_at)}


@router.get("/api/memories")
def list_memories(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "memories": orchestrator.memory.list_memories(user_id)}


@router.post("/api/memories")
def add_memory(body: MemoryPayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "memory": orchestrator.memory.remember(user_id, body.fact, body.category)}


@router.delete("/api/memories/{memory_id}")
def delete_memory(memory_id: int, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": orchestrator.memory.delete_memory(user_id, memory_id)}


@router.get("/api/conversations")
def list_conversations(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "conversations": orchestrator.memory.list_conversations(user_id)}


@router.get("/api/conversations/{conversation_id}/messages")
def get_messages(conversation_id: str, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "messages": orchestrator.memory.get_recent_messages(user_id, conversation_id, limit=50)}


@router.get("/api/preferences")
def get_preferences(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {
        "success": True,
        "preferences": orchestrator.memory.get_preferences(user_id),
        "modes": [
            {"id": m.id, "label": m.label, "description": m.description}
            for m in PERSONA_MODES.values()
        ],
        "voices": [
            {"id": vid, "description": desc}
            for vid, desc in FRIDAY_VOICES.items()
        ],
    }


@router.patch("/api/preferences")
def update_preferences(
    body: PreferencesPayload,
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    updated = orchestrator.memory.update_preferences(
        user_id,
        address_as=body.address_as,
        persona_mode=body.persona_mode,
        home_city=body.home_city,
        voice_name=body.voice_name,
        voice_rate=body.voice_rate,
        voice_pitch=body.voice_pitch,
        proactive_briefings=body.proactive_briefings,
    )
    return {"success": True, "preferences": updated}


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

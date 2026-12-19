"""Full-duplex WebSocket assistant endpoint."""

import asyncio
import io
import json
import math
import re
import struct
from typing import Any
import uuid
import wave

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from backend.app.ai.media import clean_speech_text, synthesize_speech_friday, transcribe_audio_bytes
from backend.app.ai.orchestrator import AssistantRequest
from backend.app.api.routes.chat import CommandPayload, _to_request
from backend.app.api.deps import orchestrator, rate_limiter
from backend.app.core.config import settings
from backend.app.core.security import decode_access_token, decode_base64_bounded

router = APIRouter()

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



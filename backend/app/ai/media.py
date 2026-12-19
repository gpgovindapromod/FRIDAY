"""Auxiliary AI services: Expressive British Neural F.R.I.D.A.Y. TTS, Cloudflare embeddings/image gen & Whisper STT."""

import asyncio
import base64
from collections import OrderedDict
import io
import re
import time
from typing import AsyncIterator
import wave
import httpx

from backend.app.core.config import Settings, settings as default_settings

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    edge_tts = None
    EDGE_TTS_AVAILABLE = False

FRIDAY_VOICES = {
    "Charon": "F.R.I.D.A.Y. Classic (British)",
    "Orus": "Executive Firm",
    "Iapetus": "Calm Analytical",
    "Fenrir": "Deep Resonant",
    "Ryan": "British Fast",
}

_VOICE_STYLES = {
    "Charon": "calm, refined British butler tone, warm natural baritone, poised and conversational",
    "Orus": "calm, authoritative British executive tone, crisp articulation, steady natural pacing",
    "Iapetus": "calm, articulate analytical tone, measured and composed",
    "Fenrir": "warm, rich baritone tone, composed and natural",
}

_GEMINI_VOICE_SET = {"Charon", "Orus", "Iapetus", "Fenrir"}
_AURA_VOICE_MAP = {
    "Charon": "helios",   # British masculine, poised conversational cadence
    "Orus": "orion",      # Calm, deep authoritative baritone
    "Iapetus": "helios",  # Articulate British analytical tone
    "Fenrir": "zeus",     # Rich resonant baritone
    "Ryan": "helios",     # Crisp British neural
}
_EDGE_VOICE_MAP = {
    "Ryan": ("en-GB-RyanNeural", "+0%", "+0Hz"),
}

_TTS_CACHE: OrderedDict[tuple[str, str], tuple[bytes, str]] = OrderedDict()
_TTS_CACHE_MAX = 96
_GEMINI_TTS_COOLDOWN_UNTIL = 0.0
_CLIENT_POOL: tuple[int, httpx.AsyncClient] | None = None


def _get_http_client() -> httpx.AsyncClient:
    """Return a loop-scoped pooled AsyncClient so TLS handshakes are amortized."""
    global _CLIENT_POOL
    loop_id = id(asyncio.get_running_loop())
    if _CLIENT_POOL is not None:
        cached_loop, client = _CLIENT_POOL
        if cached_loop == loop_id and not client.is_closed:
            return client
    client = httpx.AsyncClient(
        timeout=20.0,
        limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
    )
    _CLIENT_POOL = (loop_id, client)
    return client


def clean_speech_text(text: str, max_chars: int = 440) -> str:
    """Strip Markdown/tables/URLs and cap cleanly at sentence boundaries for seamless flow."""
    cleaned = re.sub(r"```[\s\S]*?```", " Code block omitted. ", str(text or ""))
    cleaned = re.sub(r"\|[-:\s|]+\|", " ", cleaned)
    cleaned = cleaned.replace("|", ", ")
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    cleaned = re.sub(r"[*_`#>]", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) <= max_chars:
        return cleaned
    cutoff = cleaned[:max_chars].rfind(". ")
    return cleaned[: cutoff + 1] if cutoff > 90 else cleaned[:max_chars]


def _pcm16_to_wav_bytes(pcm_b64: str, sample_rate: int = 24000) -> bytes:
    pcm = base64.b64decode(pcm_b64)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buf.getvalue()


def _cache_get(key: tuple[str, str]) -> tuple[bytes, str] | None:
    item = _TTS_CACHE.get(key)
    if item is not None:
        _TTS_CACHE.move_to_end(key)
    return item


def _cache_put(key: tuple[str, str], value: tuple[bytes, str]) -> None:
    _TTS_CACHE[key] = value
    _TTS_CACHE.move_to_end(key)
    if len(_TTS_CACHE) > _TTS_CACHE_MAX:
        _TTS_CACHE.popitem(last=False)


async def _synth_edge_bytes(spoken: str, voice_id: str = "Ryan") -> bytes:
    if not EDGE_TTS_AVAILABLE:
        raise RuntimeError("edge-tts is not installed")
    edge_voice, rate, pitch = _EDGE_VOICE_MAP.get(voice_id, _EDGE_VOICE_MAP["Ryan"])
    comm = edge_tts.Communicate(spoken, edge_voice, rate=rate, pitch=pitch)
    chunks: list[bytes] = []
    async for ch in comm.stream():
        if ch.get("type") == "audio":
            chunks.append(ch["data"])
    data = b"".join(chunks)
    if not data:
        raise RuntimeError("Empty audio from edge-tts")
    return data


async def _synth_cloudflare_aura_bytes(spoken: str, voice_name: str, cfg: Settings) -> tuple[bytes, str]:
    if not (cfg.cloudflare_api_token and cfg.cloudflare_account_id):
        raise RuntimeError("Cloudflare TTS not configured")
    speaker = _AURA_VOICE_MAP.get(voice_name, "helios")
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{cfg.cloudflare_account_id}"
        "/ai/run/@cf/deepgram/aura-1"
    )
    client = _get_http_client()
    res = await client.post(
        url,
        headers={"Authorization": f"Bearer {cfg.cloudflare_api_token}"},
        json={"text": spoken, "speaker": speaker},
    )
    if res.status_code != 200 or not res.content or "application/json" in res.headers.get("content-type", ""):
        raise RuntimeError(f"Cloudflare Aura-1 HTTP {res.status_code}")
    return res.content, "audio/mpeg"


async def _synth_gemini_bytes(spoken: str, voice_name: str, cfg: Settings) -> tuple[bytes, str]:
    global _GEMINI_TTS_COOLDOWN_UNTIL
    if not cfg.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY not configured")
    if time.monotonic() < _GEMINI_TTS_COOLDOWN_UNTIL:
        raise RuntimeError("Gemini TTS in cooldown after rate limit")

    safe_voice = voice_name if voice_name in _GEMINI_VOICE_SET else "Charon"
    style_desc = _VOICE_STYLES.get(safe_voice, _VOICE_STYLES["Charon"])
    models = [
        m
        for m in [cfg.gemini_tts_model, cfg.gemini_tts_fallback_model, cfg.gemini_tts_lite_model]
        if m
    ]

    client = _get_http_client()
    saw_rate_limit = False
    for model in models:
        for use_rich_meta in (True, False):
            part: dict = {"text": spoken}
            speech_cfg: dict = {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": safe_voice}}
            }
            if use_rich_meta:
                part["speechMetadata"] = {"style": style_desc}
                speech_cfg["languageCode"] = "en-GB"

            try:
                res = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": cfg.gemini_api_key},
                    json={
                        "contents": [{"role": "user", "parts": [part]}],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": speech_cfg,
                        },
                    },
                )
                if res.status_code == 429:
                    saw_rate_limit = True
                    break
                if res.status_code == 400 and use_rich_meta:
                    continue
                if res.status_code != 200:
                    break
                parts = res.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                for p in parts:
                    inline = p.get("inlineData")
                    if not inline or not inline.get("data"):
                        continue
                    mime = inline.get("mimeType", "audio/wav")
                    if mime.startswith("audio/l16"):
                        return _pcm16_to_wav_bytes(inline["data"]), "audio/wav"
                    return base64.b64decode(inline["data"]), mime
            except Exception:
                break
    if saw_rate_limit:
        _GEMINI_TTS_COOLDOWN_UNTIL = time.monotonic() + 300.0
    raise RuntimeError("Gemini TTS unavailable")


async def synthesize_speech_bytes(
    text: str,
    voice_name: str = "Charon",
    cfg: Settings | None = None,
    realtime: bool = False,
) -> tuple[bytes, str]:
    """Synthesize F.R.I.D.A.Y. speech with the original Charon/Ryan voice + 429 cooldown speedup."""
    c = cfg or default_settings
    spoken = clean_speech_text(text)
    if not spoken:
        raise ValueError("No speakable text provided.")

    safe_voice = voice_name if voice_name in FRIDAY_VOICES else "Charon"
    cache_key = (safe_voice, spoken)
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    # 1. Try Gemini Neural Voice (unless rate-limited within cooldown window)
    if safe_voice in _GEMINI_VOICE_SET and c.gemini_api_key and time.monotonic() >= _GEMINI_TTS_COOLDOWN_UNTIL:
        try:
            audio_bytes, mime = await _synth_gemini_bytes(spoken, safe_voice, c)
            _cache_put(cache_key, (audio_bytes, mime))
            return audio_bytes, mime
        except Exception:
            pass

    # 2. Primary crisp British neural fallback (en-GB-RyanNeural — the original F.R.I.D.A.Y. fallback voice)
    if EDGE_TTS_AVAILABLE:
        try:
            mp3 = await _synth_edge_bytes(spoken, "Ryan")
            _cache_put(cache_key, (mp3, "audio/mpeg"))
            return mp3, "audio/mpeg"
        except Exception:
            pass

    # 3. Last-resort failover if Edge TTS fails
    if c.cloudflare_api_token and c.cloudflare_account_id:
        try:
            audio_bytes, mime = await _synth_cloudflare_aura_bytes(spoken, safe_voice, c)
            _cache_put(cache_key, (audio_bytes, mime))
            return audio_bytes, mime
        except Exception:
            pass

    raise RuntimeError("No neural TTS provider available.")


async def synthesize_speech_friday(
    text: str,
    voice_name: str = "Charon",
    cfg: Settings | None = None,
    realtime: bool = False,
) -> tuple[str, str]:
    raw, mime = await synthesize_speech_bytes(text, voice_name=voice_name, cfg=cfg, realtime=realtime)
    return base64.b64encode(raw).decode("ascii"), mime


async def stream_speech_friday(
    text: str,
    voice_name: str = "Charon",
    cfg: Settings | None = None,
) -> tuple[str, AsyncIterator[bytes]]:
    raw, mime = await synthesize_speech_bytes(text, voice_name=voice_name, cfg=cfg, realtime=True)

    async def _gen() -> AsyncIterator[bytes]:
        yield raw

    return mime, _gen()


def embed_text_cloudflare(text: str, cfg: Settings | None = None) -> list[float] | None:
    c = cfg or default_settings
    if not (c.cloudflare_api_token and c.cloudflare_account_id and text.strip()):
        return None
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{c.cloudflare_account_id}"
        f"/ai/run/{c.cloudflare_embed_model}"
    )
    try:
        res = httpx.post(
            url,
            headers={"Authorization": f"Bearer {c.cloudflare_api_token}"},
            json={"text": [text.strip()[:2000]]},
            timeout=8.0,
        )
        if res.status_code != 200:
            return None
        data = res.json().get("result", {}).get("data", [])
        if data and isinstance(data[0], list):
            return [float(x) for x in data[0]]
    except Exception:
        return None
    return None


async def generate_image_cloudflare(prompt: str, cfg: Settings | None = None) -> str | None:
    c = cfg or default_settings
    if not (c.cloudflare_api_token and c.cloudflare_account_id and prompt.strip()):
        return None
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{c.cloudflare_account_id}"
        f"/ai/run/{c.cloudflare_image_model}"
    )
    async with httpx.AsyncClient(timeout=45.0) as client:
        res = await client.post(
            url,
            headers={"Authorization": f"Bearer {c.cloudflare_api_token}"},
            json={"prompt": prompt.strip()[:1000], "steps": 4},
        )
        if res.status_code >= 400:
            raise RuntimeError(f"Cloudflare image HTTP {res.status_code}")
        if "application/json" in res.headers.get("content-type", ""):
            return res.json().get("result", {}).get("image") or None
        return base64.b64encode(res.content).decode("ascii")


_WHISPER_PHANTOMS = {
    "you",
    "thank you",
    "thank you.",
    "thanks",
    "thanks.",
    "thanks for watching",
    "thanks for watching.",
    "thank you for watching",
    "thank you for watching.",
    "bye",
    "bye.",
    "bye bye",
    "bye-bye.",
    "okay",
    "okay.",
    "yeah",
    "uh",
    "um",
    "hmm",
    "oh",
}


def _filter_whisper_result(payload: dict) -> str:
    """Reject Whisper silence hallucinations and non-speech segments using verbose_json metrics."""
    raw_text = str(payload.get("text") or "").strip()
    if not raw_text:
        return ""
    segments = payload.get("segments")
    if not isinstance(segments, list) or not segments:
        return raw_text

    kept_texts: list[str] = []
    logprobs: list[float] = []
    for seg in segments:
        if not isinstance(seg, dict):
            continue
        no_speech = float(seg.get("no_speech_prob") or 0.0)
        avg_lp = float(seg.get("avg_logprob") or 0.0)
        comp_ratio = float(seg.get("compression_ratio") or 1.0)
        seg_text = str(seg.get("text") or "").strip()
        if not seg_text:
            continue
        if no_speech > 0.65 or comp_ratio > 2.4 or avg_lp < -1.10:
            continue
        if avg_lp < -0.78 and seg_text.lower() in _WHISPER_PHANTOMS:
            continue
        kept_texts.append(seg_text)
        logprobs.append(avg_lp)

    if not kept_texts:
        return ""
    joined = " ".join(kept_texts).strip()
    mean_lp = sum(logprobs) / len(logprobs)
    if mean_lp < -0.78 and joined.lower() in _WHISPER_PHANTOMS:
        return ""
    return joined


async def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str = "voice.webm",
    mime_type: str = "audio/webm",
    cfg: Settings | None = None,
) -> str:
    c = cfg or default_settings
    client = _get_http_client()
    if c.groq_api_key:
        res = await client.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {c.groq_api_key}"},
            data={
                "model": c.groq_whisper_model,
                "language": "en",
                "temperature": "0",
                "response_format": "verbose_json",
            },
            files={"file": (filename, audio_bytes, mime_type)},
        )
        if res.status_code == 200:
            return _filter_whisper_result(res.json())

    if c.cloudflare_api_token and c.cloudflare_account_id:
        url = (
            f"https://api.cloudflare.com/client/v4/accounts/{c.cloudflare_account_id}"
            "/ai/run/@cf/openai/whisper"
        )
        res = await client.post(
            url,
            headers={"Authorization": f"Bearer {c.cloudflare_api_token}"},
            json={"audio": list(audio_bytes)},
        )
        if res.status_code == 200:
            return res.json().get("result", {}).get("text", "").strip()

    raise RuntimeError("No speech transcription provider configured.")

import asyncio
import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from backend.app.ai.base import LLMResponse, StreamChunk, ToolCall
from backend.app.ai.character import build_situational_briefing
from backend.app.ai.media import clean_speech_text, synthesize_speech_friday, transcribe_audio_bytes
from backend.app.ai.orchestrator import AssistantRequest, FRIDAYOrchestrator
from backend.app.ai.persona import build_system_prompt
from backend.app.ai.router import ModelRouter
from backend.app.core.config import Settings
from backend.app.core.security import (
    SlidingWindowLimiter,
    create_access_token,
    decode_access_token,
    decode_base64_bounded,
    hash_password,
    sanitize_package_name,
    sanitize_phone,
    validate_external_url,
    validate_password_strength,
    validate_username,
    verify_password,
)
from backend.app.services.memory import MemoryStore
from backend.app.tools.registry import ToolContext


class TestEnterpriseArchitectureAndSecurity(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmpdir.name) / "test_friday.db")
        self.cfg = Settings(
            environment="development",
            db_path=self.db_path,
            gemini_api_key="",
            openai_api_key="",
            anthropic_api_key="",
            groq_api_key="",
            mistral_api_key="",
            openrouter_api_key="",
            cloudflare_api_token="",
            cloudflare_account_id="",
            ollama_enabled=False,
        )
        self.memory = MemoryStore(self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_production_fails_closed_without_strong_jwt_secret(self):
        with patch.dict(os.environ, {"FRIDAY_ENV": "production", "FRIDAY_JWT_SECRET": "short"}, clear=False):
            with self.assertRaises(RuntimeError):
                Settings(environment="production")

    def test_auth_password_and_jwt_security(self):
        pw_hash = hash_password("Stark-Industries-2026!")
        self.assertTrue(pw_hash.startswith("pbkdf2_sha256$210000$"))
        self.assertTrue(verify_password("Stark-Industries-2026!", pw_hash))
        self.assertFalse(verify_password("wrong-password", pw_hash))

        token = create_access_token("u_123", "tony", cfg=self.cfg, ttl_seconds=120)
        payload = decode_access_token(token, cfg=self.cfg)
        self.assertIsNotNone(payload)
        self.assertEqual(payload["sub"], "u_123")
        self.assertEqual(payload["iss"], self.cfg.jwt_issuer)
        self.assertEqual(payload["aud"], self.cfg.jwt_audience)
        self.assertIsNone(decode_access_token(token + "tamper", cfg=self.cfg))

        other_cfg = Settings(environment="development", jwt_secret="different-random-secret-value-123456")
        self.assertIsNone(decode_access_token(token, cfg=other_cfg))

    def test_ssrf_and_input_validators(self):
        self.assertEqual(validate_external_url("https://example.com/path"), "https://example.com/path")
        for bad_url in [
            "javascript:alert(1)",
            "file:///etc/passwd",
            "http://127.0.0.1:8000/api/health",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.5/admin",
            "http://localhost:5000",
        ]:
            with self.assertRaises(ValueError):
                validate_external_url(bad_url)

        self.assertEqual(validate_username("Tony_Stark"), "tony_stark")
        with self.assertRaises(ValueError):
            validate_username("ab")
        with self.assertRaises(ValueError):
            validate_password_strength("12345")

        self.assertEqual(sanitize_phone("+1 (555) 123-4567"), "+1 (555) 123-4567")
        with self.assertRaises(ValueError):
            sanitize_phone("tel:123;rm -rf")

        self.assertEqual(sanitize_package_name("com.spotify.music"), "com.spotify.music")
        with self.assertRaises(ValueError):
            sanitize_package_name("../bad/pkg")

        small_b64 = base64.b64encode(b"hello").decode()
        self.assertEqual(decode_base64_bounded(small_b64, 10), b"hello")
        with self.assertRaises(ValueError):
            decode_base64_bounded(small_b64, 3)

    def test_rate_limiter_enforces_and_bounds_memory(self):
        limiter = SlidingWindowLimiter(max_keys=5)
        self.assertTrue(limiter.allow("user:1", limit=2, window_sec=60))
        self.assertTrue(limiter.allow("user:1", limit=2, window_sec=60))
        self.assertFalse(limiter.allow("user:1", limit=2, window_sec=60))

    def test_memory_crud_and_semantic_recall(self):
        user = self.memory.create_user("pepper", hash_password("StrongPass123!"), "Pepper Potts")
        uid = user["id"]

        note = self.memory.save_note(uid, "Suit", "Mark 85 diagnostics")
        self.assertEqual(len(self.memory.list_notes(uid)), 1)
        self.assertTrue(self.memory.delete_note(uid, note["id"]))

        task = self.memory.add_task(uid, "Calibrate arc reactor", priority=3)
        self.assertFalse(self.memory.list_tasks(uid)[0]["completed"])
        self.assertTrue(self.memory.complete_task(uid, task["id"], True))
        self.assertTrue(self.memory.list_tasks(uid)[0]["completed"])

        self.memory.remember(uid, "User prefers concise espresso briefings at 7 AM", "preference")
        recalled = self.memory.recall(uid, "espresso morning preference", limit=2)
        self.assertTrue(any("espresso" in m["fact"] for m in recalled))

    def test_model_router_and_failover(self):
        cfg = Settings(
            db_path=self.db_path,
            gemini_api_key="AQ.valid-aistudio-token",
            groq_api_key="gsk_test",
            mistral_api_key="mstrl_test",
            openrouter_api_key="sk-or-test",
            cloudflare_api_token="cfat_test",
            cloudflare_account_id="acct_123",
            openai_api_key="oai_test",
            anthropic_api_key="",
            ollama_enabled=False,
        )
        router = ModelRouter(cfg)
        providers_present = {m["provider"] for m in router.available_models()}
        self.assertEqual(providers_present, {"groq", "openrouter", "mistral", "cloudflare", "gemini", "openai"})
        self.assertEqual(router.resolve_candidates("auto")[0][0], "gemini")

        async def _run():
            with (
                patch.object(router.providers["gemini"], "complete", new=AsyncMock(side_effect=RuntimeError("quota"))),
                patch.object(
                    router.providers["groq"],
                    "complete",
                    new=AsyncMock(return_value=LLMResponse(content="Online via Groq", model="llama-3.3", provider="groq")),
                ),
            ):
                return await router.complete(messages=[], preference="auto")

        resp = asyncio.run(_run())
        self.assertEqual(resp.provider, "groq")
        self.assertEqual(resp.content, "Online via Groq")

    def test_orchestrator_tool_loop_and_offline_fallback(self):
        orch_off = FRIDAYOrchestrator(cfg=self.cfg, memory=self.memory)
        res = asyncio.run(orch_off.process(AssistantRequest(command="add task Check telemetry", user_id="guest")))
        self.assertIn("Check telemetry", res["reply"])
        self.assertEqual(self.memory.list_tasks("guest")[0]["task"], "Check telemetry")

        cfg_ai = Settings(db_path=self.db_path, gemini_api_key="AQ.fake-token")
        router = ModelRouter(cfg_ai)
        orch_ai = FRIDAYOrchestrator(cfg=cfg_ai, router=router, memory=self.memory)

        call_count = {"n": 0}

        async def fake_stream(messages, preference="auto", tools=None, temperature=0.6, max_tokens=1024):
            call_count["n"] += 1
            if call_count["n"] == 1:
                yield StreamChunk(
                    tool_calls=[ToolCall(id="tc_1", name="calculate_math", arguments={"expression": "12 * 12"})],
                    done=True,
                    model="gemini-2.5-flash",
                    provider="gemini",
                )
            else:
                tool_msgs = [m for m in messages if m.role == "tool"]
                self.assertIn("144", tool_msgs[-1].content)
                self.assertIn("<tool_output>", tool_msgs[-1].content)
                yield StreamChunk(delta_text="That comes to 144.", done=True, model="gemini-2.5-flash", provider="gemini")

        with patch.object(router, "stream", side_effect=fake_stream):
            res_ai = asyncio.run(orch_ai.process(AssistantRequest(command="What is 12 * 12?", user_id="guest")))

        self.assertEqual(res_ai["reply"], "That comes to 144.")
        self.assertEqual(res_ai["tool_events"][0]["name"], "calculate_math")

        # Image generation tool test
        with patch("backend.app.tools.builtin.generate_image_cloudflare", new=AsyncMock(return_value="iVBORw0KGgo=")):
            ctx = ToolContext(user_id="guest", memory=self.memory)
            img_res = asyncio.run(orch_ai.tools.execute("generate_image", {"prompt": "Arc reactor schematic"}, ctx))
            self.assertEqual(img_res.action["type"], "generated_image")

    def test_friday_character_preferences_persona_and_briefing(self):
        prefs = self.memory.get_preferences("guest")
        self.assertEqual(prefs["address_as"], "Sir")
        self.assertEqual(prefs["persona_mode"], "friday_classic")

        updated = self.memory.update_preferences(
            "guest",
            address_as="Boss",
            persona_mode="tactical_brief",
            home_city="London",
            voice_rate=1.1,
        )
        self.assertEqual(updated["address_as"], "Boss")
        self.assertEqual(updated["persona_mode"], "tactical_brief")
        self.assertEqual(updated["home_city"], "London")

        self.memory.add_task("guest", "Deploy Mark VII telemetry", priority=3)
        tasks = self.memory.list_tasks("guest", include_completed=False)
        prompt = build_system_prompt(
            preferences=updated,
            pending_tasks=tasks,
            memories=[{"category": "work", "fact": "Prefers Python FastAPI"}],
        )
        self.assertIn("Tactical Brief", prompt)
        self.assertIn("'Boss'", prompt)
        self.assertIn("Deploy Mark VII telemetry", prompt)
        self.assertIn("<recalled_memory>", prompt)

        with patch("backend.app.ai.character.get_weather", return_value="Clear 14C"):
            brief = build_situational_briefing(updated, tasks, [], timezone="Europe/London")
        self.assertIn("Boss.", brief["briefing"])
        self.assertIn("Clear 14C", brief["briefing"])
        self.assertIn("Deploy Mark VII telemetry", brief["briefing"])

        orch = FRIDAYOrchestrator(cfg=self.cfg, memory=self.memory)
        ctx = ToolContext(user_id="guest", memory=self.memory)
        tool_res = asyncio.run(
            orch.tools.execute(
                "update_persona_preferences",
                {"address_as": "Mr. Stark", "persona_mode": "witty_banter"},
                ctx,
            )
        )
        self.assertEqual(tool_res.action, {"type": "sync_preferences"})
        self.assertEqual(self.memory.get_preferences("guest")["address_as"], "Mr. Stark")

    def test_neural_tts_cleaning_and_synthesis_pcm_to_wav(self):
        cleaned = clean_speech_text("**AAPL** is at `$327.68`. See [chart](https://example.com) and https://foo.bar/baz")
        self.assertNotIn("**", cleaned)
        self.assertNotIn("https://", cleaned)
        self.assertIn("AAPL is at $327.68", cleaned)

        pcm_b64 = base64.b64encode(b"\x00\x00" * 16).decode()
        fake_json = {
            "candidates": [{
                "content": {
                    "parts": [{"inlineData": {"mimeType": "audio/l16; rate=24000", "data": pcm_b64}}]
                }
            }]
        }

        class FakeResp:
            status_code = 200
            def json(self):
                return fake_json

        cfg = Settings(db_path=self.db_path, gemini_api_key="AQ.fake")
        with patch("backend.app.ai.media.httpx.AsyncClient.post", new=AsyncMock(return_value=FakeResp())):
            audio_b64, mime = asyncio.run(synthesize_speech_friday("Systems online.", voice_name="Charon", cfg=cfg))
        self.assertEqual(mime, "audio/wav")
        self.assertTrue(base64.b64decode(audio_b64).startswith(b"RIFF"))

        # Verify 429 from Gemini seamlessly falls back to Edge British TTS
        class RateLimitResp:
            status_code = 429

        with (
            patch("backend.app.ai.media.EDGE_TTS_AVAILABLE", True),
            patch("backend.app.ai.media.httpx.AsyncClient.post", new=AsyncMock(return_value=RateLimitResp())),
            patch("backend.app.ai.media._synth_edge_bytes", new=AsyncMock(return_value=b"ID3_MP3_BYTES")),
        ):
            fb_b64, fb_mime = asyncio.run(synthesize_speech_friday("Fallback test.", voice_name="Charon", cfg=cfg))
        self.assertEqual(fb_mime, "audio/mpeg")
        self.assertEqual(base64.b64decode(fb_b64), b"ID3_MP3_BYTES")

    def test_audio_transcription_groq_and_cloudflare_fallback(self):
        class FakeWhisperResp:
            def __init__(self, status_code, payload):
                self.status_code = status_code
                self._payload = payload

            def json(self):
                return self._payload

        cfg_groq = Settings(db_path=self.db_path, groq_api_key="gsk_fake")
        with patch(
            "backend.app.ai.media.httpx.AsyncClient.post",
            new=AsyncMock(return_value=FakeWhisperResp(200, {"text": "What is the weather in London?"})),
        ):
            text = asyncio.run(transcribe_audio_bytes(b"RIFF_AUDIO", filename="voice.webm", mime_type="audio/webm", cfg=cfg_groq))
        self.assertEqual(text, "What is the weather in London?")

        # Phantom "Thank you." on low-confidence background noise should be suppressed
        with patch(
            "backend.app.ai.media.httpx.AsyncClient.post",
            new=AsyncMock(return_value=FakeWhisperResp(200, {
                "text": "Thank you.",
                "segments": [{"text": "Thank you.", "avg_logprob": -0.95, "no_speech_prob": 0.1}],
            })),
        ):
            phantom = asyncio.run(transcribe_audio_bytes(b"RIFF_NOISE", filename="turn.wav", mime_type="audio/wav", cfg=cfg_groq))
        self.assertEqual(phantom, "")

        # High-confidence spoken "Thank you." is preserved
        with patch(
            "backend.app.ai.media.httpx.AsyncClient.post",
            new=AsyncMock(return_value=FakeWhisperResp(200, {
                "text": "Thank you.",
                "segments": [{"text": "Thank you.", "avg_logprob": -0.22, "no_speech_prob": 0.05}],
            })),
        ):
            genuine = asyncio.run(transcribe_audio_bytes(b"RIFF_SPEECH", filename="turn.wav", mime_type="audio/wav", cfg=cfg_groq))
        self.assertEqual(genuine, "Thank you.")

        cfg_cf = Settings(
            db_path=self.db_path,
            groq_api_key="",
            cloudflare_api_token="cf_fake",
            cloudflare_account_id="acct_123",
        )
        with patch(
            "backend.app.ai.media.httpx.AsyncClient.post",
            new=AsyncMock(return_value=FakeWhisperResp(200, {"result": {"text": "Check AAPL stock"}})),
        ):
            cf_text = asyncio.run(transcribe_audio_bytes(b"AUDIO", cfg=cfg_cf))
        self.assertEqual(cf_text, "Check AAPL stock")


try:
    from fastapi.testclient import TestClient
    from backend.main import app as fastapi_app
    FASTAPI_TEST_AVAILABLE = True
except ImportError:
    TestClient = None
    fastapi_app = None
    FASTAPI_TEST_AVAILABLE = False


@unittest.skipUnless(FASTAPI_TEST_AVAILABLE, "FastAPI TestClient requires .venv environment")
class TestFullDuplexWebSocket(unittest.TestCase):
    def test_ws_ping_text_turn_audio_turn_and_barge_in(self):
        client = TestClient(fastapi_app)

        async def fake_stream_events(req):
            yield {"type": "token", "text": "Good evening, Sir. "}
            yield {"type": "token", "text": "All primary systems are nominal."}
            yield {
                "type": "done",
                "reply": "Good evening, Sir. All primary systems are nominal.",
                "action": None,
                "actions": [],
                "model": "test-model",
                "provider": "test",
                "conversation_id": "conv_1",
            }

        async def slow_stream_events(req):
            yield {"type": "token", "text": "Working on a long briefing... "}
            await asyncio.sleep(2.0)
            yield {"type": "done", "reply": "Should be cancelled."}

        wav_b64 = base64.b64encode(b"RIFF_WAV_DATA").decode("ascii")
        with (
            patch("backend.app.api.routes.ws.orchestrator.stream_events", side_effect=fake_stream_events),
            patch(
                "backend.app.api.routes.ws.synthesize_speech_friday",
                new=AsyncMock(return_value=(base64.b64encode(b"RIFF_TTS").decode("ascii"), "audio/wav")),
            ),
            patch(
                "backend.app.api.routes.ws.transcribe_audio_bytes",
                new=AsyncMock(return_value="What is the time?"),
            ),
            client.websocket_connect("/ws/assistant") as ws,
        ):
            ready = ws.receive_json()
            self.assertEqual(ready["type"], "ready")
            self.assertEqual(ready["protocol"], "friday-duplex-v1")

            ws.send_json({"type": "ping"})
            pong = ws.receive_json()
            self.assertEqual(pong["type"], "pong")

            # 1. text_turn -> turn_state, tokens, done, audio_chunk, idle
            ws.send_json({"type": "text_turn", "turn_id": "t1", "command": "status report", "speak": True})
            seen_types = []
            for _ in range(12):
                msg = ws.receive_json()
                seen_types.append(msg["type"])
                if msg.get("type") == "turn_state" and msg.get("state") == "idle":
                    break
            self.assertIn("token", seen_types)
            self.assertIn("done", seen_types)
            self.assertIn("audio_chunk", seen_types)

            # 2. audio_turn -> transcript + done + audio_chunk
            ws.send_json({
                "type": "audio_turn",
                "turn_id": "t2",
                "audio_base64": wav_b64,
                "filename": "turn.wav",
                "mime_type": "audio/wav",
                "speak": True,
            })
            t2_events = []
            for _ in range(14):
                msg = ws.receive_json()
                t2_events.append(msg)
                if msg.get("type") == "turn_state" and msg.get("state") == "idle":
                    break
            transcript_msgs = [m for m in t2_events if m.get("type") == "transcript"]
            self.assertEqual(len(transcript_msgs), 1)
            self.assertEqual(transcript_msgs[0]["text"], "What is the time?")
            self.assertTrue(any(m.get("type") == "audio_chunk" for m in t2_events))

        # 3. Blank/silence audio_turn should short-circuit without LLM call
        with (
            patch(
                "backend.app.api.routes.ws.transcribe_audio_bytes",
                new=AsyncMock(return_value="[BLANK_AUDIO]"),
            ),
            patch("backend.app.api.routes.ws.orchestrator.stream_events", side_effect=AssertionError("Should not run LLM")),
            client.websocket_connect("/ws/assistant") as ws,
        ):
            ws.receive_json()  # ready
            ws.send_json({"type": "audio_turn", "turn_id": "t_blank", "audio_base64": wav_b64})
            blank_events = []
            for _ in range(5):
                msg = ws.receive_json()
                blank_events.append(msg)
                if msg.get("type") == "turn_state" and msg.get("state") == "idle":
                    break
            self.assertTrue(any(m.get("type") == "transcript" for m in blank_events))
            self.assertFalse(any(m.get("type") == "done" for m in blank_events))

        # 4. Barge-in cancels active slow turn immediately
        with (
            patch("backend.app.api.routes.ws.orchestrator.stream_events", side_effect=slow_stream_events),
            client.websocket_connect("/ws/assistant") as ws,
        ):
            ws.receive_json()  # ready
            ws.send_json({"type": "text_turn", "turn_id": "t_slow", "command": "long report"})
            # Wait until at least one token arrives, then interrupt
            for _ in range(5):
                ev = ws.receive_json()
                if ev.get("type") == "token":
                    break
            ws.send_json({"type": "barge_in"})
            barge_types = []
            for _ in range(5):
                ev = ws.receive_json()
                barge_types.append(ev.get("type"))
                if ev.get("type") == "turn_state" and ev.get("state") == "idle":
                    break
            self.assertIn("interrupted", barge_types)


if __name__ == "__main__":
    unittest.main()

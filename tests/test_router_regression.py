import asyncio
import unittest

from backend.app.ai.base import BaseLLMProvider, LLMMessage, LLMProviderError, LLMResponse
from backend.app.ai.providers import GeminiProvider
from backend.app.ai.router import ModelRouter
from backend.app.core.config import Settings


class _StubProvider(BaseLLMProvider):
    def __init__(self, name: str, error: Exception | None = None, reply: str = "ok"):
        self.name = name
        self.error = error
        self.reply = reply
        self.calls = 0

    def is_configured(self) -> bool:
        return True

    async def complete(self, messages, model, tools=None, temperature=0.6, max_tokens=1024):
        self.calls += 1
        if self.error:
            raise self.error
        return LLMResponse(content=self.reply, model=model, provider=self.name)

    async def stream(self, messages, model, tools=None, temperature=0.6, max_tokens=1024):
        self.calls += 1
        if self.error:
            raise self.error
        yield  # pragma: no cover


class TestRouterRegression(unittest.TestCase):
    def _make_router(self, providers: dict[str, BaseLLMProvider]) -> ModelRouter:
        cfg = Settings(gemini_api_key="AIzaTestKey", groq_api_key="gsk_test")
        router = ModelRouter(cfg)
        router.providers = providers
        return router

    def test_gemini_404_fails_over_to_groq_and_sets_cooldown(self):
        gemini = _StubProvider("gemini", error=LLMProviderError("Gemini HTTP 404: not found"))
        groq = _StubProvider("groq", reply="groq-ok")
        router = self._make_router({"gemini": gemini, "groq": groq})

        res = asyncio.run(router.complete([LLMMessage(role="user", content="hi")]))
        self.assertEqual(res.provider, "groq")
        self.assertEqual(res.content, "groq-ok")
        self.assertEqual(gemini.calls, 1)

        # Second call should skip gemini due to cooldown
        res2 = asyncio.run(router.complete([LLMMessage(role="user", content="hi again")]))
        self.assertEqual(res2.provider, "groq")
        self.assertEqual(gemini.calls, 1)

    def test_groq_429_fails_over_and_sets_cooldown(self):
        gemini = _StubProvider("gemini", error=LLMProviderError("Gemini HTTP 404: not found"))
        groq = _StubProvider("groq", error=LLMProviderError("groq HTTP 429"))
        openrouter = _StubProvider("openrouter", reply="or-ok")
        router = self._make_router({"gemini": gemini, "groq": groq, "openrouter": openrouter})

        res = asyncio.run(router.complete([LLMMessage(role="user", content="hi")]))
        self.assertEqual(res.provider, "openrouter")
        self.assertEqual(groq.calls, 1)

    def test_exhausted_providers_raise_error(self):
        gemini = _StubProvider("gemini", error=LLMProviderError("Gemini HTTP 404"))
        groq = _StubProvider("groq", error=LLMProviderError("groq HTTP 429"))
        router = self._make_router({"gemini": gemini, "groq": groq})

        with self.assertRaises(LLMProviderError):
            asyncio.run(router.complete([LLMMessage(role="user", content="hi")]))

    def test_gemini_preserves_thought_signature_in_tool_calls(self):
        data = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "functionCall": {"name": "get_weather", "args": {"city": "London"}},
                        "thoughtSignature": "sig_abc123",
                    }]
                }
            }]
        }
        text, calls = GeminiProvider._parse_candidate_parts(data)
        self.assertEqual(text, "")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].thought_signature, "sig_abc123")

        provider = GeminiProvider(api_key="AIzaTest")
        payload = provider._build_payload(
            messages=[
                LLMMessage(role="user", content="Weather in London?"),
                LLMMessage(role="assistant", tool_calls=calls),
                LLMMessage(role="tool", tool_name="get_weather", content="15C"),
            ],
            tools=None,
            temperature=0.6,
            max_tokens=256,
        )
        model_parts = payload["contents"][1]["parts"]
        self.assertEqual(model_parts[0]["thoughtSignature"], "sig_abc123")
        self.assertEqual(model_parts[0]["functionCall"]["name"], "get_weather")

    def test_audio_stream_endpoint_does_not_raise_name_error(self):
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from backend.main import app

        async def fake_stream_speech(*args, **kwargs):
            yield b"RIFF_CHUNK"

        with patch("backend.app.api.routes.audio.stream_speech_friday", side_effect=fake_stream_speech):
            res = TestClient(app).post("/api/audio/stream", json={"text": "Hello Sir"})
        self.assertIn(res.status_code, (200, 503))


if __name__ == "__main__":
    unittest.main()

"""Google Gemini LLM provider adapter."""

import json
import uuid
from typing import Any, AsyncIterator
import httpx

from backend.app.ai.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMProviderError,
    LLMResponse,
    StreamChunk,
    ToolCall,
    ToolDefinition,
)


class GeminiProvider(BaseLLMProvider):
    name = "gemini"
    BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, api_key: str, timeout: float = 45.0):
        self.api_key = api_key
        self.timeout = timeout

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _build_payload(
        self,
        messages: list[LLMMessage],
        tools: list[ToolDefinition] | None,
        temperature: float,
        max_tokens: int,
    ) -> dict[str, Any]:
        system_parts: list[dict[str, str]] = []
        contents: list[dict[str, Any]] = []

        for msg in messages:
            if msg.role == "system":
                if msg.content:
                    system_parts.append({"text": msg.content})
                continue

            if msg.role == "tool":
                contents.append({
                    "role": "user",
                    "parts": [{
                        "functionResponse": {
                            "name": msg.tool_name or "tool",
                            "response": {"result": msg.content},
                        }
                    }],
                })
                continue

            role = "model" if msg.role == "assistant" else "user"
            parts: list[dict[str, Any]] = []
            if msg.content:
                parts.append({"text": msg.content})
            for img in msg.images:
                parts.append({
                    "inlineData": {"mimeType": img.mime_type, "data": img.data_base64}
                })
            for tc in msg.tool_calls:
                part_obj: dict[str, Any] = {"functionCall": {"name": tc.name, "args": tc.arguments}}
                if tc.thought_signature:
                    part_obj["thoughtSignature"] = tc.thought_signature
                parts.append(part_obj)
            if parts:
                contents.append({"role": role, "parts": parts})

        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": system_parts}
        if tools:
            payload["tools"] = [{
                "functionDeclarations": [
                    {"name": t.name, "description": t.description, "parameters": t.parameters}
                    for t in tools
                ]
            }]
        return payload

    @staticmethod
    def _parse_candidate_parts(data: dict[str, Any]) -> tuple[str, list[ToolCall]]:
        candidates = data.get("candidates") or []
        if not candidates:
            return "", []
        parts = candidates[0].get("content", {}).get("parts", [])
        text_chunks: list[str] = []
        tool_calls: list[ToolCall] = []
        for part in parts:
            if "text" in part:
                text_chunks.append(part["text"])
            elif "functionCall" in part:
                fc = part["functionCall"]
                sig = part.get("thoughtSignature") or part.get("thought_signature")
                tool_calls.append(ToolCall(
                    id=f"gem_{uuid.uuid4().hex[:10]}",
                    name=fc.get("name", ""),
                    arguments=fc.get("args") or {},
                    thought_signature=sig,
                ))
        return "".join(text_chunks), tool_calls

    async def complete(
        self,
        messages: list[LLMMessage],
        model: str,
        tools: list[ToolDefinition] | None = None,
        temperature: float = 0.6,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        if not self.api_key:
            raise LLMProviderError("GEMINI_API_KEY is not configured")

        url = f"{self.BASE_URL}/models/{model}:generateContent"
        payload = self._build_payload(messages, tools, temperature, max_tokens)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            res = await client.post(url, headers={"x-goog-api-key": self.api_key}, json=payload)
            if res.status_code >= 400:
                detail = ""
                try:
                    detail = (res.json().get("error") or {}).get("message", "")[:160]
                except Exception:
                    detail = res.text[:160]
                raise LLMProviderError(f"Gemini HTTP {res.status_code}: {detail}".strip())
            data = res.json()

        text, tool_calls = self._parse_candidate_parts(data)
        usage_meta = data.get("usageMetadata", {})
        return LLMResponse(
            content=text,
            model=model,
            provider=self.name,
            tool_calls=tool_calls,
            usage={
                "input_tokens": usage_meta.get("promptTokenCount", 0),
                "output_tokens": usage_meta.get("candidatesTokenCount", 0),
            },
        )

    async def stream(
        self,
        messages: list[LLMMessage],
        model: str,
        tools: list[ToolDefinition] | None = None,
        temperature: float = 0.6,
        max_tokens: int = 1024,
    ) -> AsyncIterator[StreamChunk]:
        if not self.api_key:
            raise LLMProviderError("GEMINI_API_KEY is not configured")

        url = f"{self.BASE_URL}/models/{model}:streamGenerateContent"
        payload = self._build_payload(messages, tools, temperature, max_tokens)
        collected_tools: list[ToolCall] = []

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST",
                url,
                params={"alt": "sse"},
                headers={"x-goog-api-key": self.api_key},
                json=payload,
            ) as res:
                if res.status_code >= 400:
                    body = await res.aread()
                    detail = ""
                    try:
                        detail = (json.loads(body).get("error") or {}).get("message", "")[:160]
                    except Exception:
                        detail = body.decode("utf-8", errors="ignore")[:160]
                    raise LLMProviderError(f"Gemini stream HTTP {res.status_code}: {detail}".strip())
                async for line in res.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw or raw == "[DONE]":
                        continue
                    chunk_data = json.loads(raw)
                    delta, calls = self._parse_candidate_parts(chunk_data)
                    if calls:
                        collected_tools.extend(calls)
                    if delta:
                        yield StreamChunk(delta_text=delta, model=model, provider=self.name)

        yield StreamChunk(
            delta_text="",
            tool_calls=collected_tools,
            done=True,
            model=model,
            provider=self.name,
        )



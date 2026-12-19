"""Async HTTP/SSE adapters for Gemini, OpenAI-compatible (Groq/OpenRouter/Mistral/Cloudflare/OpenAI/Ollama), and Claude."""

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


def _safe_json_loads(raw: str) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except json.JSONDecodeError:
        return {"raw": raw}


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


class OpenAICompatibleProvider(BaseLLMProvider):
    """Provider for Groq, OpenRouter, Mistral, Cloudflare AI, OpenAI, and Ollama /v1 endpoints."""

    def __init__(
        self,
        name: str,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        allow_empty_key: bool = False,
        extra_headers: dict[str, str] | None = None,
        timeout: float = 45.0,
    ):
        self.name = name
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.allow_empty_key = allow_empty_key
        self.extra_headers = extra_headers or {}
        self.timeout = timeout

    def is_configured(self) -> bool:
        return bool(self.api_key) or self.allow_empty_key

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", **self.extra_headers}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    @staticmethod
    def _build_messages(messages: list[LLMMessage]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for msg in messages:
            if msg.role == "tool":
                out.append({
                    "role": "tool",
                    "tool_call_id": msg.tool_call_id or "call_0",
                    "content": msg.content,
                })
                continue

            entry: dict[str, Any] = {"role": msg.role}
            if msg.images:
                parts: list[dict[str, Any]] = []
                if msg.content:
                    parts.append({"type": "text", "text": msg.content})
                for img in msg.images:
                    parts.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:{img.mime_type};base64,{img.data_base64}"},
                    })
                entry["content"] = parts
            else:
                entry["content"] = msg.content

            if msg.tool_calls:
                entry["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                    }
                    for tc in msg.tool_calls
                ]
            out.append(entry)
        return out

    @staticmethod
    def _build_tools(tools: list[ToolDefinition] | None) -> list[dict[str, Any]] | None:
        if not tools:
            return None
        return [
            {
                "type": "function",
                "function": {"name": t.name, "description": t.description, "parameters": t.parameters},
            }
            for t in tools
        ]

    async def complete(
        self,
        messages: list[LLMMessage],
        model: str,
        tools: list[ToolDefinition] | None = None,
        temperature: float = 0.6,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        if not self.is_configured():
            raise LLMProviderError(f"{self.name} is not configured")

        payload: dict[str, Any] = {
            "model": model,
            "messages": self._build_messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        built_tools = self._build_tools(tools)
        if built_tools:
            payload["tools"] = built_tools

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            res = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            if res.status_code >= 400:
                raise LLMProviderError(f"{self.name} HTTP {res.status_code}")
            data = res.json()

        choice = (data.get("choices") or [{}])[0].get("message", {})
        tool_calls = [
            ToolCall(
                id=tc.get("id") or f"oai_{uuid.uuid4().hex[:10]}",
                name=tc.get("function", {}).get("name", ""),
                arguments=_safe_json_loads(tc.get("function", {}).get("arguments", "")),
            )
            for tc in (choice.get("tool_calls") or [])
        ]
        usage = data.get("usage", {})
        return LLMResponse(
            content=choice.get("content") or "",
            model=model,
            provider=self.name,
            tool_calls=tool_calls,
            usage={
                "input_tokens": usage.get("prompt_tokens", 0),
                "output_tokens": usage.get("completion_tokens", 0),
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
        if not self.is_configured():
            raise LLMProviderError(f"{self.name} is not configured")

        payload: dict[str, Any] = {
            "model": model,
            "messages": self._build_messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        built_tools = self._build_tools(tools)
        if built_tools:
            payload["tools"] = built_tools

        tool_acc: dict[int, dict[str, str]] = {}

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as res:
                if res.status_code >= 400:
                    raise LLMProviderError(f"{self.name} stream HTTP {res.status_code}")

                async for line in res.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw or raw == "[DONE]":
                        continue
                    chunk_data = json.loads(raw)
                    delta = (chunk_data.get("choices") or [{}])[0].get("delta", {})
                    if delta.get("content"):
                        yield StreamChunk(delta_text=delta["content"], model=model, provider=self.name)
                    for tc in delta.get("tool_calls") or []:
                        idx = tc.get("index", 0)
                        slot = tool_acc.setdefault(idx, {"id": "", "name": "", "args": ""})
                        if tc.get("id"):
                            slot["id"] = tc["id"]
                        fn = tc.get("function") or {}
                        if fn.get("name"):
                            slot["name"] += fn["name"]
                        if fn.get("arguments"):
                            slot["args"] += fn["arguments"]

        parsed_tools = [
            ToolCall(
                id=slot["id"] or f"oai_{uuid.uuid4().hex[:10]}",
                name=slot["name"],
                arguments=_safe_json_loads(slot["args"]),
            )
            for _, slot in sorted(tool_acc.items())
            if slot["name"]
        ]
        yield StreamChunk(
            delta_text="",
            tool_calls=parsed_tools,
            done=True,
            model=model,
            provider=self.name,
        )


class AnthropicProvider(BaseLLMProvider):
    name = "anthropic"
    BASE_URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, api_key: str, timeout: float = 45.0):
        self.api_key = api_key
        self.timeout = timeout

    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def complete(
        self,
        messages: list[LLMMessage],
        model: str,
        tools: list[ToolDefinition] | None = None,
        temperature: float = 0.6,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        if not self.api_key:
            raise LLMProviderError("ANTHROPIC_API_KEY is not configured")

        system_chunks: list[str] = []
        convo: list[dict[str, Any]] = []
        for msg in messages:
            if msg.role == "system":
                if msg.content:
                    system_chunks.append(msg.content)
                continue
            if msg.role == "tool":
                convo.append({
                    "role": "user",
                    "content": [{"type": "tool_result", "tool_use_id": msg.tool_call_id or "tool_0", "content": msg.content}],
                })
                continue
            blocks: list[dict[str, Any]] = []
            if msg.content:
                blocks.append({"type": "text", "text": msg.content})
            for img in msg.images:
                blocks.append({
                    "type": "image",
                    "source": {"type": "base64", "media_type": img.mime_type, "data": img.data_base64},
                })
            for tc in msg.tool_calls:
                blocks.append({"type": "tool_use", "id": tc.id, "name": tc.name, "input": tc.arguments})
            if blocks:
                convo.append({"role": msg.role, "content": blocks})

        payload: dict[str, Any] = {
            "model": model,
            "messages": convo,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if system_chunks:
            payload["system"] = "\n\n".join(system_chunks)
        if tools:
            payload["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.parameters}
                for t in tools
            ]

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            res = await client.post(self.BASE_URL, headers=headers, json=payload)
            if res.status_code >= 400:
                raise LLMProviderError(f"Anthropic HTTP {res.status_code}")
            data = res.json()

        texts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in data.get("content", []):
            if block.get("type") == "text":
                texts.append(block.get("text", ""))
            elif block.get("type") == "tool_use":
                tool_calls.append(ToolCall(
                    id=block.get("id") or f"ant_{uuid.uuid4().hex[:10]}",
                    name=block.get("name", ""),
                    arguments=block.get("input") or {},
                ))
        usage = data.get("usage", {})
        return LLMResponse(
            content="".join(texts),
            model=model,
            provider=self.name,
            tool_calls=tool_calls,
            usage={"input_tokens": usage.get("input_tokens", 0), "output_tokens": usage.get("output_tokens", 0)},
        )

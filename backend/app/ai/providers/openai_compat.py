"""OpenAI-compatible LLM provider adapter (Groq, OpenRouter, Mistral, Cloudflare, OpenAI, Ollama)."""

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



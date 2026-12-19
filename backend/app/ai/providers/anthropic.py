"""Anthropic Claude LLM provider adapter."""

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

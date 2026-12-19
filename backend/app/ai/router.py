"""Tiered multi-model LLM router with automatic failover."""

from dataclasses import dataclass
import time
from typing import AsyncIterator

from backend.app.ai.base import (
    BaseLLMProvider,
    LLMMessage,
    LLMProviderError,
    LLMResponse,
    StreamChunk,
    ToolDefinition,
)
from backend.app.ai.providers import (
    AnthropicProvider,
    GeminiProvider,
    OpenAICompatibleProvider,
)
from backend.app.core.config import Settings, settings as default_settings
from backend.app.core.logging import logger


@dataclass(frozen=True)
class ModelTarget:
    provider: str
    model: str
    tier: str
    label: str


class ModelRouter:
    """Routes prompts across Gemini, Groq, OpenRouter, Mistral, Cloudflare AI, OpenAI, Claude, and Ollama."""

    def __init__(self, cfg: Settings | None = None):
        self.cfg = cfg or default_settings
        self._cooldowns: dict[str, float] = {}
        cf_base = (
            f"https://api.cloudflare.com/client/v4/accounts/{self.cfg.cloudflare_account_id}/ai/v1"
            if self.cfg.cloudflare_account_id
            else ""
        )
        self.providers: dict[str, BaseLLMProvider] = {
            "gemini": GeminiProvider(self.cfg.gemini_api_key),
            "groq": OpenAICompatibleProvider(
                name="groq",
                api_key=self.cfg.groq_api_key,
                base_url="https://api.groq.com/openai/v1",
            ),
            "openrouter": OpenAICompatibleProvider(
                name="openrouter",
                api_key=self.cfg.openrouter_api_key,
                base_url="https://openrouter.ai/api/v1",
                extra_headers={
                    "HTTP-Referer": "https://friday-eight-sigma.vercel.app",
                    "X-Title": "FRIDAY AI Assistant",
                },
            ),
            "mistral": OpenAICompatibleProvider(
                name="mistral",
                api_key=self.cfg.mistral_api_key,
                base_url="https://api.mistral.ai/v1",
            ),
            "cloudflare": OpenAICompatibleProvider(
                name="cloudflare",
                api_key=self.cfg.cloudflare_api_token if cf_base else "",
                base_url=cf_base or "https://api.cloudflare.com/client/v4",
            ),
            "openai": OpenAICompatibleProvider(
                name="openai",
                api_key=self.cfg.openai_api_key,
                base_url="https://api.openai.com/v1",
            ),
            "anthropic": AnthropicProvider(self.cfg.anthropic_api_key),
            "ollama": OpenAICompatibleProvider(
                name="ollama",
                api_key="",
                base_url=self.cfg.ollama_base_url,
                allow_empty_key=self.cfg.ollama_enabled,
            ),
        }

    def available_models(self) -> list[dict[str, str]]:
        catalog = [
            ModelTarget("gemini", self.cfg.gemini_fast_model, "fast", "Gemini Flash"),
            ModelTarget("gemini", self.cfg.gemini_reasoning_model, "reasoning", "Gemini Pro"),
            ModelTarget("groq", self.cfg.groq_model, "fast", "Groq GPT-OSS 20B"),
            ModelTarget("groq", "openai/gpt-oss-120b", "reasoning", "Groq GPT-OSS 120B"),
            ModelTarget("openrouter", self.cfg.openrouter_model, "fast", "OpenRouter Free Auto"),
            ModelTarget("openrouter", "deepseek/deepseek-r1-0528:free", "reasoning", "OpenRouter DeepSeek R1 (Free)"),
            ModelTarget("mistral", self.cfg.mistral_model, "fast", "Mistral Small"),
            ModelTarget("mistral", "codestral-latest", "reasoning", "Mistral Codestral"),
            ModelTarget("cloudflare", self.cfg.cloudflare_llm_model, "fast", "Cloudflare Llama 3.3"),
            ModelTarget("openai", self.cfg.openai_fast_model, "fast", "GPT-4o Mini"),
            ModelTarget("openai", self.cfg.openai_reasoning_model, "reasoning", "GPT-4o"),
            ModelTarget("anthropic", self.cfg.anthropic_model, "reasoning", "Claude Sonnet"),
            ModelTarget("ollama", self.cfg.ollama_model, "local", f"Local Ollama ({self.cfg.ollama_model})"),
        ]
        return [
            {
                "id": f"{item.provider}:{item.model}",
                "provider": item.provider,
                "model": item.model,
                "tier": item.tier,
                "label": item.label,
            }
            for item in catalog
            if (prov := self.providers.get(item.provider)) and prov.is_configured()
        ]

    def has_any_provider(self) -> bool:
        return any(p.is_configured() for p in self.providers.values())

    def resolve_candidates(self, preference: str = "auto", has_images: bool = False) -> list[tuple[str, str]]:
        pref = (preference or "auto").strip().lower()
        default_map = {
            "gemini": self.cfg.gemini_fast_model,
            "groq": self.cfg.groq_vision_model if has_images else self.cfg.groq_model,
            "openrouter": self.cfg.openrouter_model,
            "mistral": self.cfg.mistral_vision_model if has_images else self.cfg.mistral_model,
            "cloudflare": self.cfg.cloudflare_llm_model,
            "openai": self.cfg.openai_reasoning_model if has_images else self.cfg.openai_fast_model,
            "anthropic": self.cfg.anthropic_model,
            "ollama": self.cfg.ollama_model,
        }

        if ":" in pref:
            prov_name, model_name = pref.split(":", 1)
            prov = self.providers.get(prov_name)
            ordered = [(prov_name, model_name)] if (prov and prov.is_configured()) else []
        elif pref in self.providers and self.providers[pref].is_configured():
            ordered = [(pref, default_map[pref])]
        elif has_images:
            ordered = [
                ("gemini", self.cfg.gemini_fast_model),
                ("groq", self.cfg.groq_vision_model),
                ("mistral", self.cfg.mistral_vision_model),
                ("openai", self.cfg.openai_reasoning_model),
                ("anthropic", self.cfg.anthropic_model),
                ("openrouter", self.cfg.openrouter_model),
            ]
        elif pref == "reasoning":
            ordered = [
                ("gemini", self.cfg.gemini_reasoning_model),
                ("groq", "openai/gpt-oss-120b"),
                ("openrouter", "deepseek/deepseek-r1-0528:free"),
                ("mistral", "codestral-latest"),
                ("openai", self.cfg.openai_reasoning_model),
                ("anthropic", self.cfg.anthropic_model),
                ("cloudflare", self.cfg.cloudflare_llm_model),
                ("ollama", self.cfg.ollama_model),
            ]
        else:
            gemini_first = self.cfg.gemini_api_key.startswith(("AIza", "AQ."))
            ordered = (
                [("gemini", self.cfg.gemini_fast_model)] if gemini_first else []
            ) + [
                ("groq", self.cfg.groq_model),
                ("openrouter", self.cfg.openrouter_model),
                ("mistral", self.cfg.mistral_model),
                ("cloudflare", self.cfg.cloudflare_llm_model),
                ("gemini", self.cfg.gemini_fast_model),
                ("openai", self.cfg.openai_fast_model),
                ("anthropic", self.cfg.anthropic_model),
                ("ollama", self.cfg.ollama_model),
            ]

        fallbacks = [
            ("groq", default_map["groq"]),
            ("openrouter", default_map["openrouter"]),
            ("mistral", default_map["mistral"]),
            ("cloudflare", default_map["cloudflare"]),
            ("gemini", default_map["gemini"]),
            ("openai", default_map["openai"]),
            ("anthropic", default_map["anthropic"]),
            ("ollama", default_map["ollama"]),
        ]
        seen: set[tuple[str, str]] = set()
        deduped: list[tuple[str, str]] = []
        for pair in ordered + fallbacks:
            if pair not in seen:
                deduped.append(pair)
                seen.add(pair)

        now = time.monotonic()
        configured = [
            (p, m)
            for (p, m) in deduped
            if p in self.providers and self.providers[p].is_configured()
        ]
        active = [(p, m) for (p, m) in configured if self._cooldowns.get(p, 0.0) <= now]
        return active or configured

    def _record_failure(self, provider: str, exc: Exception) -> None:
        msg = str(exc)
        if "HTTP 429" in msg:
            self._cooldowns[provider] = time.monotonic() + 30.0
        elif any(code in msg for code in ("HTTP 404", "HTTP 401", "HTTP 403")):
            self._cooldowns[provider] = time.monotonic() + 60.0

    async def complete(
        self,
        messages: list[LLMMessage],
        preference: str = "auto",
        tools: list[ToolDefinition] | None = None,
        temperature: float = 0.6,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        has_images = any(bool(m.images) for m in messages)
        candidates = self.resolve_candidates(preference=preference, has_images=has_images)
        if not candidates:
            raise LLMProviderError("No LLM providers are configured.")

        errors: list[str] = []
        for prov_name, model_name in candidates:
            try:
                return await self.providers[prov_name].complete(
                    messages=messages,
                    model=model_name,
                    tools=tools,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
            except Exception as exc:
                self._record_failure(prov_name, exc)
                logger.warning(f"LLM complete failed on {prov_name}:{model_name}: {exc}")
                errors.append(f"{prov_name}:{model_name}")

        raise LLMProviderError("All LLM providers failed: " + ", ".join(errors))

    async def stream(
        self,
        messages: list[LLMMessage],
        preference: str = "auto",
        tools: list[ToolDefinition] | None = None,
        temperature: float = 0.6,
        max_tokens: int = 1024,
    ) -> AsyncIterator[StreamChunk]:
        has_images = any(bool(m.images) for m in messages)
        candidates = self.resolve_candidates(preference=preference, has_images=has_images)
        if not candidates:
            raise LLMProviderError("No LLM providers are configured.")

        errors: list[str] = []
        for prov_name, model_name in candidates:
            emitted = False
            try:
                async for chunk in self.providers[prov_name].stream(
                    messages=messages,
                    model=model_name,
                    tools=tools,
                    temperature=temperature,
                    max_tokens=max_tokens,
                ):
                    emitted = True
                    yield chunk
                return
            except Exception as exc:
                self._record_failure(prov_name, exc)
                logger.warning(f"LLM stream failed on {prov_name}:{model_name}: {exc}")
                errors.append(f"{prov_name}:{model_name}")
                if emitted:
                    raise LLMProviderError(f"Stream interrupted on {prov_name}:{model_name}") from exc

        raise LLMProviderError("All LLM providers failed: " + ", ".join(errors))

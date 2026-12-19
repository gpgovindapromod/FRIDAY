"""Centralized, fail-closed application configuration."""

from dataclasses import dataclass, field
import os
from pathlib import Path
import secrets

try:
    from dotenv import load_dotenv

    _ROOT = Path(__file__).resolve().parents[3]
    load_dotenv(_ROOT / ".env")
    load_dotenv(_ROOT / "backend" / ".env")
except ImportError:
    pass

_WEAK_SECRETS = {
    "",
    "change-this-secret-in-production",
    "friday-dev-secret-change-in-prod",
    "friday-local-dev-jwt-secret-change-in-prod",
    "secret",
}


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


def _resolve_jwt_secret(env_mode: str) -> str:
    raw = os.environ.get("FRIDAY_JWT_SECRET", "").strip()
    if env_mode == "production":
        if len(raw) < 32 or raw in _WEAK_SECRETS:
            raise RuntimeError(
                "FRIDAY_JWT_SECRET must be set to a strong >=32-char secret when FRIDAY_ENV=production."
            )
        return raw
    if not raw or raw in _WEAK_SECRETS:
        return secrets.token_urlsafe(32)
    return raw


@dataclass
class Settings:
    """Validated runtime settings loaded from environment variables."""

    environment: str = field(
        default_factory=lambda: os.environ.get("FRIDAY_ENV", "development").strip().lower()
    )
    host: str = os.environ.get("HOST", "0.0.0.0")
    port: int = int(os.environ.get("PORT", "8080"))
    debug: bool = os.environ.get("FRIDAY_DEBUG", "false").lower() == "true"

    jwt_secret: str = ""
    jwt_issuer: str = "friday-api"
    jwt_audience: str = "friday-clients"
    jwt_ttl_seconds: int = int(os.environ.get("FRIDAY_JWT_TTL", "604800"))
    allow_guest_mode: bool = True
    allow_local_mode: bool = os.environ.get("FRIDAY_LOCAL_MODE", "0") == "1"

    cors_origins: list[str] = field(
        default_factory=lambda: _env_list(
            "CORS_ORIGINS",
            [
                "https://friday-eight-sigma.vercel.app",
                "http://localhost:5173",
            ],
        )
    )

    db_path: str = os.environ.get(
        "FRIDAY_DB_PATH",
        str(Path(__file__).resolve().parents[2] / "data" / "friday.db"),
    )

    # Payload & rate limits
    max_image_bytes: int = 4 * 1024 * 1024
    max_audio_bytes: int = 10 * 1024 * 1024
    rate_limit_chat_per_min: int = int(os.environ.get("RATE_LIMIT_CHAT", "40"))
    rate_limit_auth_per_min: int = int(os.environ.get("RATE_LIMIT_AUTH", "10"))

    # LLM providers
    gemini_api_key: str = os.environ.get("GEMINI_API_KEY", "")
    openai_api_key: str = os.environ.get("OPENAI_API_KEY", "")
    anthropic_api_key: str = os.environ.get("ANTHROPIC_API_KEY", "")
    groq_api_key: str = os.environ.get("GROQ_API_KEY", "")
    mistral_api_key: str = os.environ.get("MISTRAL_API_KEY", "")
    openrouter_api_key: str = os.environ.get("OPENROUTER_API_KEY", "")
    cloudflare_api_token: str = os.environ.get("CLOUDFLARE_API_TOKEN", "")
    cloudflare_account_id: str = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    ollama_base_url: str = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    ollama_model: str = os.environ.get("OLLAMA_MODEL", "llama3.1")
    ollama_enabled: bool = os.environ.get("OLLAMA_ENABLED", "false").lower() == "true"

    # Model IDs
    gemini_fast_model: str = os.environ.get("GEMINI_FAST_MODEL", "gemini-3.1-flash-lite-preview")
    gemini_reasoning_model: str = os.environ.get("GEMINI_REASONING_MODEL", "gemini-3-flash-preview")
    gemini_live_model: str = os.environ.get("GEMINI_LIVE_MODEL", "gemini-2.0-flash-live-001")
    gemini_tts_model: str = os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
    gemini_tts_fallback_model: str = os.environ.get("GEMINI_TTS_FALLBACK_MODEL", "gemini-3.1-flash-tts-preview")
    gemini_tts_lite_model: str = os.environ.get("GEMINI_TTS_LITE_MODEL", "gemini-3.8-flash-lite-tts")
    openai_fast_model: str = os.environ.get("OPENAI_FAST_MODEL", "gpt-4o-mini")
    openai_reasoning_model: str = os.environ.get("OPENAI_REASONING_MODEL", "gpt-4o")
    anthropic_model: str = os.environ.get("ANTHROPIC_MODEL", "claude-3-7-sonnet-latest")
    groq_model: str = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")
    groq_vision_model: str = os.environ.get("GROQ_VISION_MODEL", "openai/gpt-oss-20b")
    groq_whisper_model: str = os.environ.get("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo")
    groq_tts_model: str = os.environ.get("GROQ_TTS_MODEL", "canopylabs/orpheus-v1-english")
    mistral_model: str = os.environ.get("MISTRAL_MODEL", "mistral-small-latest")
    mistral_vision_model: str = os.environ.get("MISTRAL_VISION_MODEL", "pixtral-12b-2409")
    openrouter_model: str = os.environ.get("OPENROUTER_MODEL", "openrouter/free")
    cloudflare_llm_model: str = os.environ.get("CLOUDFLARE_LLM_MODEL", "@cf/meta/llama-3.3-70b-instruct-fp8-fast")
    cloudflare_embed_model: str = os.environ.get("CLOUDFLARE_EMBED_MODEL", "@cf/baai/bge-base-en-v1.5")
    cloudflare_image_model: str = os.environ.get("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
    default_tier: str = os.environ.get("FRIDAY_DEFAULT_TIER", "auto")

    # External tool API keys (no demo keys)
    openweather_api_key: str = os.environ.get("OPENWEATHER_API_KEY", "")
    omdb_api_key: str = os.environ.get("OMDB_API_KEY", "")
    tavily_api_key: str = os.environ.get("TAVILY_API_KEY", "")

    def __post_init__(self) -> None:
        if not self.jwt_secret:
            self.jwt_secret = _resolve_jwt_secret(self.environment)
        if "FRIDAY_ALLOW_GUEST" in os.environ:
            self.allow_guest_mode = os.environ["FRIDAY_ALLOW_GUEST"].lower() == "true"
        else:
            self.allow_guest_mode = self.environment != "production"


settings = Settings()

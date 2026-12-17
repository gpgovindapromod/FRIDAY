"""Authentication, rate-limiting, and shared orchestrator dependencies."""

from fastapi import Header, HTTPException, Request

from backend.app.ai.orchestrator import FRIDAYOrchestrator
from backend.app.core.config import settings
from backend.app.core.security import SlidingWindowLimiter, decode_access_token

orchestrator = FRIDAYOrchestrator()
rate_limiter = SlidingWindowLimiter()


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def get_current_user_id(authorization: str | None = Header(default=None)) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        payload = decode_access_token(token)
        if payload and payload.get("sub"):
            return str(payload["sub"])
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if settings.allow_guest_mode:
        return "guest"
    raise HTTPException(status_code=401, detail="Authentication required")


def enforce_chat_rate_limit(request: Request, user_id: str) -> None:
    key = f"chat:{user_id}:{client_ip(request)}"
    if not rate_limiter.allow(key, settings.rate_limit_chat_per_min, window_sec=60):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please wait a minute.")


def enforce_auth_rate_limit(request: Request) -> None:
    key = f"auth:{client_ip(request)}"
    if not rate_limiter.allow(key, settings.rate_limit_auth_per_min, window_sec=60):
        raise HTTPException(status_code=429, detail="Too many authentication attempts. Try again shortly.")

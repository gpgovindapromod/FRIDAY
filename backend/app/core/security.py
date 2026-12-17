"""Security primitives: password hashing, JWT tokens, SSRF/URL validation, and rate limiting."""

import base64
import hashlib
import hmac
import ipaddress
import json
import re
import secrets
import socket
import threading
import time
from typing import Any
from urllib.parse import urlparse

from backend.app.core.config import Settings, settings as default_settings

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
_PHONE_RE = re.compile(r"^\+?[0-9\s\-().]{5,24}$")
_PACKAGE_RE = re.compile(r"^[a-zA-Z0-9_.]{2,100}$")
_PBKDF2_ITERATIONS = 210_000


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 (210k iterations) with 16-byte salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), _PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time password verification supporting current and legacy PBKDF2 formats."""
    if not stored:
        return False
    parts = stored.split("$")
    if len(parts) == 4 and parts[0] == "pbkdf2_sha256":
        iters = int(parts[1])
        salt, expected_hex = parts[2], parts[3]
    elif len(parts) == 2:
        iters = 120_000
        salt, expected_hex = parts[0], parts[1]
    else:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iters)
    return hmac.compare_digest(dk.hex(), expected_hex)


def validate_username(username: str) -> str:
    cleaned = (username or "").strip().lower()
    if not _USERNAME_RE.match(cleaned):
        raise ValueError("Username must be 3-32 chars using letters, digits, _, ., or -.")
    return cleaned


def validate_password_strength(password: str) -> str:
    if not password or len(password) < 8 or len(password) > 128:
        raise ValueError("Password must be between 8 and 128 characters.")
    return password


def create_access_token(
    user_id: str,
    username: str,
    cfg: Settings | None = None,
    ttl_seconds: int | None = None,
) -> str:
    """Issue an HS256 JWT with issuer, audience, and jti claims."""
    c = cfg or default_settings
    ttl = ttl_seconds if ttl_seconds is not None else c.jwt_ttl_seconds
    now = int(time.time())
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": user_id,
                "username": username,
                "iss": c.jwt_issuer,
                "aud": c.jwt_audience,
                "jti": secrets.token_hex(12),
                "iat": now,
                "exp": now + ttl,
            },
            separators=(",", ":"),
        ).encode()
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url_encode(hmac.new(c.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def decode_access_token(token: str, cfg: Settings | None = None) -> dict[str, Any] | None:
    """Verify JWT signature, expiry, issuer, and audience."""
    c = cfg or default_settings
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        header = json.loads(_b64url_decode(header_b64))
        if header.get("alg") != "HS256":
            return None
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = _b64url_encode(
            hmac.new(c.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        )
        if not hmac.compare_digest(sig_b64, expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64))
        now = int(time.time())
        if int(payload.get("exp", 0)) < now:
            return None
        if payload.get("iss") != c.jwt_issuer or payload.get("aud") != c.jwt_audience:
            return None
        if not payload.get("sub"):
            return None
        return payload
    except Exception:
        return None


def _is_forbidden_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_external_url(url: str, check_dns: bool = False) -> str:
    """Validate an http/https URL and reject private/loopback/metadata SSRF targets."""
    raw = (url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http and https URLs are permitted.")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "metadata.google.internal"}:
        raise ValueError("Target hostname is not permitted.")

    try:
        if _is_forbidden_ip(host):
            raise ValueError("Private or loopback IP addresses are not permitted.")
    except ValueError as exc:
        if "not permitted" in str(exc):
            raise

    if check_dns:
        try:
            infos = socket.getaddrinfo(host, None)
            for _, _, _, _, sockaddr in infos:
                if _is_forbidden_ip(sockaddr[0]):
                    raise ValueError("Target resolves to a restricted network address.")
        except socket.gaierror as exc:
            raise ValueError(f"Could not resolve hostname '{host}'.") from exc

    return raw


def decode_base64_bounded(b64_data: str, max_bytes: int) -> bytes:
    """Decode base64 data while strictly enforcing a maximum decoded byte length."""
    if not b64_data:
        raise ValueError("Empty binary payload.")
    if len(b64_data) > (max_bytes * 4 // 3) + 16:
        raise ValueError(f"Payload exceeds maximum size of {max_bytes} bytes.")
    raw = base64.b64decode(b64_data, validate=True)
    if len(raw) > max_bytes:
        raise ValueError(f"Decoded payload exceeds maximum size of {max_bytes} bytes.")
    return raw


def sanitize_phone(phone: str) -> str:
    cleaned = (phone or "").strip()
    if not _PHONE_RE.match(cleaned):
        raise ValueError("Invalid phone number format.")
    return cleaned


def sanitize_package_name(pkg: str) -> str:
    cleaned = (pkg or "").strip()
    if not _PACKAGE_RE.match(cleaned):
        raise ValueError("Invalid Android package or app identifier.")
    return cleaned


class SlidingWindowLimiter:
    """Thread-safe in-memory sliding-window rate limiter with bounded memory pruning."""

    def __init__(self, max_keys: int = 10_000):
        self._buckets: dict[str, list[float]] = {}
        self._lock = threading.Lock()
        self._max_keys = max_keys

    def allow(self, key: str, limit: int, window_sec: int = 60) -> bool:
        now = time.time()
        with self._lock:
            if len(self._buckets) >= self._max_keys:
                stale = [k for k, ts in self._buckets.items() if not ts or now - ts[-1] >= window_sec]
                for k in stale:
                    del self._buckets[k]
            bucket = [t for t in self._buckets.get(key, []) if now - t < window_sec]
            if len(bucket) >= limit:
                self._buckets[key] = bucket
                return False
            bucket.append(now)
            self._buckets[key] = bucket
            return True

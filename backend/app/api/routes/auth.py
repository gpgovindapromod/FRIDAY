"""Authentication endpoints."""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from backend.app.api.deps import enforce_auth_rate_limit, get_current_user_id, orchestrator
from backend.app.core.security import (
    create_access_token,
    hash_password,
    validate_password_strength,
    validate_username,
    verify_password,
)

router = APIRouter()


class AuthPayload(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=60)




@router.post("/api/auth/register")
def register(body: AuthPayload, request: Request) -> dict[str, Any]:
    enforce_auth_rate_limit(request)
    try:
        uname = validate_username(body.username)
        pwd = validate_password_strength(body.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if orchestrator.memory.get_user_by_username(uname):
        raise HTTPException(status_code=409, detail="Username already exists")

    user = orchestrator.memory.create_user(
        username=uname,
        password_hash=hash_password(pwd),
        display_name=body.display_name.strip() or uname,
    )
    token = create_access_token(user["id"], user["username"])
    return {"success": True, "token": token, "user": user}


@router.post("/api/auth/login")
def login(body: AuthPayload, request: Request) -> dict[str, Any]:
    enforce_auth_rate_limit(request)
    user = orchestrator.memory.get_user_by_username(body.username.strip().lower())
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(user["id"], user["username"])
    return {
        "success": True,
        "token": token,
        "user": {"id": user["id"], "username": user["username"], "display_name": user["display_name"]},
    }


@router.get("/api/auth/me")
def me(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    user = orchestrator.memory.get_user(user_id)
    return {"success": True, "user": user or {"id": "guest", "username": "guest", "display_name": "Guest"}}



"""账号路由：当前身份、注册、登录、登出（注册/登录/登出仅 `MELEE_AUTH=account` 时开放）。

暂不发送邮箱验证码：邮箱只做格式校验和唯一性校验，不验证归属。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import accounts
from ..auth import ROLE_PERMISSIONS
from ..ratelimit import check as rate_check
from ..settings import settings
from .common import auth_config, db_path_of, guard

router = APIRouter()


@router.get("/me")
async def whoami(request: Request) -> dict[str, Any]:
    """当前身份与权限：匿名访客返回 anonymous，登录用户/API token 返回真实角色。"""
    principal, _ = guard(request, "read")
    permissions = ROLE_PERMISSIONS.get(principal.role, set())
    config = auth_config()
    return {
        "name": principal.name,
        "role": principal.role,
        "permissions": sorted(permissions),
        "auth": config.mode,
        "authenticated": principal.authenticated,
        "email": principal.email if principal.authenticated else "",
    }


class RegisterIn(BaseModel):
    username: str = Field(max_length=64)
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class LoginIn(BaseModel):
    identifier: str = ""
    username: str = ""
    email: str = ""
    password: str = ""


def _require_account_mode() -> None:
    if settings().auth != "account":
        raise HTTPException(status_code=400, detail="当前未启用账号功能")


def _limit_auth(request: Request) -> None:
    allowed, _remaining = rate_check(request, "auth")
    if not allowed:
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")


def _session_ttl() -> int:
    days = max(1, int(settings().account_session_days))
    return days * 86400


def _cookie_secure(request: Request) -> bool:
    return bool(settings().cookie_secure or request.url.scheme == "https")


def _set_session_cookie(response: Response, request: Request, token: str, ttl_s: int) -> None:
    response.set_cookie(
        key=accounts.SESSION_COOKIE,
        value=token,
        max_age=ttl_s,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(request),
        path="/",
    )


def _clear_session_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        key=accounts.SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(request),
    )


def _session_payload(user: dict[str, Any], expires_at: int) -> dict[str, Any]:
    return {"ok": True, "user": user, "expiresAt": expires_at}


@router.post("/auth/register", status_code=201)
async def register(body: RegisterIn, request: Request, response: Response) -> dict[str, Any]:
    _require_account_mode()
    _limit_auth(request)
    db_path = db_path_of(request)
    try:
        user = accounts.register_account(
            db_path,
            username=body.username,
            email=body.email,
            password=body.password,
        )
    except accounts.AccountError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from None
    token, expires_at = accounts.create_session(db_path, user["userId"], _session_ttl())
    _set_session_cookie(response, request, token, _session_ttl())
    return _session_payload(user, expires_at)


@router.post("/auth/login")
async def login(body: LoginIn, request: Request, response: Response) -> dict[str, Any]:
    _require_account_mode()
    _limit_auth(request)
    identifier = body.identifier.strip() or body.username.strip() or body.email.strip()
    if not identifier or not body.password:
        raise HTTPException(status_code=400, detail="请填写账号和密码")
    db_path = db_path_of(request)
    user = accounts.authenticate_account(db_path, identifier, body.password)
    if user is None:
        raise HTTPException(status_code=401, detail="账号/邮箱或密码错误")
    token, expires_at = accounts.create_session(db_path, user["userId"], _session_ttl())
    _set_session_cookie(response, request, token, _session_ttl())
    return _session_payload(user, expires_at)


@router.post("/auth/logout")
async def logout(request: Request, response: Response) -> dict[str, Any]:
    token = str(request.cookies.get(accounts.SESSION_COOKIE) or "")
    if token:
        accounts.revoke_session(db_path_of(request), token)
    _clear_session_cookie(response, request)
    return {"ok": True}

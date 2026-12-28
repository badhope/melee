"""鉴权与配额：把"谁在用"和"能用多少"分开管。

四种模式（按部署形态选）：
- `off`（默认）：只监听本机时不需要，任何请求都放行。
- `token`：请求头 `Authorization: Bearer <token>`，token 来自 `MELEE_API_TOKENS`
  （逗号分隔，格式 `name:token`）。适合小规模私有部署。
- `account`：本地账号注册/登录（用户名、邮箱、密码），会话放在
  HttpOnly cookie；未登录访客只读浏览，登录后可用写操作。
- 配额：每个账号/token 每天能建多少场、渲染多少次，存在 `quotas` 表里按 UTC 日期滚动。
"""

from __future__ import annotations

import hmac
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .db import connect

SCHEMA = """
CREATE TABLE IF NOT EXISTS quotas (
  token_name TEXT NOT NULL,
  day        TEXT NOT NULL,
  matches    INTEGER NOT NULL DEFAULT 0,
  renders    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (token_name, day)
);
"""


ROLES = ("admin", "director", "coach", "viewer", "user", "anonymous")
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {"*"},
    "director": {
        "read", "render", "director", "write_season", "write_lineup",
        "write_stage", "write_venue", "read_ops", "report", "write_eval",
    },
    "coach": {"read", "coach", "write_lineup", "write_eval"},
    "viewer": {"read"},
    # 注册用户：站内正常使用（开赛、赛季、导播、评测、剪辑等），不含 token 管理。
    "user": {
        "read", "write_match", "write_season", "render", "coach",
        "write_lineup", "write_stage", "write_venue", "director",
        "read_ops", "write_eval", "report",
    },
    # 未登录访客：只读浏览公开内容，任何写操作都要求登录。
    "anonymous": {"read"},
}
PROFILE_PERMISSION: dict[str, str] = {
    "read": "read",
    "write_match": "write_match",
    "write_season": "write_season",
    "render": "render",
    "coach": "coach",
    "write_lineup": "write_lineup",
    "write_stage": "write_stage",
    "write_venue": "write_venue",
    "director": "director",
    "read_ops": "read_ops",
    "write_eval": "write_eval",
}


def has_permission(role: str, profile: str) -> bool:
    permissions = ROLE_PERMISSIONS.get(role or "admin", set())
    if "*" in permissions:
        return True
    needed = PROFILE_PERMISSION.get(profile, profile)
    return needed in permissions


def role_from_name(name: str, configured: dict[str, str] | None = None) -> str:
    """Resolve a token's role: explicit map, `name@role`, `role` itself, else admin."""
    if configured and name in configured:
        role = str(configured[name]).strip().lower()
        return role if role in ROLES else "admin"
    if "@" in name:
        suffix = name.rsplit("@", 1)[1].strip().lower()
        if suffix in ROLES:
            return suffix
    lowered = name.strip().lower()
    if lowered in ROLES:
        return lowered
    return "admin"


@dataclass
class Principal:
    name: str
    authenticated: bool
    role: str = "admin"
    email: str = ""
    user_id: str = ""

    @property
    def is_anonymous(self) -> bool:
        return not self.authenticated


@dataclass
class QuotaConfig:
    mode: str = "off"
    tokens: dict[str, str] | None = None
    matches_per_day: int = 20
    renders_per_day: int = 10
    roles: dict[str, str] | None = None

    @classmethod
    def from_env(cls) -> "QuotaConfig":
        from .settings import settings

        cfg = settings()
        return cls(
            mode=cfg.auth,
            tokens=cfg.tokens,
            matches_per_day=cfg.quota_matches,
            renders_per_day=cfg.quota_renders,
            roles=cfg.token_roles,
        )


class AuthError(Exception):
    def __init__(self, message: str, status: int = 401) -> None:
        super().__init__(message)
        self.status = status


def authenticate(config: QuotaConfig, authorization: str | None) -> Principal:
    if config.mode == "off":
        return Principal(name="local", authenticated=True, role="admin")

    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError("缺少 Bearer token")

    token = authorization.split(" ", 1)[1].strip()
    for name, expected in (config.tokens or {}).items():
        # 定长比较，避免通过响应时间猜 token
        if _constant_time_equal(token, expected):
            return Principal(
                name=name,
                authenticated=True,
                role=role_from_name(name, config.roles),
            )
    raise AuthError("token 无效")


def _user_principal(user: dict[str, Any]) -> Principal:
    role = str(user.get("role") or "user")
    if role not in ROLES:
        role = "user"
    return Principal(
        name=str(user.get("username") or ""),
        authenticated=True,
        role=role,
        email=str(user.get("email") or ""),
        user_id=str(user.get("userId") or ""),
    )


def resolve_principal(request: Any, config: QuotaConfig) -> Principal:
    """从当前请求解析身份。

    - off：本地管理员，保持旧行为；
    - token：沿用 Bearer 静态 token（读接口无 token 也返回 401）；
    - account：Bearer 先匹配静态 token（运维/自动化），再试账号会话；
      cookie 里是会话 token；都没有则返回 anonymous 访客（只有 read 权限）。
    """
    if config.mode == "off":
        return Principal(name="local", authenticated=True, role="admin")
    if config.mode == "token":
        return authenticate(config, request.headers.get("authorization"))

    from . import accounts

    db_path = getattr(getattr(getattr(request, "app", None), "state", None), "db_path", None)
    authorization = request.headers.get("authorization") or ""
    token = ""
    if authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if token:
        for name, expected in (config.tokens or {}).items():
            if _constant_time_equal(token, expected):
                return Principal(
                    name=name,
                    authenticated=True,
                    role=role_from_name(name, config.roles),
                )
        if db_path is not None:
            user = accounts.get_session_user(db_path, token)
            if user is not None:
                return _user_principal(user)
        # 显式带了无效 Bearer 时不再回落到 cookie：避免坏 token 被另一个会话“救活”。
        return Principal(name="", authenticated=False, role="anonymous")
    cookie_token = ""
    cookies = getattr(request, "cookies", None)
    if cookies is not None:
        cookie_token = str(cookies.get(accounts.SESSION_COOKIE) or "")
    if cookie_token and db_path is not None:
        user = accounts.get_session_user(db_path, cookie_token)
        if user is not None:
            return _user_principal(user)
    return Principal(name="", authenticated=False, role="anonymous")


def _constant_time_equal(a: str, b: str) -> bool:
    """标准库的定长比较，不再手写 XOR 循环。"""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def check_and_consume(
    db_path: str | Path,
    principal: Principal,
    kind: str,
    config: QuotaConfig,
    *,
    amount: int = 1,
) -> None:
    """原子地"检查 + 记用量"。kind 是 matches / renders；amount 是本次要占几格。

    为什么不用"先 SELECT 再 UPDATE"：两个副本同时读到 used=limit-1 时会各放行一次，
    实际超发。这里改成单条 UPSERT + 条件 WHERE：数据库替我们做比较与自增，
    只有 rowcount=1 才算真正占到额度。
    """
    limit = config.matches_per_day if kind == "matches" else config.renders_per_day
    if limit <= 0:
        raise AuthError("该操作已被禁用", status=403)

    # 列名只可能来自这两个常量，不用 f-string 拼 SQL。
    amount = max(1, int(amount))
    if amount > limit:
        raise AuthError(f"本次需要 {amount} 格额度，但每日上限只有 {limit}", status=429)
    if kind == "matches":
        statement = (
            "INSERT INTO quotas (token_name, day, matches) VALUES (?,?,?) "
            "ON CONFLICT(token_name, day) DO UPDATE SET matches = matches + ? "
            "WHERE quotas.matches + ? <= ?"
        )
    else:
        statement = (
            "INSERT INTO quotas (token_name, day, renders) VALUES (?,?,?) "
            "ON CONFLICT(token_name, day) DO UPDATE SET renders = renders + ? "
            "WHERE quotas.renders + ? <= ?"
        )

    conn = connect(str(db_path), timeout=10)
    try:
        from .db import ensure_schema

        ensure_schema(conn, db_path, SCHEMA, "auth")
        cursor = conn.execute(statement, (principal.name, _today(), amount, amount, amount, limit))
        conn.commit()
        if cursor.rowcount == 0:
            used = _used(conn, principal, kind)
            raise AuthError(f"今日 {kind} 配额已用尽（{used}/{limit}）", status=429)
    finally:
        conn.close()


def refund(
    db_path: str | Path,
    principal: Principal,
    kind: str,
    amount: int = 1,
) -> None:
    """把预扣但没实际用掉的额度退回（只减不增，不会把已用量减成负数）。

    用于"先按计划场次整批扣、实际只跑了一部分"的场景（赛季推进里有
    未来场次的 fixture 提前收工、或抢锁失败 409）。预扣时已经校验过
    amount<=limit，退回没用的那一截不会让任何请求超发；没有当日记录时
    直接 no-op，不会凭空造行。
    """
    amount = int(amount)
    if amount <= 0:
        return
    if kind == "matches":
        statement = "UPDATE quotas SET matches = MAX(0, matches - ?) WHERE token_name = ? AND day = ?"
    else:
        statement = "UPDATE quotas SET renders = MAX(0, renders - ?) WHERE token_name = ? AND day = ?"

    conn = connect(str(db_path), timeout=10)
    try:
        from .db import ensure_schema

        ensure_schema(conn, db_path, SCHEMA, "auth")
        conn.execute(statement, (amount, principal.name, _today()))
        conn.commit()
    finally:
        conn.close()


def _used(conn: sqlite3.Connection, principal: Principal, kind: str) -> int:
    row = conn.execute(
        "SELECT matches, renders FROM quotas WHERE token_name = ? AND day = ?",
        (principal.name, _today()),
    ).fetchone()
    if row is None:
        return 0
    return int(row[0] if kind == "matches" else row[1])


# ---------- 票据（SSE / 媒体） ----------
# EventSource 与 <video> 都不能带自定义请求头；把长期 token 拼进 URL 会进访问日志。
# 用 itsdangerous 做**签名票据**，不再维护进程内字典：
# - 无状态：多副本部署时任何实例都能验签，不需要共享内存或 Redis；
# - 过期由签名本身携带，不依赖本机时钟之外的存储；
# - 篡改即失效，不泄漏 token 本身。
#
# 密钥优先级：MELEE_TICKET_SECRET → MELEE_SECRET_KEY → 进程随机（仅限单进程）。


def _ticket_serializer() -> URLSafeTimedSerializer:
    from .settings import settings

    cfg = settings()
    secret = cfg.ticket_secret.strip() or cfg.secret_key.strip()
    if not secret:
        # 没有配置时退化成进程内随机密钥：单进程可用，重启即失效。
        global _EPHEMERAL_SECRET
        if _EPHEMERAL_SECRET is None:
            _EPHEMERAL_SECRET = __import__("secrets").token_urlsafe(32)
        secret = _EPHEMERAL_SECRET
    return URLSafeTimedSerializer(secret, salt="melee-ticket")


_EPHEMERAL_SECRET: str | None = None


def _issue_ticket(principal: Principal, kind: str, ttl_s: float, **extra: Any) -> str:
    payload = {"n": principal.name, "k": kind, **extra, "exp": time.time() + ttl_s}
    # Keep admin tickets byte-compatible with older clients; non-admin roles ride along.
    if principal.role and principal.role != "admin":
        payload["r"] = principal.role
    return _ticket_serializer().dumps(payload)


def _redeem_ticket(
    ticket: str, kind: str, max_age: float, match_id: str | None = None
) -> Principal | None:
    try:
        data = _ticket_serializer().loads(ticket, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(data, dict) or data.get("k") != kind:
        return None
    # 媒体票据额外绑定一场；SSE 票据不绑。
    if kind == "media" and data.get("m") != match_id:
        return None
    # 到期时刻本身即视为过期（< 会让 exp==now 仍然有效）
    if float(data.get("exp", 0)) <= time.time():
        return None
    role = str(data.get("r") or "admin")
    if role not in ROLES:
        role = "admin"
    return Principal(
        name=str(data.get("n", "")),
        authenticated=(role != "anonymous"),
        role=role,
    )


def issue_ticket(principal: Principal, *, ttl_s: float = 600.0) -> str:
    return _issue_ticket(principal, "sse", ttl_s)


def redeem_ticket(ticket: str, *, max_age: float = 60.0) -> Principal | None:
    return _redeem_ticket(ticket, "sse", max_age)


def issue_media_ticket(principal: Principal, match_id: str, *, ttl_s: float = 600.0) -> str:
    """媒体票据：额外绑定 matchId，可重复使用（<video> 的 Range 请求会多次打同一 URL）。"""
    return _issue_ticket(principal, "media", ttl_s, m=match_id)


def redeem_media_ticket(ticket: str, match_id: str, *, max_age: float = 600.0) -> Principal | None:
    """媒体票据可重复使用，但只能读签发时绑定的那一场。"""
    return _redeem_ticket(ticket, "media", max_age, match_id)


def usage(db_path: str | Path, principal: Principal) -> dict[str, Any]:
    conn = connect(str(db_path))
    try:
        from .db import ensure_schema

        ensure_schema(conn, db_path, SCHEMA, "auth")
        row = conn.execute(
            "SELECT matches, renders FROM quotas WHERE token_name = ? AND day = ?",
            (principal.name, _today()),
        ).fetchone()
        return {
            "principal": principal.name,
            "day": _today(),
            "matches": 0 if row is None else row[0],
            "renders": 0 if row is None else row[1],
        }
    finally:
        conn.close()

"""本地账号：注册、登录与会话。

`MELEE_AUTH=account` 时启用。账号只保存用户名、邮箱、哈希后的密码和
随机会话票据的摘要；不发送验证码，不保存明文密码或明文会话 token。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .db import connect, ensure_schema

SESSION_COOKIE = "melee_session"
DEFAULT_ROLE = "user"

USERNAME_RE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{3,24}$")
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,24}$")

_HASHER = PasswordHasher()
# v2.5.0 的旧账号使用 scrypt 哈希；保留只读校验分支，登录成功后自动升级为 argon2id。
_LEGACY_SCRYPT_N = 2**14
_LEGACY_SCRYPT_R = 8
_LEGACY_SCRYPT_P = 1
_LEGACY_SCRYPT_DKLEN = 32

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  user_id       TEXT PRIMARY KEY,
  username      TEXT NOT NULL,
  username_norm TEXT NOT NULL UNIQUE,
  email         TEXT NOT NULL,
  email_norm    TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'user',
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  session_id   TEXT PRIMARY KEY,
  user_id      TEXT NOT NULL,
  token_hash   TEXT NOT NULL UNIQUE,
  created_at   INTEGER NOT NULL,
  expires_at   INTEGER NOT NULL,
  last_seen_at INTEGER NOT NULL,
  revoked_at   INTEGER
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
"""


class AccountError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


def _utcnow() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _verify_legacy_scrypt(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_text, digest_text = stored.split("$")
        if scheme != "scrypt":
            return False
        salt = _b64d(salt_text)
        expected = _b64d(digest_text)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n),
            r=int(r),
            p=int(p),
            maxmem=64 * 1024 * 1024,
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def hash_password(password: str) -> str:
    """Argon2id（argon2-cffi 默认参数：time=3, memory=64 MiB, parallelism=4）。"""
    return _HASHER.hash(password)


def _needs_rehash(stored: str) -> bool:
    if not stored.startswith("$argon2"):
        return True
    try:
        return _HASHER.check_needs_rehash(stored)
    except InvalidHashError:
        return True


def verify_password(password: str, stored: str) -> bool:
    if stored.startswith("$argon2"):
        try:
            return bool(_HASHER.verify(stored, password))
        except (VerificationError, InvalidHashError):
            return False
    if stored.startswith("scrypt$"):
        return _verify_legacy_scrypt(password, stored)
    return False


_DUMMY_HASH: str | None = None


def _verify_dummy(password: str) -> None:
    """未知账号也跑一次哈希，避免通过响应快慢枚举用户名。"""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password("not-a-real-password")
    verify_password(password, _DUMMY_HASH)


def validate_registration(username: str, email: str, password: str) -> tuple[str, str, str]:
    username = username.strip()
    email = email.strip()
    if not USERNAME_RE.fullmatch(username):
        raise AccountError("用户名需为 3–24 位字母、数字、下划线、连字符或中文", 400)
    if not EMAIL_RE.fullmatch(email):
        raise AccountError("邮箱格式不正确", 400)
    if len(password) < 6:
        raise AccountError("密码至少 6 位", 400)
    if len(password) > 128:
        raise AccountError("密码不能超过 128 位", 400)
    if not password.strip():
        raise AccountError("密码不能为空白", 400)
    return username, email, password


def _row_public(row: Any) -> dict[str, Any]:
    return {
        "userId": row["user_id"],
        "username": row["username"],
        "email": row["email"],
        "role": row["role"],
        "createdAt": row["created_at"],
    }


def register_account(
    db_path: str | Path, *, username: str, email: str, password: str, role: str = DEFAULT_ROLE
) -> dict[str, Any]:
    username, email, password = validate_registration(username, email, password)
    username_norm = username.casefold()
    email_norm = email.casefold()
    password_hash = hash_password(password)
    user_id = f"u_{secrets.token_hex(8)}"
    now = _utcnow()
    conn = connect(str(db_path), rows=True)
    try:
        ensure_schema(conn, db_path, SCHEMA, "accounts")
        if conn.execute("SELECT 1 FROM users WHERE username_norm = ?", (username_norm,)).fetchone():
            raise AccountError("用户名已被使用", 409)
        if conn.execute("SELECT 1 FROM users WHERE email_norm = ?", (email_norm,)).fetchone():
            raise AccountError("邮箱已被注册", 409)
        try:
            conn.execute(
                "INSERT INTO users (user_id, username, username_norm, email, email_norm, "
                "password_hash, role, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (user_id, username, username_norm, email, email_norm, password_hash, role, now, now),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            raise AccountError("用户名或邮箱已被注册", 409) from None
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        assert row is not None
        return _row_public(row)
    finally:
        conn.close()


def authenticate_account(db_path: str | Path, identifier: str, password: str) -> dict[str, Any] | None:
    ident = (identifier or "").strip().casefold()
    if not ident or not password:
        return None
    conn = connect(str(db_path), rows=True)
    try:
        ensure_schema(conn, db_path, SCHEMA, "accounts")
        row = conn.execute(
            "SELECT * FROM users WHERE username_norm = ? OR email_norm = ?", (ident, ident)
        ).fetchone()
        if row is None:
            _verify_dummy(password)
            return None
        if not verify_password(password, row["password_hash"]):
            return None
        # 旧 scrypt 或旧参数的 argon2 哈希在成功登录时顺手升级，不打断登录流程。
        if _needs_rehash(row["password_hash"]):
            try:
                conn.execute(
                    "UPDATE users SET password_hash = ?, updated_at = ? WHERE user_id = ?",
                    (hash_password(password), _utcnow(), row["user_id"]),
                )
                conn.commit()
            except sqlite3.Error:
                conn.rollback()
        return _row_public(row)
    finally:
        conn.close()


def create_session(db_path: str | Path, user_id: str, ttl_s: int) -> tuple[str, int]:
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = int(time.time())
    expires_at = now + max(60, int(ttl_s))
    conn = connect(str(db_path))
    try:
        ensure_schema(conn, db_path, SCHEMA, "accounts")
        conn.execute(
            "DELETE FROM sessions WHERE user_id = ? AND (expires_at <= ? OR revoked_at IS NOT NULL)",
            (user_id, now),
        )
        conn.execute(
            "INSERT INTO sessions (session_id, user_id, token_hash, created_at, expires_at, last_seen_at) "
            "VALUES (?,?,?,?,?,?)",
            (f"s_{secrets.token_hex(8)}", user_id, token_hash, now, expires_at, now),
        )
        conn.commit()
    finally:
        conn.close()
    return token, expires_at


def get_session_user(db_path: str | Path, token: str) -> dict[str, Any] | None:
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = int(time.time())
    conn = connect(str(db_path), rows=True)
    try:
        ensure_schema(conn, db_path, SCHEMA, "accounts")
        row = conn.execute(
            "SELECT u.*, s.session_id AS session_id, s.last_seen_at AS last_seen_at "
            "FROM sessions s JOIN users u ON u.user_id = s.user_id "
            "WHERE s.token_hash = ? AND s.revoked_at IS NULL AND s.expires_at > ?",
            (token_hash, now),
        ).fetchone()
        if row is None:
            return None
        if now - int(row["last_seen_at"] or 0) > 300:
            conn.execute("UPDATE sessions SET last_seen_at = ? WHERE session_id = ?", (now, row["session_id"]))
            conn.commit()
        return _row_public(row)
    finally:
        conn.close()


def revoke_session(db_path: str | Path, token: str) -> None:
    if not token:
        return
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    conn = connect(str(db_path))
    try:
        ensure_schema(conn, db_path, SCHEMA, "accounts")
        conn.execute("UPDATE sessions SET revoked_at = ? WHERE token_hash = ?", (int(time.time()), token_hash))
        conn.commit()
    finally:
        conn.close()

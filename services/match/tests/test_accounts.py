"""本地账号模式：注册/登录/会话、匿名只读与登录后可用。"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from services.match import accounts
from services.match.settings import reset_settings

ROOT = Path(__file__).resolve().parents[3]


def _client(tmp_path, monkeypatch, **env):
    from services.match import api as api_module

    monkeypatch.setattr(api_module, "DB_PATH", Path(tmp_path) / "m.db")
    monkeypatch.setenv("MELEE_AUTH", "account")
    monkeypatch.setenv("MELEE_COOKIE_SECURE", "off")
    monkeypatch.setenv("MELEE_QUOTA_MATCHES", "100")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    reset_settings()
    return TestClient(api_module.create_app())


def test_account_password_hash_and_session_lifecycle(tmp_path):
    db = tmp_path / "accounts.db"
    user = accounts.register_account(
        db, username="Alice_01", email="Alice@Example.com", password="secret123"
    )
    assert user["username"] == "Alice_01"
    assert user["email"] == "Alice@Example.com"
    assert user["role"] == "user"

    conn = sqlite3.connect(db)
    stored = conn.execute("SELECT password_hash FROM users WHERE user_id = ?", (user["userId"],)).fetchone()[0]
    conn.close()
    assert stored.startswith("$argon2id$")
    assert "secret123" not in stored
    assert accounts.verify_password("secret123", stored)
    assert not accounts.verify_password("wrong-pass", stored)

    assert accounts.authenticate_account(db, "alice_01", "secret123")["userId"] == user["userId"]
    assert accounts.authenticate_account(db, "ALICE@example.com".lower(), "secret123")["userId"] == user["userId"]
    assert accounts.authenticate_account(db, "Alice_01", "bad") is None
    assert accounts.authenticate_account(db, "nobody@example.com", "secret123") is None

    token, expires_at = accounts.create_session(db, user["userId"], 3600)
    assert expires_at > int(time.time())
    assert accounts.get_session_user(db, token)["username"] == "Alice_01"
    accounts.revoke_session(db, token)
    assert accounts.get_session_user(db, token) is None

    token2, _ = accounts.create_session(db, user["userId"], 3600)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE sessions SET expires_at = ? WHERE token_hash IS NOT NULL", (int(time.time()) - 1,))
    conn.commit()
    conn.close()
    assert accounts.get_session_user(db, token2) is None


def test_register_validation_and_duplicates(tmp_path):
    db = tmp_path / "accounts.db"
    user = accounts.register_account(db, username="Bob", email="bob@example.com", password="secret123")
    assert user["username"] == "Bob"
    with pytest.raises(accounts.AccountError) as duplicate_name:
        accounts.register_account(db, username="bob", email="other@example.com", password="secret123")
    assert duplicate_name.value.status == 409
    with pytest.raises(accounts.AccountError) as duplicate_email:
        accounts.register_account(db, username="bobby", email="BOB@EXAMPLE.COM", password="secret123")
    assert duplicate_email.value.status == 409
    for bad in (
        {"username": "a", "email": "x@example.com", "password": "secret123"},
        {"username": "a b", "email": "x@example.com", "password": "secret123"},
        {"username": "goodname", "email": "not-an-email", "password": "secret123"},
        {"username": "goodname", "email": "x@example.com", "password": "123"},
        {"username": "goodname", "email": "x@example.com", "password": "      "},
    ):
        with pytest.raises(accounts.AccountError):
            accounts.register_account(db, **bad)


def test_account_mode_anonymous_can_read_but_not_use(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    for path in ("/", "/games", "/matches", "/stats", "/archive", "/eval/leaderboard", "/seasons", "/eval/tasks"):
        assert client.get(path).status_code == 200, path
    me = client.get("/me").json()
    assert me["auth"] == "account"
    assert me["role"] == "anonymous"
    assert me["authenticated"] is False
    assert me["permissions"] == ["read"]
    assert me["email"] == ""

    match_body = {"game": "tic-tac-toe", "players": [{"id": "A"}, {"id": "B"}]}
    for method, path, body in (
        ("POST", "/matches", match_body),
        ("POST", "/seasons", {"seasonId": "s1", "name": "S", "game": "tic-tac-toe", "players": [{"id": "A"}, {"id": "B"}]}),
        ("POST", "/eval/models", {"name": "M", "baseUrl": "https://example.com/v1", "model": "m", "apiKey": "sk-x"}),
    ):
        response = getattr(client, method.lower())(path, json=body)
        assert response.status_code == 401, (path, response.text)
        assert "请先登录" in response.text
    for path in ("/jobs", "/scheduler", "/webhooks/deliveries", "/director/matches", "/ops/health", "/ops/metrics"):
        assert client.get(path).status_code == 401, path
    ticket = client.post("/auth/ticket")
    assert ticket.status_code == 200 and ticket.json()["ticket"]


def test_register_login_logout_and_cookie_session(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    reg = client.post(
        "/auth/register",
        json={"username": "Alice_01", "email": "Alice@Example.com", "password": "secret123"},
    )
    assert reg.status_code == 201, reg.text
    assert reg.json()["user"]["username"] == "Alice_01"
    assert "secret123" not in reg.text
    cookie = reg.headers.get("set-cookie", "")
    assert "melee_session=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie

    me = client.get("/me").json()
    assert me["name"] == "Alice_01"
    assert me["role"] == "user"
    assert me["auth"] == "account"
    assert me["authenticated"] is True
    assert me["email"] == "Alice@Example.com"
    for perm in ("read", "write_match", "write_eval", "write_season", "render", "coach", "director", "read_ops"):
        assert perm in me["permissions"]

    # 登录后即可使用：建场 / 任务列表 / 导播只读；写操作带同源 Origin 能通过 CSRF 检查。
    created = client.post("/matches", json={"game": "tic-tac-toe", "players": [{"id": "A"}, {"id": "B"}]})
    assert created.status_code == 201, created.text
    assert client.get("/jobs").status_code == 200
    assert client.get("/director/matches").status_code == 200
    assert client.get("/ops/health").status_code in (200, 503)

    # 重复注册：大小写不敏感。
    for body in (
        {"username": "alice_01", "email": "another@example.com", "password": "secret123"},
        {"username": "another", "email": "ALICE@example.com", "password": "secret123"},
    ):
        response = client.post("/auth/register", json=body)
        assert response.status_code == 409, response.text
    for body in (
        {"username": "ab", "email": "x@example.com", "password": "secret123"},
        {"username": "validname", "email": "bad", "password": "secret123"},
        {"username": "validname", "email": "x@example.com", "password": "123"},
    ):
        response = client.post("/auth/register", json=body)
        assert response.status_code in (400, 422), response.text

    # CSRF：跨站 Origin 的写请求被拒绝，同源 Origin 放行。
    cross = client.post(
        "/matches",
        json={"game": "tic-tac-toe", "players": [{"id": "C"}, {"id": "D"}]},
        headers={"Origin": "https://evil.example"},
    )
    assert cross.status_code == 403 and "跨站请求被拒绝" in cross.text
    same = client.post(
        "/matches",
        json={"game": "tic-tac-toe", "players": [{"id": "C"}, {"id": "D"}]},
        headers={"Origin": "http://testserver"},
    )
    assert same.status_code == 201, same.text

    # 保存旧 cookie，登出后重放应该失效。
    old_cookie = client.cookies.get(accounts.SESSION_COOKIE)
    out = client.post("/auth/logout")
    assert out.status_code == 200
    assert client.get("/me").json()["role"] == "anonymous"
    assert client.post("/matches", json={"game": "tic-tac-toe", "players": [{"id": "A"}, {"id": "B"}]}).status_code == 401
    replay = client.get("/me", headers={"Cookie": f"{accounts.SESSION_COOKIE}={old_cookie}"})
    assert replay.json()["role"] == "anonymous"

    # 登录：用户名或邮箱都可以，大小写不敏感；密码错误 401。
    assert client.post("/auth/login", json={"identifier": "Alice_01", "password": "bad"}).status_code == 401
    by_email = client.post("/auth/login", json={"identifier": "ALICE@example.com", "password": "secret123"})
    assert by_email.status_code == 200 and by_email.json()["user"]["username"] == "Alice_01"
    assert client.get("/me").json()["authenticated"] is True
    client.post("/auth/logout")
    by_username = client.post("/auth/login", json={"username": "alice_01", "password": "secret123"})
    assert by_username.status_code == 200
    assert client.post("/auth/login", json={"identifier": "", "password": ""}).status_code == 400


def test_account_session_token_and_static_token_compat(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch, MELEE_API_TOKENS="ops:static-token")
    reg = client.post(
        "/auth/register",
        json={"username": "Carol", "email": "carol@example.com", "password": "secret123"},
    )
    assert reg.status_code == 201
    session_cookie = client.cookies.get(accounts.SESSION_COOKIE)
    assert session_cookie
    # Bearer 会话 token 也可用于 API 客户端。
    as_bearer = client.get("/me", headers={"Authorization": f"Bearer {session_cookie}"})
    assert as_bearer.json()["name"] == "Carol"
    # 静态 API token 在 account 模式下仍可用于运维/自动化。
    ops = client.get("/jobs", headers={"Authorization": "Bearer static-token"})
    assert ops.status_code == 200
    assert client.get("/me", headers={"Authorization": "Bearer static-token"}).json()["role"] == "admin"
    # 错误/过期 Bearer 视作匿名访客：只读可看，写操作 401。
    assert client.get("/games", headers={"Authorization": "Bearer wrong"}).status_code == 200
    assert client.post(
        "/matches",
        json={"game": "tic-tac-toe", "players": [{"id": "A"}, {"id": "B"}]},
        headers={"Authorization": "Bearer wrong"},
    ).status_code == 401


def test_account_routes_disabled_outside_account_mode(tmp_path, monkeypatch):
    from services.match import api as api_module

    monkeypatch.setattr(api_module, "DB_PATH", Path(tmp_path) / "off.db")
    monkeypatch.setenv("MELEE_AUTH", "off")
    reset_settings()
    client = TestClient(api_module.create_app())
    response = client.post(
        "/auth/register",
        json={"username": "Alice", "email": "alice@example.com", "password": "secret123"},
    )
    assert response.status_code == 400
    assert "未启用账号" in response.text


def test_frontend_account_contract():
    login = (ROOT / "apps/web/login.html").read_text(encoding="utf-8")
    assert 'id="loginForm"' in login and 'id="registerForm"' in login
    for field in ("loginIdentifier", "loginPassword", "regUsername", "regEmail", "regPassword"):
        assert f'id="{field}"' in login
    js = (ROOT / "apps/web/src/login.js").read_text(encoding="utf-8")
    assert "/auth/register" in js and "/auth/login" in js
    role = (ROOT / "apps/web/src/role.js").read_text(encoding="utf-8")
    assert "mountAccountMenu" in role and "anonymous" in role
    api = (ROOT / "apps/web/src/api.js").read_text(encoding="utf-8")
    assert "credentials: 'same-origin'" in api
    watch = (ROOT / "apps/web/watch.html").read_text(encoding="utf-8")
    assert 'id="accountBox"' in watch
    web = (ROOT / "apps/web/webcoding.html").read_text(encoding="utf-8")
    assert 'id="accountBox"' in web
    index = (ROOT / "apps/web/index.html").read_text(encoding="utf-8")
    assert 'data-perm="write_match"' in index and 'id="btnQuick"' in index

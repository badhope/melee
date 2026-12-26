"""Webhook 分发：签名、重试、回环防护、终局载荷，用真实 HTTP 接收端验证。"""

from __future__ import annotations

import hashlib
import hmac
import http.server
import json
import threading
import time

import pytest

from services.match import webhooks
from services.match.settings import reset_settings, settings

from .support import create, wait_ended


@pytest.fixture(autouse=True)
def _deterministic_dns(monkeypatch):
    """把公网域名的解析钉成确定地址，本机回环地址照常解析。

    本机网络可能把 api.openai.com 解析进 fake-IP（198.18.0.0/15）
    或 Teredo（2001::/32）等 ipaddress 视为非公网的网段，SSRF 校验
    随之拒绝合法 baseUrl，这些不测 DNS 的用例就会随机红。
    SSRF 语义本身由 test_outbound 与 test_resilience 专项覆盖。
    """
    import socket as _socket

    from services.match import outbound as _outbound

    _real = _socket.getaddrinfo

    def _public(host, *args, **kwargs):
        text = str(host)
        if text in {"127.0.0.1", "::1", "localhost"} or text.startswith("127."):
            return _real(host, *args, **kwargs)
        return _real("93.184.216.34", *args, **kwargs)

    monkeypatch.setattr(_outbound.socket, "getaddrinfo", _public)


class _Receiver(http.server.BaseHTTPRequestHandler):
    received: list = []
    fail_first = 0

    def do_POST(self):
        length = int(self.headers.get("content-length", 0))
        raw = self.rfile.read(length)
        _Receiver.received.append(
            {
                "raw": raw,
                "signature": self.headers.get("X-Melee-Signature"),
                "timestamp": self.headers.get("X-Melee-Timestamp"),
                "event": self.headers.get("X-Melee-Event"),
                "ua": self.headers.get("User-Agent"),
            }
        )
        if _Receiver.fail_first > 0:
            _Receiver.fail_first -= 1
            self.send_response(500)
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture()
def hook_url(monkeypatch):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Receiver)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = "http://127.0.0.1:%d/hook" % server.server_address[1]
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    monkeypatch.setenv("MELEE_WEBHOOK_URLS", url)
    monkeypatch.setenv("MELEE_WEBHOOK_SECRET", "hook-secret")
    monkeypatch.setenv("MELEE_WEBHOOK_TIMEOUT", "2")
    reset_settings()
    _Receiver.received.clear()
    _Receiver.fail_first = 0
    yield url
    server.shutdown()
    # 等线程真正退出再返回：shutdown() 只是让 serve_forever 停止接受新请求，
    # 已在处理的请求（含异步投递的迟到请求）还会往类属性里写一条。
    # 不清掉的话下个测试会读到上一条，表现为随机失败（实测出现一次）。
    thread.join(timeout=5)
    _Receiver.received.clear()


def test_webhook_delivers_signed_match_ended(hook_url, client):
    match_id = create(client, game="tic-tac-toe", seed=3)["matchId"]
    wait_ended(client, match_id)
    results = webhooks.dispatch(client.app.state.db_path, match_id, async_mode=False)
    assert results and results[0]["delivered"] is True
    assert _Receiver.received, "receiver must be called"

    record = _Receiver.received[-1]
    payload = json.loads(record["raw"])
    assert payload["event"] == "match.ended"
    assert payload["matchId"] == match_id
    assert record["event"] == "match.ended"
    expected = hmac.new(
        b"hook-secret",
        record["timestamp"].encode() + b"." + record["raw"],
        hashlib.sha256,
    ).hexdigest()
    assert record["signature"] == "sha256=" + expected
    from services.match.version import APP_VERSION

    assert record["ua"] == f"melee-webhook/{APP_VERSION}", "User-Agent 必须跟着统一版本源走"


def test_webhook_retries_on_500(hook_url, client):
    _Receiver.fail_first = 1
    match_id = create(client, game="tic-tac-toe", seed=3)["matchId"]
    wait_ended(client, match_id)
    results = webhooks.dispatch(client.app.state.db_path, match_id, async_mode=False)
    assert results[0]["delivered"] is True
    assert len(_Receiver.received) >= 2, "must retry after a 500"


def test_webhook_skips_loopback_without_allowlist(hook_url, client, monkeypatch):
    """回环防护：默认拒绝 loopback 目标，显式放行才发送。"""
    monkeypatch.delenv("MELEE_ALLOW_PRIVATE_ENDPOINTS")
    reset_settings()
    assert webhooks._targets() == []
    match_id = create(client, game="tic-tac-toe", seed=3)["matchId"]
    wait_ended(client, match_id)
    results = webhooks.dispatch(client.app.state.db_path, match_id, async_mode=False)
    assert results == []
    assert _Receiver.received == []


def test_webhook_silent_without_targets(client, monkeypatch):
    monkeypatch.delenv("MELEE_WEBHOOK_URLS", raising=False)
    reset_settings()
    match_id = create(client, game="tic-tac-toe", seed=3)["matchId"]
    results = webhooks.dispatch(client.app.state.db_path, match_id, async_mode=False)
    assert results == []


def test_webhook_targets_reject_metadata_and_bad_urls(monkeypatch):
    """webhook 目标走共享 SSRF 校验：元数据地址与坏 URL 被拒收。"""
    from services.match.settings import reset_settings

    monkeypatch.setenv("MELEE_WEBHOOK_URLS",
                       "http://metadata.google.internal/hook, not-a-url")
    reset_settings()
    assert webhooks._targets() == []


def test_webhook_async_dispatch_offloads_thread(hook_url, client):
    """async_mode=True（默认）必须立刻返回且真实送达（等接收端收到）。"""
    match_id = create(client, game="tic-tac-toe", seed=3)["matchId"]
    wait_ended(client, match_id)
    results = webhooks.dispatch(client.app.state.db_path, match_id, async_mode=True)
    assert results[0]["dispatched"] is True
    import time as _t
    deadline = _t.time() + 10
    while _t.time() < deadline and not _Receiver.received:
        _t.sleep(0.2)
    assert _Receiver.received

# ---- 投递日志（1.9.2）----

def test_delivery_record_persists_and_is_queryable(hook_url, client):
    """一次成功投递要落库，并能从 API 读回来。

    旧实现只写服务器日志：进程重启就没了，后台与 CLI 都看不到，
    "昨天那个 webhook 为什么失败"只能靠翻日志文件。
    """
    match_id = create(client, game="tic-tac-toe", seed=3)["matchId"]
    wait_ended(client, match_id)
    webhooks.dispatch(client.app.state.db_path, match_id, async_mode=False)

    response = client.get(f"/webhooks/deliveries?match_id={match_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["summary"]["total"] >= 1
    assert data["items"], "投递记录为空"
    item = data["items"][0]
    assert item["matchId"] == match_id
    assert item["status"] == "ok"
    assert item["httpCode"] == 200
    # 不存请求体全文：只存摘要，避免把比赛数据复制到第二个地方
    assert len(item["payloadSha"]) == 16


def test_failed_delivery_records_the_reason(hook_url, client, monkeypatch):
    """失败要记录可诊断的原因，而不是只有一个 False。"""
    _Receiver.fail_first = 99  # 一直返回 500
    match_id = create(client, game="tic-tac-toe", seed=3)["matchId"]
    wait_ended(client, match_id)
    results = webhooks.dispatch(client.app.state.db_path, match_id, async_mode=False)
    assert results[0]["delivered"] is False

    data = client.get(f"/webhooks/deliveries?match_id={match_id}").json()
    item = data["items"][0]
    assert item["status"] == "http_error"
    assert item["httpCode"] == 500
    assert "http 500" in item["error"]
    assert item["attempts"] == 3, "应记录真实尝试次数（1 次 + 2 次重试）"
    assert data["summary"]["failed"] >= 1
    assert data["summary"]["lastFailureAt"]
    _Receiver.fail_first = 0


def test_redispatch_resends_and_records(hook_url, client):
    """手动重发：接收方修好后能补投，且同样留下记录。"""
    match_id = create(client, game="tic-tac-toe", seed=3)["matchId"]
    wait_ended(client, match_id)
    # worker 在后台线程里自动投递终局 webhook；先等首条投递落账，否则手动重发
    # 可能赶在后台线程写库前完成，summary.total 暂时只有 1 条而随机失败。
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        first = client.get(f"/webhooks/deliveries?match_id={match_id}").json()
        if first["summary"]["total"] >= 1:
            break
        time.sleep(0.05)
    before = len(_Receiver.received)

    response = client.post("/webhooks/redispatch", json={"matchId": match_id})
    assert response.status_code == 200
    body = response.json()
    assert body["results"][0]["delivered"] is True
    assert len(_Receiver.received) > before, "重发没有真的调用接收方"

    data = client.get(f"/webhooks/deliveries?match_id={match_id}").json()
    assert data["summary"]["total"] >= 2, "重发也要留下记录"


def test_redispatch_without_targets_explains_why(client, monkeypatch):
    """没有配置目标时要明确告知，而不是返回空结果让人猜。"""
    monkeypatch.delenv("MELEE_WEBHOOK_URLS", raising=False)
    reset_settings()
    match_id = create(client, game="tic-tac-toe", seed=3)["matchId"]
    wait_ended(client, match_id)
    response = client.post("/webhooks/redispatch", json={"matchId": match_id})
    assert response.status_code == 409
    assert "MELEE_WEBHOOK_URLS" in response.json()["detail"]


def test_redispatch_requires_a_match_id(client):
    response = client.post("/webhooks/redispatch", json={})
    assert response.status_code == 422
    assert "matchId" in response.json()["detail"]


def test_delivery_log_is_bounded(tmp_path):
    """投递记录必须有上限：长期运行不能无限增长。"""
    import sqlite3

    from services.match import webhook_log

    db = tmp_path / "log.db"
    body = b'{"x":1}'
    for index in range(webhook_log.MAX_ROWS + 40):
        webhook_log.record(db, f"m_{index}", body, [
            webhook_log.Delivery(url="https://example.test/hook", status="ok", http_code=200)
        ])

    conn = sqlite3.connect(db)
    try:
        count = conn.execute("SELECT COUNT(*) FROM webhook_deliveries").fetchone()[0]
    finally:
        conn.close()
    assert count == webhook_log.MAX_ROWS, count
    # 保留的是最近的：最后一条必须在
    rows = webhook_log.recent(db, limit=1)
    assert rows[0]["matchId"] == f"m_{webhook_log.MAX_ROWS + 39}"


def test_missing_env_key_still_records_season_and_dispatches(tmp_path, monkeypatch):
    """{env:VAR} 缺失导致的弃权也是一场写完 match.ended 的比赛。

    旧实现在 run_match_job 里 judge_missing_key 之后直接 return：赛季不记分
    （榜上永远少这一场），终局 webhook 也不发。两条收尾现在共用 _after_match。
    """
    import sqlite3

    from services.match import webhooks, worker
    from services.match.season import Season, load, persist

    db = tmp_path / "m.db"
    conn = sqlite3.connect(db)
    season = Season("s-miss", "缺凭据赛季", game="tic-tac-toe")
    for pid in ("A", "B"):
        season.add_player(pid, pid)
    season.build_round_robin()
    persist(conn, season)
    conn.close()

    monkeypatch.delenv("MELEE_TEST_MISSING_KEY", raising=False)
    dispatched: list[str] = []
    monkeypatch.setattr(webhooks, "dispatch", lambda path, match_id: dispatched.append(match_id))

    payload = {
        "matchId": "s-miss_r1_A_B",
        "game": "tic-tac-toe",
        "seed": 1,
        "players": ["A", "B"],
        "seasonId": "s-miss",
        "specs": [
            {
                "id": "A",
                "model": {
                    "baseUrl": "https://api.openai.com/v1",
                    "model": "m",
                    "apiKey": "{env:MELEE_TEST_MISSING_KEY}",
                },
            },
            {"id": "B"},
        ],
    }
    worker.run_match_job(db, payload)

    conn = sqlite3.connect(db)
    try:
        loaded = load(conn, "s-miss")
    finally:
        conn.close()
    assert [row["matchId"] for row in loaded.results] == ["s-miss_r1_A_B"], "缺凭据弃权必须记进赛季"
    assert loaded.results[0]["winner"] == "B"
    assert dispatched == ["s-miss_r1_A_B"], "终局 webhook 也要发"


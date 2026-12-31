"""v2.22.0 全仓 bug 扫描回归：本文件只放本轮已确认并修复的缺陷用例。"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[3]

LIVE_FRAME = {
    "format": "episode",
    "episode": {
        "format": "melee.episode/1",
        "source": "audit",
        "episodeId": "audit-live-1",
        "game": "tic-tac-toe",
        "players": ["A", "B"],
        "winner": "A",
        "steps": [{"player": "A", "action": "0,0"}],
    },
    "finished": False,
}


def _make_episode(episode_id: str = "audit-episode-1") -> dict:
    board = [["·"] * 3 for _ in range(3)]
    board[1][1] = "O"
    return {
        "format": "melee.episode/1",
        "source": "audit",
        "episodeId": episode_id,
        "game": "tic-tac-toe",
        "players": ["A", "B"],
        "seed": 11,
        "winner": "A",
        "reason": "audit",
        "steps": [{"player": "A", "action": "[4]", "board": board}],
    }


def _quota_matches(client) -> int:
    return int(client.get("/quota").json()["matches"])


# ---------- 请求体上限：episode 单列上限 + 流式/无 Content-Length ----------


def test_body_limit_uses_episode_limit_for_episode_paths(monkeypatch):
    from services.match.api import _body_limit_for_path
    from services.match.episode import EPISODE_BODY_OVERHEAD, MAX_EPISODE_BYTES
    from services.match.settings import settings

    assert _body_limit_for_path("/matches/import-episode") == max(
        settings().max_body_bytes, MAX_EPISODE_BYTES + EPISODE_BODY_OVERHEAD
    )
    assert _body_limit_for_path("/matches/import-episode/live") >= MAX_EPISODE_BYTES
    assert _body_limit_for_path("/matches") == settings().max_body_bytes


def test_chunked_body_limit_middleware_rejects_and_drains_without_length():
    from services.match.api import _body_limit_for_path, _BodySizeLimitMiddleware

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/matches",
        "headers": [],
        "query_string": b"",
        "http_version": "1.1",
        "scheme": "http",
        "client": ("127.0.0.1", 1234),
        "server": ("testserver", 80),
        "root_path": "",
    }
    limit = _body_limit_for_path("/matches")
    # 第一个块就超过上限、后面还有更多块：中间件必须拦截并丢弃余下 body。
    chunks = [
        {"type": "http.request", "body": b"x" * (limit + 1), "more_body": True},
        {"type": "http.request", "body": b"y" * 10, "more_body": False},
    ]
    received = []

    async def downstream(_scope, receive, send):
        body = []
        while True:
            message = await receive()
            body.append(message.get("body", b""))
            if not message.get("more_body", False):
                break
        received.append(b"".join(body))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    sent = []
    inbox = list(chunks)

    async def receive():
        return inbox.pop(0)

    async def send(message):
        sent.append(message)

    asyncio.run(_BodySizeLimitMiddleware(downstream)(scope, receive, send))
    assert received == [], "超限请求不应把完整 body 交给下游路由"
    assert sent[0]["type"] == "http.response.start" and sent[0]["status"] == 413
    assert inbox == [], "返回 413 前应把剩余 body 在时间预算内丢弃干净"
    body = b"".join(message.get("body", b"") for message in sent if message["type"] == "http.response.body")
    assert "请求体超过" in body.decode("utf-8")


def test_episode_import_accepts_body_larger_than_global_limit(client):
    """3 MiB 的请求体对普通接口超限，但对 episode 导入必须能进到 JSON 解析。"""
    payload = b"x" * (3 * 1024 * 1024)
    normal = client.post("/matches", content=payload, headers={"Content-Type": "application/json"})
    assert normal.status_code == 413
    episode = client.post(
        "/matches/import-episode", content=payload, headers={"Content-Type": "application/json"}
    )
    assert episode.status_code == 400, episode.text[:200]
    assert "合法 JSON" in episode.text


def test_malformed_json_import_routes_return_400(client):
    for path in ("/matches/import", "/matches/import-episode", "/matches/import-episode/live"):
        response = client.post(path, content=b"{not-json", headers={"Content-Type": "application/json"})
        assert response.status_code == 400, (path, response.text)
        assert "合法 JSON" in response.text


# ---------- 导入失败退回配额 ----------


def test_import_match_invalid_export_refunds_quota(client):
    assert _quota_matches(client) == 0
    response = client.post(
        "/matches/import",
        json={"format": "melee.export/1", "matchId": "x", "events": []},
    )
    assert response.status_code == 422, response.text
    assert _quota_matches(client) == 0, "校验失败的导入不能扣掉每日配额"


def test_external_episode_refunds_quota_when_ingest_fails(client, monkeypatch):
    def boom(*_args, **_kwargs):
        raise ValueError("simulated ingest failure")

    monkeypatch.setattr("services.match.episode.import_episode", boom)
    response = client.post("/matches/import-episode", json=_make_episode())
    assert response.status_code == 422
    assert _quota_matches(client) == 0


def test_live_episode_refunds_quota_when_ingest_rejects(client, monkeypatch):
    from services.match.live_episode import LiveEpisodeError

    def boom(*_args, **_kwargs):
        raise LiveEpisodeError("simulated live failure")

    monkeypatch.setattr("services.match.live_episode.ingest_live_episode", boom)
    response = client.post("/matches/import-episode/live", json=LIVE_FRAME)
    assert response.status_code == 409
    assert _quota_matches(client) == 0


# ---------- 请求参数校验 ----------


def test_director_cue_rejects_non_integer_duration_and_bad_json(client):
    for payload in (
        {"shot": "wide", "durationMs": None},
        {"shot": "wide", "durationMs": [1200]},
        {"shot": "wide", "durationMs": "abc"},
    ):
        response = client.post("/director/m_none/cue", json=payload)
        assert response.status_code == 400, (payload, response.text)
    for raw in (b'{"shot":', b'{"shot":"wide","durationMs":Infinity}'):
        response = client.post(
            "/director/m_none/cue", content=raw, headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 400, response.text


def test_webhook_redispatch_rejects_non_object_and_bad_json(client):
    for payload in ([], "x", 3, None):
        response = client.post("/webhooks/redispatch", json=payload)
        assert response.status_code == 400, (payload, response.text)
    malformed = client.post(
        "/webhooks/redispatch", content=b"{bad", headers={"Content-Type": "application/json"}
    )
    assert malformed.status_code == 400
    missing = client.post("/webhooks/redispatch", json={"matchId": 123})
    assert missing.status_code == 422


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), "nan", "Infinity", "1e309"])
def test_parse_start_at_rejects_non_finite(value):
    from services.match.routes.common import parse_start_at

    with pytest.raises(HTTPException) as info:
        parse_start_at(value)
    assert info.value.status_code == 400


def test_parse_start_at_accepts_finite_values():
    from services.match.routes.common import parse_start_at

    assert parse_start_at("1.5") == 1.5
    assert parse_start_at(2) == 2.0
    assert parse_start_at("2026-12-31T00:00:00Z") > 0
    assert parse_start_at(None) is None
    assert parse_start_at("  ") is None


# ---------- 赛季双循环：有序对 ----------


def test_double_round_robin_remaining_fixtures_counts_both_legs():
    from services.match.routes.common import remaining_fixtures
    from services.match.season import Season

    season = Season("dbl", "D")
    season.add_player("A", "A")
    season.add_player("B", "B")
    season.build_round_robin(double=True)
    assert len(season.fixtures) == 2
    _round, a, b, _at = season.fixtures[0]
    season.record("m1", a, b, a, "test")
    assert remaining_fixtures(season) == 1, "第二回合不能因为首回合打过就被算成已打"


def test_get_season_marks_each_double_round_robin_leg_separately(client):
    from services.match.db import open_db
    from services.match.season import Season, persist

    season = Season("dbl-api", "D")
    season.add_player("A", "A")
    season.add_player("B", "B")
    season.build_round_robin(double=True)
    _round, a, b, _at = season.fixtures[0]
    season.record("m1", a, b, a, "test")
    with open_db(client.app.state.db_path) as conn:
        persist(conn, season, replace=True)
    response = client.get("/seasons/dbl-api")
    assert response.status_code == 200, response.text
    flags = {(item["a"], item["b"]): item["played"] for item in response.json()["fixtures"]}
    assert flags[(a, b)] is True and flags[(b, a)] is False


# ---------- 限流与票据 ----------


def test_limiter_reset_in_is_relative_seconds_not_epoch():
    from services.match.ratelimit import Limiter

    decision = Limiter().hit("unit:relative", "read")
    assert decision.allowed is True
    assert 0 < decision.reset_in <= 60, decision.reset_in


def test_rate_limit_header_t_is_actual_remaining_window(client):
    response = client.get("/quota")
    assert response.status_code == 200
    limit = response.headers["ratelimit"]
    t_value = int(limit.split("t=")[1].split(";")[0])
    assert 1 <= t_value <= 60


def test_auth_ticket_payload_exp_matches_advertised_60_seconds(client):
    from services.match.auth import _ticket_serializer

    response = client.post("/auth/ticket")
    assert response.status_code == 200
    data = response.json()
    assert data["ttlSec"] == 60
    payload = _ticket_serializer().loads(data["ticket"])
    remaining = float(payload["exp"]) - time.time()
    assert 0 < remaining <= 61, "票据 payload 的 exp 必须与 ttlSec=60 一致，不能偷偷发 600 秒"


# ---------- 资源清理 ----------


def test_render_clip_failure_stops_child_process_and_cleans_temp(tmp_path, monkeypatch):
    from services.match import render as render_module
    from services.match.clips import Clip

    fake = tmp_path / "fake-ffmpeg.sh"
    fake.write_text("#!/bin/sh\ncat >/dev/null\nexit 0\n", encoding="utf-8")
    fake.chmod(0o755)
    captured = []
    real_popen = render_module.subprocess.Popen

    def spy(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        captured.append(process)
        return process

    def boom(stdin, clip, context, repeat):
        raise RuntimeError("draw failed")

    monkeypatch.setattr(render_module.subprocess, "Popen", spy)
    monkeypatch.setattr(render_module, "_feed_frames", boom)
    event = {"seq": 0, "type": "match.created", "at": "2026-01-01T00:00:00Z", "payload": {"game": "tic-tac-toe"}}
    clip = Clip(kind="highlight", title="x", detail="", startSeq=0, endSeq=0, events=[event])
    out = tmp_path / "clip.mp4"
    with pytest.raises(RuntimeError, match="draw failed"):
        render_module.render_clip(clip, out, ffmpeg=str(fake), per_event_ms=200, all_events=[event])
    assert captured, "应实际启动 ffmpeg 子进程"
    assert captured[0].poll() is not None, "异常路径必须回收子进程，不能留孤儿/僵尸 ffmpeg"
    assert not out.exists()
    assert not list(tmp_path.glob(".*tmp*"))


def test_agents_close_owned_clients_and_skip_injected_and_scripted():
    from services.match.agents.base import close_agents
    from services.match.agents.http_agent import HTTPAgent, HTTPAgentConfig
    from services.match.agents.llm import LLMAgent, LLMConfig

    config = LLMConfig(base_url="http://127.0.0.1:9", api_key="x", model="m")
    owned = LLMAgent("A", config)
    owned_client = owned._client
    injected_client = httpx.Client()
    injected = LLMAgent("A", config, client=injected_client)
    http_agent = HTTPAgent("A", HTTPAgentConfig(endpoint="http://127.0.0.1:9/act"))
    http_client = http_agent._client
    calls = []

    class Broken:
        def close(self):
            calls.append("broken")
            raise OSError("already closed")

    close_agents({
        "a": owned,
        "b": owned,
        "c": injected,
        "d": http_agent,
        "e": object(),
        "f": Broken(),
    })
    assert owned_client.is_closed
    assert http_client.is_closed
    assert injected_client.is_closed is False, "注入的 client 由调用方管理，不能被选手擅自关闭"
    assert calls == ["broken"], "重复对象只关闭一次，单个 close 抛错不能中断其余清理"
    injected_client.close()


# ---------- 文件名 / 预览注入 / 邮箱 ----------


def test_clip_filename_validation_blocks_exotic_names():
    from services.match.routes.media import _safe_clip_filename

    assert _safe_clip_filename("01-highlight.mp4") == "01-highlight.mp4"
    assert _safe_clip_filename("storyboard.json") == "storyboard.json"
    for bad in ("", ".", "..", ".hidden", "bad\x00.mp4", "a/b.mp4", "a\\b.mp4", "x" * 129):
        with pytest.raises(HTTPException) as info:
            _safe_clip_filename(bad)
        assert info.value.status_code == 400, bad


def test_preview_recorder_escapes_script_breakout_in_player_name():
    from services.match.routes.platform import _recorder_script

    script = _recorder_script("m1", "A</script><script>alert(1)</script>")
    assert "\\u003c/script\\u003e" in script
    assert "A</script>" not in script


def test_email_validator_accepts_real_addresses_and_rejects_malformed():
    from services.match.accounts import AccountError, validate_registration

    _username, email, _password = validate_registration("alice", " Alice@Example.com ", "secret123")
    assert email == "Alice@Example.com", "展示邮箱保留原始大小写，只做校验"
    for bad in ("a..b@example.com", "user@localhost", "a@-bad.com", "no-at.example.com"):
        with pytest.raises(AccountError) as info:
            validate_registration("alice", bad, "secret123")
        assert info.value.status == 400


# ---------- 前端源码契约（静态守卫） ----------


def test_overlay_and_webcoding_regressions_source_contracts():
    overlay = (ROOT / "apps/web/src/overlay.js").read_text(encoding="utf-8")
    assert "Array.isArray(view.narration)" in overlay
    assert "const cells = Array.isArray(row) ? row : []" in overlay
    webcoding = (ROOT / "apps/web/src/webcoding.js").read_text(encoding="utf-8")
    assert "insertAdjacentHTML('beforeend', winner" not in webcoding
    assert "ribbon.textContent = t('wc.winnerShort')" in webcoding

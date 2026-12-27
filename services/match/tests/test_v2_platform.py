"""Roadmap 1.20–2.0 verification: release trust, distribution, insights,
tournaments, reliability, roles/stages/reports and platform adapters."""
from __future__ import annotations

import importlib.util
import json
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from services.match import reports as reports_module
from services.match.diagnostics import build_diagnostic, diagnostic_zip, redact_secrets
from services.match.doctor import run_doctor
from services.match.insights import build_insights
from services.match.lineups import get_lineup, list_lineups, save_lineup
from services.match.routes.common import guard, visible
from services.match.season import Season, load, persist
from services.match.settings import reset_settings
from services.match.stages import StageValidationError, get_stage, save_stage, validate_stage_pack
from services.match.storage import LocalStorage, gc_media, media_root
from services.match.tests.support import make_client, wait_finished
from services.match.worker import stop_inline_worker

ROOT = Path(__file__).resolve().parents[3]


def _script(name: str):
    path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(f"script_{name.replace('.', '_')}", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


# ---------- 1.20 release trust ----------


def test_windows_release_workflow_and_checksum_tool(tmp_path):
    workflow = (ROOT / ".github/workflows/windows-release.yml").read_text(encoding="utf-8")
    for marker in (
        "windows-latest", "tags:", "build_exe.py", "build_installer.py",
        "/health", "/games", "release_checksums.py", "SHA256SUMS.txt", "upload-artifact", "gh release upload",
    ):
        assert marker in workflow, marker
    docs = (ROOT / "docs/RELEASE.md").read_text(encoding="utf-8")
    zh = (ROOT / "docs/zh-CN/RELEASE.md").read_text(encoding="utf-8")
    for marker in ("SHA256SUMS", "signtool", "rollback", "回滚"):
        assert marker in docs or marker in zh
    release = _script("release_checksums.py")
    (tmp_path / "melee-portable-win64.zip").write_bytes(b"portable")
    (tmp_path / "melee-setup.exe").write_bytes(b"installer")
    manifest = release.write_sums(tmp_path)
    text = manifest.read_text(encoding="utf-8")
    assert "melee-portable-win64.zip" in text and "melee-setup.exe" in text
    assert release.verify_sums(tmp_path) == []
    (tmp_path / "melee-setup.exe").write_bytes(b"tampered")
    problems = release.verify_sums(tmp_path)
    assert any("checksum mismatch" in item for item in problems)


# ---------- 1.21 arena mobile/perf wiring ----------


def test_arena_mobile_touch_lifecycle_and_stage_wiring():
    js = (ROOT / "apps/web/src/arena3d.js").read_text(encoding="utf-8")
    css = (ROOT / "apps/web/src/arena3d.css").read_text(encoding="utf-8")
    assert "THREE.TOUCH.DOLLY_PAN" in js
    assert "touchAction = 'none'" in js
    assert "disposeArena" in js and "pagehide" in js and "clearSpriteCache" in js
    assert "fetchStagePack" in js and "applyStagePack" in js
    assert "touch-action: none" in css and "min-height: 44px" in css
    models = (ROOT / "apps/web/src/arena3d-models.js").read_text(encoding="utf-8")
    assert "clearSpriteCache" in models


# ---------- 1.22 distribution ----------


def test_watch_deep_link_embed_sdk_and_vertical_template():
    main = (ROOT / "apps/web/src/main.js").read_text(encoding="utf-8")
    assert "pendingEventSeq" in main and "seekToEventSeq" in main
    assert "params.get('event')" in main and "btnCopyEvent" in main
    bridge = (ROOT / "apps/web/src/embed-bridge.js").read_text(encoding="utf-8")
    sdk = (ROOT / "apps/web/embed-sdk.js").read_text(encoding="utf-8")
    for marker in ("melee-embed", "melee-parent", "ready", "play", "pause", "seek", "setLang", "onRejected"):
        assert marker in bridge or marker in sdk
    assert "allowedOrigins" in sdk and "event.origin" in sdk
    demo = (ROOT / "apps/web/embed-demo.html").read_text(encoding="utf-8")
    assert "embed-sdk.js" in demo
    from services.match.clips import Clip
    from services.match.render import VERTICAL_HEIGHT, VERTICAL_WIDTH, draw_frame, normalize_template

    assert normalize_template("vertical") == "vertical"
    clip = Clip(kind="end", title="终局", detail="胜负已分", startSeq=1, endSeq=1, events=[])
    frame = draw_frame(
        {"seq": 1, "type": "match.ended", "player": None, "payload": {"winner": "A", "reason": "win"}},
        clip=clip, context={"template": "vertical", "total": 1, "index": 0},
    )
    assert frame.size == (VERTICAL_WIDTH, VERTICAL_HEIGHT) == (1080, 1920)


# ---------- 1.23 insights / doctor / diagnostics ----------


def _sample_events():
    return [
        {"type": "match.created", "payload": {"game": "twenty-questions", "players": ["A", "B"]}},
        {"type": "action.applied", "player": "A", "payload": {"action": {"kind": "ask", "value": "q"}, "elapsedMs": 100, "usage": {"prompt_tokens": 1000, "completion_tokens": 500}}},
        {"type": "action.applied", "player": "A", "payload": {"action": {"kind": "ask", "value": "q"}, "elapsedMs": 300, "usage": {"prompt_tokens": 1000, "completion_tokens": 500}}},
        {"type": "action.applied", "player": "A", "payload": {"action": {"kind": "ask", "value": "q"}, "elapsedMs": 900}},
        {"type": "action.applied", "player": "B", "payload": {"action": {"kind": "forfeit", "value": ""}, "elapsedMs": 50}},
        {"type": "action.rejected", "player": "B", "payload": {"reason": "bad"}},
    ]


def test_insights_percentiles_tokens_forfeits_and_cost():
    events = _sample_events()
    plain = build_insights(events)
    a = next(row for row in plain["players"] if row["player"] == "A")
    b = next(row for row in plain["players"] if row["player"] == "B")
    assert a["turns"] == 3
    assert a["latencyMs"]["p50"] == 300.0 and a["latencyMs"]["p95"] == 900.0
    assert a["tokens"] == {"input": 2000, "output": 1000, "total": 3000}
    assert a["costLabel"] == "n/a" and a["costUsd"] is None
    assert b["forfeits"] == 1 and b["rejected"] == 1
    priced = build_insights(events, input_price_per_mtok=2.0, output_price_per_mtok=8.0)
    row = next(r for r in priced["players"] if r["player"] == "A")
    assert row["costLabel"].startswith("$0.012") and priced["pricing"]["configured"] is True


def test_redacted_diagnostic_bundle_never_leaks_secrets(tmp_path):
    from services.match.eventlog import EventLog

    db = tmp_path / "match.db"
    mid = "m_secret"
    log = EventLog.open(db, mid)
    log.create_match("twenty-questions", 1, ["A", "B"])
    log.append("match.created", {
        "game": "twenty-questions", "players": ["A", "B"], "seed": 1,
        "config": {"apiKey": "sk-supersecret0123456789", "nested": {"authorization": "Bearer abcdefghijklmnop"}, "note": "leak sk-abcdefgh12345678 and ghp_1234567890abcdef"},
    })
    log.append("action.applied", {"action": {"kind": "forfeit", "value": "", "api_key": "sk-hidden12345678"}, "effects": []}, player="B")
    log.close()

    bundle = build_diagnostic(db, mid, trace_id="trace-123")
    dumped = json.dumps(bundle, ensure_ascii=False)
    for secret in ("sk-supersecret0123456789", "abcdefghijklmnop", "sk-abcdefgh12345678", "ghp_1234567890abcdef", "sk-hidden12345678"):
        assert secret not in dumped
    assert bundle["traceId"] == "trace-123"
    assert bundle["failedTurns"] and bundle["failedTurns"][0]["player"] == "B"
    assert bundle["reproduce"]["game"] == "twenty-questions"
    blob = diagnostic_zip(bundle)
    with zipfile.ZipFile(__import__("io").BytesIO(blob)) as archive:
        assert set(archive.namelist()) == {"diagnostic.json", "summary.txt"}
        assert "sk-supersecret" not in archive.read("diagnostic.json").decode("utf-8")


class _ProbeHandler(BaseHTTPRequestHandler):
    ok = True

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("content-length") or 0)
        self.rfile.read(length)
        if not type(self).ok:
            self.send_response(500)
            self.end_headers()
            return
        payload = json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args):
        pass


def test_doctor_checks_env_ssrf_json_and_probe(monkeypatch):
    reset_settings()
    missing = run_doctor(api_key_env="MELEE_TEST_MISSING_KEY")
    assert missing["ok"] is False
    assert any(c["name"] == "env" and not c["ok"] for c in missing["checks"])

    blocked = run_doctor(base_url="http://127.0.0.1:9000/v1", api_key_env="MELEE_TEST_KEY")
    assert any(c["name"] == "ssrf" and not c["ok"] for c in blocked["checks"])

    monkeypatch.setenv("MELEE_TEST_KEY", "sk-test-should-not-appear")
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    reset_settings()
    server = HTTPServer(("127.0.0.1", 0), _ProbeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/v1"
        ok = run_doctor(base_url=url, model="probe-model", api_key_env="MELEE_TEST_KEY", probe=True, timeout=3)
        assert ok["ok"] is True
        assert "sk-test-should-not-appear" not in json.dumps(ok)
        _ProbeHandler.ok = False
        bad = run_doctor(base_url=url, model="probe-model", api_key_env="MELEE_TEST_KEY", probe=True, timeout=3)
        assert bad["ok"] is False and any(c["name"] == "probe" and not c["ok"] for c in bad["checks"])
    finally:
        server.shutdown()
        server.server_close()
        reset_settings()


def test_insights_diagnostic_and_report_endpoints(client):
    match = client.post("/matches", json={"game": "tic-tac-toe", "seed": 9, "players": [{"id": "A"}, {"id": "B"}]}).json()
    wait_finished(match["matchId"])
    insights = client.get(f"/matches/{match['matchId']}/insights?inputPricePerMTok=1&outputPricePerMTok=2").json()
    assert insights["pricing"]["configured"] is True
    assert len(insights["players"]) == 2
    diagnostic = client.get(f"/matches/{match['matchId']}/diagnostic").json()
    assert diagnostic["schema"] == "melee.diagnostic.v1" and diagnostic["eventSummary"]["total"] > 0
    zip_response = client.get(f"/matches/{match['matchId']}/diagnostic?format=zip")
    assert zip_response.status_code == 200 and zip_response.content[:2] == b"PK"
    report = client.get(f"/matches/{match['matchId']}/report").json()
    assert report["manifest"]["algorithm"] == "sha256"
    html_report = client.get(f"/matches/{match['matchId']}/report?format=html").text
    assert "<!DOCTYPE html>" in html_report and report["manifest"]["root"] in html_report
    tampered = json.loads(json.dumps(report))
    tampered["recap"]["oneLine"] = "tampered"
    result = client.post("/reports/verify", json={"report": tampered}).json()
    assert result["ok"] is False and any("recap" in p for p in result["problems"])


# ---------- 1.24 tournaments / lineups / concurrency ----------


def test_knockout_eight_players_produces_seven_fixtures_and_advances():
    season = Season(season_id="k", name="KO", game="tic-tac-toe")
    for pid in [f"P{i}" for i in range(8)]:
        season.add_player(pid, pid)
    season.build_knockout()
    assert season.format == "knockout"
    assert len(season.fixtures) == 4 and all(f[0] == 1 for f in season.fixtures)
    while any((r, a, b) not in _finished_pairs(season) and b != "__bye__" for r, a, b, _s in season.fixtures):
        round_no = max(r for r, *_ in season.fixtures)
        for r, a, b, _s in [f for f in season.fixtures if f[0] == round_no]:
            if (r, a, b) in _finished_pairs(season) or b == "__bye__":
                continue
            season.record(f"{season.season_id}_r{r}_{a}_{b}", a, b, a)
        advanced = season.advance_knockout()
        if len(season.fixtures) == round_no * 2 - 1 or any(f[0] == round_no for f in season.fixtures):
            # The final round has no next round; earlier rounds must advance.
            pass
        if round_no < 3:
            assert advanced
    assert len([f for f in season.fixtures if f[2] != "__bye__"]) == 7


def _finished_pairs(season: Season):
    return {(f[0], f[1], f[2]) for f in season.fixtures for r in season.results if r["playerA"] == f[1] and r["playerB"] == f[2]}


def test_swiss_three_rounds_never_repeat_a_pairing():
    season = Season(season_id="s", name="Swiss", game="tic-tac-toe")
    for pid in ["A", "B", "C", "D", "E", "F"]:
        season.add_player(pid, pid)
    season.build_swiss(rounds=3)
    for round_no in (1, 2, 3):
        pairs = sorted((a, b) for r, a, b, _s in season.fixtures if r == round_no and b != "__bye__")
        pairs = [tuple(sorted(p)) for p in pairs]
        assert len(pairs) == len(set(pairs)) == 3
        for r, a, b, _s in [f for f in season.fixtures if f[0] == round_no and f[2] != "__bye__"]:
            season.record(f"s_r{r}_{a}_{b}", a, b, a if (hash(a) + round_no) % 2 else b)
        if round_no < 3:
            assert season.advance_swiss()
    all_pairs = [tuple(sorted((a, b))) for r, a, b, _s in season.fixtures if b != "__bye__"]
    assert len(all_pairs) == 9
    assert len(set(all_pairs)) == 9


def test_concurrent_season_runner_respects_cap(tmp_path, monkeypatch):
    from services.match import schedule as schedule_module
    from services.match.schedule import run_season

    db = tmp_path / "s.db"
    season = Season(season_id="cg", name="CG", game="tic-tac-toe", concurrent_limit=2)
    for pid in ["A", "B", "C", "D"]:
        season.add_player(pid, pid)
    season.build_round_robin()
    from services.match.db import connect

    conn = connect(str(db), timeout=10)
    persist(conn, season)
    conn.close()

    active = 0
    peak = 0
    lock = threading.Lock()

    def fake_play(season_obj, *, round_no, a, b, db_path, agent_factory):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.04)
        with lock:
            active -= 1
        return schedule_module.MatchOutcome(matchId=f"cg_r{round_no}_{a}_{b}", round=round_no, a=a, b=b, winner=a, reason="ok")

    monkeypatch.setattr(schedule_module, "_play_fixture", fake_play)
    run = run_season("cg", db_path=db)
    assert len(run.outcomes) == 6
    assert peak <= 2 and peak >= 2
    assert active == 0


def test_lineup_versions_and_match_snapshot(client):
    created = client.post("/lineups", json={"name": "L1", "game": "tic-tac-toe", "specs": [{"id": "A"}, {"id": "B"}]})
    assert created.status_code == 201 and created.json()["version"] == 1
    lineup_id = created.json()["lineupId"]
    match = client.post("/matches", json={"game": "tic-tac-toe", "lineupId": lineup_id})
    assert match.status_code == 201
    wait_finished(match.json()["matchId"])
    updated = client.post("/lineups", json={"name": "L1", "game": "tic-tac-toe", "specs": [{"id": "C"}, {"id": "D"}]})
    assert updated.json()["version"] == 2
    snapshot = client.get(f"/matches/{match.json()['matchId']}/lineup").json()
    assert [spec["id"] for spec in snapshot["specs"]] == ["A", "B"] and snapshot["version"] == 1
    latest = client.get(f"/lineups/{lineup_id}").json()
    assert latest["version"] == 2 and len(latest["versions"]) == 2
    assert client.delete(f"/lineups/{lineup_id}").json()["deleted"] is True
    assert client.get(f"/lineups/{lineup_id}").status_code == 404


# ---------- 1.25 reliability / 1.26 cross-engine / 2.0 platform ----------


def test_storage_adapter_shared_root_and_media_gc(tmp_path, monkeypatch):
    shared = tmp_path / "shared"
    monkeypatch.setenv("MELEE_SHARED_MEDIA_DIR", str(shared))
    db = tmp_path / "data" / "match.db"
    db.parent.mkdir()
    assert media_root(db) == shared
    store = LocalStorage(shared)
    path = store.write_bytes("clips/m_orphan/01.mp4", b"video")
    assert path.exists() and path.read_bytes() == b"video"
    try:
        store.write_bytes("../escape.txt", b"no")
        raise AssertionError("path traversal should fail")
    except Exception as exc:  # noqa: BLE001
        assert "escapes" in str(exc)
    from services.match.eventlog import EventLog

    log = EventLog.open(db, "m_keep")
    log.create_match("tic-tac-toe", 1, ["A", "B"])
    log.close()
    store.write_bytes("clips/m_keep/01.mp4", b"keep")
    report = gc_media(db, apply=False)
    assert "clips/m_orphan/01.mp4" in report["orphans"] and "clips/m_keep/01.mp4" not in report["orphans"]
    applied = gc_media(db, apply=True)
    assert applied["removed"] == ["clips/m_orphan/01.mp4"]
    assert (shared / "clips/m_keep/01.mp4").exists()


def test_observability_a11y_budget_and_visual_helpers(tmp_path):
    alerts = (ROOT / "deploy/observability/alerts.yml").read_text(encoding="utf-8")
    for name in ("MeleeQueueBacklog", "MeleeDeadLetter", "MeleeHttp5xx", "MeleeOpsProblems", "MeleeStuckMatches"):
        assert name in alerts
    dashboard = json.loads((ROOT / "deploy/observability/grafana-dashboard.json").read_text(encoding="utf-8"))
    assert dashboard["uid"] == "melee-arena" and len(dashboard["panels"]) >= 5
    budget = _script("check_web_budget.py")
    assert budget.check(budget.collect()) == []
    assert budget.check({"js": {"x": 600 * 1024}, "html": {}, "css": {}})
    restore = (ROOT / "scripts/restore_drill.py").read_text(encoding="utf-8")
    assert "backup" in restore and "media-ticket" in restore and "card.png" in restore
    load = (ROOT / "scripts/load_baseline.py").read_text(encoding="utf-8")
    assert "duration" in load and "32" in load and "load-1.25.json" in load
    visual = _script("visual_regression.py")
    from PIL import Image

    a = tmp_path / "a.png"
    b = tmp_path / "b.png"
    Image.new("RGB", (20, 20), (10, 10, 10)).save(a)
    Image.new("RGB", (20, 20), (10, 10, 10)).save(b)
    assert visual.diff_ratio(a, b) == 0.0
    Image.new("RGB", (20, 20), (250, 250, 250)).save(b)
    assert visual.diff_ratio(a, b) == 1.0
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "chromium firefox webkit" in ci and "MELEE_REQUIRE_ALL_BROWSERS" in ci
    audit = (ROOT / "scripts/audit_ui.py").read_text(encoding="utf-8")
    assert "MELEE_REQUIRE_ALL_BROWSERS" in audit
    a11y = (ROOT / "scripts/check_a11y.py").read_text(encoding="utf-8")
    assert "skip-link" in a11y and "prefers-reduced-motion" in a11y
    docs = ROOT / "docs"
    for filename in ("RELEASE.md", "EMBED-SDK.md", "OBSERVABILITY.md", "TOURNAMENTS.md", "PLATFORM.md"):
        assert (docs / filename).exists(), filename
    assert (docs / "zh-CN" / "RELEASE.md").exists()


def test_stage_validation_fallback_and_venue_overview(client):
    with pytest.raises(StageValidationError):
        validate_stage_pack({"id": "bad id", "name": "x"})
    with pytest.raises(StageValidationError):
        validate_stage_pack({"id": "ok", "name": "x", "colors": {"gold": "red"}})
    with pytest.raises(StageValidationError):
        validate_stage_pack({"id": "ok", "name": "x", "unknown": 1})
    saved = client.post("/stages", json={"id": "night", "name": "Night Hall", "brandName": "HALL", "colors": {"gold": "#ffaa00"}, "camera": ["broadcast", "top"], "labels": {"sponsor": "ACME"}, "layout": "studio"})
    assert saved.status_code == 201
    assert client.get("/stages/night").json()["colors"]["gold"] == "#ffaa00"
    fallback = client.get("/stages/nope").json()
    assert fallback["id"] == "default" and fallback.get("fallback") is True
    assert client.post("/stages", json={"id": "x", "name": "x", "colors": {"gold": "not-a-color"}}).status_code == 422

    m1 = client.post("/matches", json={"game": "tic-tac-toe", "seed": 1, "players": [{"id": "A"}, {"id": "B"}]}).json()["matchId"]
    m2 = client.post("/matches", json={"game": "tic-tac-toe", "seed": 2, "players": [{"id": "C"}, {"id": "D"}]}).json()["matchId"]
    for vid, name in (("v1", "Hall A"), ("v2", "Hall B")):
        assert client.post("/venues", json={"venueId": vid, "name": name, "stageId": "night"}).status_code == 201
        for tid, mid in (("t1", m1), ("t2", m2)):
            assert client.post(f"/venues/{vid}/tables", json={"tableId": tid, "matchId": mid}).status_code == 201
    overview = client.get("/venues/overview").json()
    assert overview["count"] == 2 and overview["tableCount"] == 4
    assert len(overview["venues"][0]["tables"]) == 2


def test_role_permission_matrix_and_ui_guard(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_AUTH", "token")
    monkeypatch.setenv("MELEE_SECRET_KEY", "unit-test-secret-key")
    monkeypatch.setenv("MELEE_API_TOKENS", "admin:adm-token,director:dir-token,coach:coach-token,viewer:view-token")
    monkeypatch.setenv("MELEE_TOKEN_ROLE_MAP", "admin:admin,director:director,coach:coach,viewer:viewer")
    monkeypatch.setenv("MELEE_QUOTA_MATCHES", "100")
    reset_settings()
    try:
        client = make_client(tmp_path, monkeypatch, worker=False)
        headers = lambda name, token: {"Authorization": f"Bearer {token}"}
        me = {}
        for name, tok in (("admin", "adm-token"), ("director", "dir-token"), ("coach", "coach-token"), ("viewer", "view-token")):
            response = client.get("/me", headers=headers(name, tok))
            assert response.status_code == 200
            me[name] = response.json()
        assert {name: data["role"] for name, data in me.items()} == {"admin": "admin", "director": "director", "coach": "coach", "viewer": "viewer"}
        assert me["viewer"]["permissions"] == ["read"]
        stage = {"id": "s1", "name": "Stage"}
        assert client.post("/stages", json=stage, headers=headers("viewer", "view-token")).status_code == 403
        assert client.post("/stages", json=stage, headers=headers("coach", "coach-token")).status_code == 403
        assert client.post("/stages", json=stage, headers=headers("director", "dir-token")).status_code == 201
        lineup = {"name": "L", "game": "tic-tac-toe", "specs": [{"id": "A"}, {"id": "B"}]}
        assert client.post("/lineups", json=lineup, headers=headers("viewer", "view-token")).status_code == 403
        assert client.post("/lineups", json=lineup, headers=headers("coach", "coach-token")).status_code == 201
        match = {"game": "tic-tac-toe", "players": [{"id": "A"}, {"id": "B"}]}
        assert client.post("/matches", json=match, headers=headers("director", "dir-token")).status_code == 403
        assert client.post("/matches", json=match, headers=headers("admin", "adm-token")).status_code == 201
        assert client.get("/games", headers=headers("viewer", "view-token")).status_code == 200
        rb = client.post("/stages", json=stage, headers=headers("viewer", "view-token")).json()
        assert "detail" in rb
        role_js = (ROOT / "apps/web/src/role.js").read_text(encoding="utf-8")
        assert "data-perm" in role_js and "initRoleGuard" in role_js
        watch = (ROOT / "apps/web/watch.html").read_text(encoding="utf-8")
        assert 'data-perm="write_match"' in watch and 'data-perm="render"' in watch
    finally:
        stop_inline_worker()
        reset_settings()
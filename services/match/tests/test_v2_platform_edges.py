"""Edge-branch coverage for the 2.0.0 modules (validation, fallbacks, CLI)."""
from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from services.match import cli, lineups, stages
from services.match import season as season_module
from services.match.auth import AuthError, Principal, QuotaConfig, authenticate, has_permission, role_from_name
from services.match.doctor import run_doctor
from services.match.season import Season
from services.match.settings import reset_settings
from services.match.tests.support import make_client, wait_finished
from services.match.worker import stop_inline_worker

ROOT = Path(__file__).resolve().parents[3]


def test_stage_validation_all_error_branches_and_malformed_rows(tmp_path):
    bad_payloads = [
        [],
        {"id": "ok", "name": "x", "extra": 1},
        {"id": "", "name": "x"},
        {"id": "ok", "name": ""},
        {"id": "ok", "name": "x", "brandName": "b" * 41},
        {"id": "ok", "name": "x", "colors": []},
        {"id": "ok", "name": "x", "colors": {"nope": "#fff"}},
        {"id": "ok", "name": "x", "colors": {"gold": "red"}},
        {"id": "ok", "name": "x", "camera": []},
        {"id": "ok", "name": "x", "camera": ["orbit"]},
        {"id": "ok", "name": "x", "labels": []},
        {"id": "ok", "name": "x", "labels": {"k": 1}},
        {"id": "ok", "name": "x", "layout": "theater"},
    ]
    for payload in bad_payloads:
        with pytest.raises(stages.StageValidationError):
            stages.validate_stage_pack(payload)
    default = stages.default_stage()
    assert default["id"] == "default" and stages.get_stage(tmp_path / "x.db", None)["id"] == "default"
    ok = stages.save_stage(tmp_path / "x.db", {"id": "s1", "name": "Stage", "colors": {"cyan": "#00ffff"}})
    assert ok["colors"]["cyan"] == "#00ffff"
    listed = stages.list_stages(tmp_path / "x.db")
    assert [s["id"] for s in listed] == ["default", "s1"]
    assert stages.stage_css_vars({"colors": {"gold": "#fff", "unknown": "#000"}}) == {"--a3-gold": "#fff"}
    # Corrupted DB rows must not crash listing/lookup.
    from services.match.db import connect

    conn = connect(str(tmp_path / "x.db"))
    conn.execute("UPDATE stage_packs SET data = ? WHERE stage_id = 's1'", ("{broken",))
    conn.commit()
    conn.close()
    assert [s["id"] for s in stages.list_stages(tmp_path / "x.db")] == ["default"]
    assert stages.get_stage(tmp_path / "x.db", "s1").get("fallback") is True


def test_lineup_errors_and_version_paths(tmp_path):
    db = tmp_path / "l.db"
    for name, game, specs in [
        ("", "tic-tac-toe", [{"id": "A"}, {"id": "B"}]),
        ("L", "", [{"id": "A"}, {"id": "B"}]),
        ("L", "tic-tac-toe", "nope"),
        ("L", "tic-tac-toe", [{"id": "A"}]),
        ("L", "tic-tac-toe", ["bad", {"id": "B"}]),
        ("L", "tic-tac-toe", [{"id": "A"}, {"id": "A"}]),
        ("L", "tic-tac-toe", [{"id": ""}, {"id": "B"}]),
    ]:
        with pytest.raises(lineups.LineupError):
            lineups.save_lineup(db, name, game, specs)
    saved = lineups.save_lineup(db, "L", "tic-tac-toe", [{"id": "A"}, {"id": "B"}])
    assert lineups.list_lineups(db)[0]["specsCount"] == 2
    assert lineups.lineup_versions(db, saved["lineupId"])[0]["version"] == 1
    assert lineups.get_lineup(db, saved["lineupId"], 1)["version"] == 1
    with pytest.raises(lineups.LineupError):
        lineups.get_lineup(db, "ln_missing")
    with pytest.raises(lineups.LineupError):
        lineups.get_lineup(db, saved["lineupId"], 99)
    assert lineups.delete_lineup(db, saved["lineupId"]) is True
    assert lineups.delete_lineup(db, saved["lineupId"]) is False


class _BadHandler(BaseHTTPRequestHandler):
    mode = "not-json"

    def do_POST(self):  # noqa: N802
        self.rfile.read(int(self.headers.get("content-length") or 0))
        if type(self).mode == "not-json":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"not-json")
        elif type(self).mode == "no-choices":
            import json as _json

            body = _json.dumps({"object": "chat"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(500)
            self.end_headers()

    def log_message(self, *_args):
        pass


def test_doctor_edge_branches(monkeypatch):
    reset_settings()
    assert run_doctor()["ok"] is True
    assert run_doctor(api_key_env="{env:MELEE_EDGE_KEY}")["ok"] is False
    monkeypatch.setenv("MELEE_EDGE_KEY", "sk-edge-secret")
    assert run_doctor(api_key_env="{env:MELEE_EDGE_KEY}")["ok"] is True
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    reset_settings()
    server = HTTPServer(("127.0.0.1", 0), _BadHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        no_url = run_doctor(model="m", probe=True)
        assert any(c["name"] == "probe" and not c["ok"] and "base-url" in c["detail"] for c in no_url["checks"])
        no_model = run_doctor(base_url=url, probe=True)
        assert any(c["name"] == "probe" and not c["ok"] and "model" in c["detail"] for c in no_model["checks"])
        bad_key = run_doctor(base_url=url, model="m", api_key_env="MELEE_MISSING_EDGE", probe=True)
        assert any(c["name"] == "env" and not c["ok"] for c in bad_key["checks"])
        for mode in ("not-json", "no-choices", "server-error"):
            _BadHandler.mode = mode
            result = run_doctor(base_url=url, model="m", probe=True, timeout=3)
            assert result["ok"] is False and any(c["name"] == "probe" and not c["ok"] for c in result["checks"])
        # Unreachable port yields a clean failure with no secret in output.
        dead = run_doctor(base_url="http://127.0.0.1:9", model="m", probe=True, timeout=0.3)
        assert dead["ok"] is False and "sk-edge-secret" not in json.dumps(dead)
    finally:
        server.shutdown()
        server.server_close()
        reset_settings()


def test_auth_role_resolution_and_permissions():
    assert role_from_name("viewer") == "viewer"
    assert role_from_name("alice@coach") == "coach"
    assert role_from_name("alice@bogus") == "admin"
    assert role_from_name("alice", {"alice": "director"}) == "director"
    assert role_from_name("alice", {"alice": "bogus"}) == "admin"
    assert has_permission("admin", "anything") is True
    assert has_permission("director", "write_stage") is True
    assert has_permission("coach", "write_match") is False
    assert has_permission("viewer", "render") is False
    assert has_permission("unknown", "read") is False
    config = QuotaConfig(mode="token", tokens={"alice": "t1", "bob@viewer": "t2"}, roles={"alice": "coach"})
    assert authenticate(config, "Bearer t1").role == "coach"
    assert authenticate(config, "Bearer t2").role == "viewer"
    with pytest.raises(AuthError):
        authenticate(config, None)


def _fake_season(roster: int, fmt: str, **kwargs) -> Season:
    season = Season(season_id="edge", name="Edge", game="tic-tac-toe", format=fmt)
    for index in range(roster):
        season.add_player(f"P{index}", f"P{index}")
    if fmt == "knockout":
        season.build_knockout(**kwargs)
    elif fmt == "swiss":
        season.build_swiss(**kwargs)
    else:
        season.build_round_robin(**kwargs)
    return season


def test_season_knockout_swiss_byes_scheduling_and_guards():
    # Empty / incomplete guards
    empty = Season(season_id="e", name="E", game="tic-tac-toe", format="knockout")
    assert empty.advance_knockout() is False
    assert empty.advance_swiss() is False

    # Odd knockout with a bye and scheduled gap.
    ko = _fake_season(5, "knockout", start_at=1_000.0, interval_minutes=10.0)
    assert any(b == "__bye__" for _r, _a, b, _s in ko.fixtures)
    r1 = [f for f in ko.fixtures if f[0] == 1]
    for _r, a, b, _s in r1:
        if b != "__bye__":
            ko.record(f"ko_{a}_{b}", a, b, a)
    assert ko.advance_knockout() is True
    assert max(f[0] for f in ko.fixtures) == 2
    assert all(f[3] is not None for f in ko.fixtures if f[0] == 2)
    # Incomplete current round -> no advance; finished final -> no advance.
    assert ko.advance_knockout() is False
    single = _fake_season(1, "knockout")
    assert single.advance_knockout() is False
    # A bye-only current round completes immediately but produces one winner -> no next round.
    ko2 = _fake_season(3, "knockout")
    for _r, a, b, _s in [f for f in ko2.fixtures if f[0] == 1 and f[2] != "__bye__"]:
        ko2.record(f"ko2_{a}_{b}", a, b, a)
    assert ko2.advance_knockout() is True
    r2 = [f for f in ko2.fixtures if f[0] == 2]
    for _r, a, b, _s in r2:
        if b == "__bye__":
            pass
        else:
            ko2.record(f"ko2_r2_{a}_{b}", a, b, a)
    assert ko2.advance_knockout() is False

    # Swiss: draws, scheduled rounds, byes, and final-round guard.
    sw = _fake_season(5, "swiss", rounds=2, start_at=2_000.0, interval_minutes=5.0)
    assert any(b == "__bye__" for _r, _a, b, _s in sw.fixtures)
    assert sw.advance_swiss() is False  # incomplete round
    for _r, a, b, _s in [f for f in sw.fixtures if f[0] == 1]:
        if b != "__bye__":
            sw.record(f"sw_{a}_{b}", a, b, None)  # draw scores 0.5/0.5
    assert sw.advance_swiss() is True
    assert sw.advance_swiss() is False  # incomplete round 2
    for _r, a, b, _s in [f for f in sw.fixtures if f[0] == 2 and f[2] != "__bye__"]:
        sw.record(f"sw2_{a}_{b}", a, b, a)
    assert sw.advance_swiss() is False  # max rounds reached
    standings = sw.standings()
    assert standings and any(row.draws > 0 for row in standings)
    # Bye already awarded: second bye goes to another player without a previous bye.
    sw1 = _fake_season(3, "swiss", rounds=2)
    for _r, a, b, _s in [f for f in sw1.fixtures if f[0] == 1]:
        if b != "__bye__":
            sw1.record(f"s1_{a}_{b}", a, b, a)
    assert sw1.advance_swiss() is True
    assert sw1._scores()


def test_schedule_roundtrip_for_knockout_swiss_with_byes(tmp_path, monkeypatch):
    from services.match import schedule as sm
    from services.match.db import connect
    from services.match.season import persist

    calls: list[tuple[int, str, str]] = []

    def fake_play(season_obj, *, round_no, a, b, db_path, agent_factory):
        calls.append((round_no, a, b))
        return sm.MatchOutcome(matchId=f"{season_obj.season_id}_r{round_no}_{a}_{b}", round=round_no, a=a, b=b, winner=a, reason="ok")

    monkeypatch.setattr(sm, "_play_fixture", fake_play)
    db = tmp_path / "edge.db"
    conn = connect(str(db), timeout=10)
    ko = _fake_season(3, "knockout")
    ko.season_id = "ko_edge"
    persist(conn, ko)
    sw = _fake_season(5, "swiss", rounds=2)
    sw.season_id = "sw_edge"
    persist(conn, sw)
    # Future-scheduled season is skipped without playing.
    future = _fake_season(2, "round_robin", start_at=9_999_999_999.0, interval_minutes=5.0)
    future.season_id = "future_edge"
    persist(conn, future)
    conn.close()
    run_ko = sm.run_season("ko_edge", db_path=db)
    run_sw = sm.run_season("sw_edge", db_path=db)
    run_future = sm.run_season("future_edge", db_path=db)
    assert run_ko.played >= 2 and any(c[1] == "__bye__" or c[2] == "__bye__" for c in calls) is False
    assert run_sw.played >= 2 and run_future.played == 0
    # Default agent factory covers codenames/coup/web-coding branches.
    assert sm.default_agent("A", "codenames") is not None
    assert sm.default_agent("A", "coup") is not None
    assert sm.default_agent("A", "web-coding") is not None
    assert sm.default_agent("A", "tic-tac-toe") is not None


def test_platform_route_errors_and_variants(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch, worker=True)
    try:
        # Missing-lineup / malformed requests
        assert client.get("/lineups/missing").status_code == 404
        assert client.delete("/lineups/missing").status_code == 404
        created = client.post("/lineups", json={"name": "L", "game": "tic-tac-toe", "specs": [{"id": "A"}, {"id": "B"}]}).json()
        assert client.get(f"/lineups/{created['lineupId']}?version=99").status_code == 404
        wrong_game = client.post("/matches", json={"game": "connect-four", "lineupId": created["lineupId"]})
        assert wrong_game.status_code == 400
        assert client.get("/lineups").json()["count"] >= 1
        assert client.get("/stages").json()["count"] >= 1
        assert client.get("/matches/m_nope/lineup").status_code == 404
        assert client.get("/matches/m_nope/insights").status_code == 404
        assert client.get("/matches/m_nope/diagnostic").status_code == 404
        assert client.get("/matches/m_nope/report").status_code == 404
        assert client.get("/matches/m_nope/preview/A").status_code == 404
        # Created but not submitted preview -> 404
        match = client.post("/matches", json={"game": "web-coding", "seed": 7, "players": [{"id": "A"}, {"id": "B"}]}).json()
        wait_finished(match["matchId"])
        assert client.get(f"/matches/{match['matchId']}/preview/ZZ").status_code == 404
        # Venue validation errors
        assert client.post("/venues", json={"venueId": "bad id", "name": "x"}).status_code == 400
        assert client.post("/venues", json={"venueId": "v", "name": ""}).status_code in (400, 422)
        assert client.post("/venues/v/tables", json={"tableId": "t", "matchId": "m_missing"}).status_code == 400
        assert client.post("/venues", json={"venueId": "v", "name": "Hall"}).status_code == 201
        assert client.post("/venues/missing/tables", json={"tableId": "t", "matchId": match["matchId"]}).status_code == 400
        assert client.post("/venues/v/tables", json={"tableId": "bad id", "matchId": match["matchId"]}).status_code == 400
        # Preview auth branch (token mode)
        from services.match import api as api_module

        monkeypatch.setenv("MELEE_AUTH", "token")
        monkeypatch.setenv("MELEE_API_TOKENS", "viewer:vtok")
        monkeypatch.setenv("MELEE_TOKEN_ROLE_MAP", "viewer:viewer")
        reset_settings()
        assert client.get(f"/matches/{match['matchId']}/preview/A").status_code == 401
        assert client.get(f"/matches/{match['matchId']}/preview/A?token=wrong").status_code == 401
        assert client.get(f"/matches/{match['matchId']}/preview/A?token=vtok").status_code == 200
        assert client.get(f"/matches/{match['matchId']}/preview/A", headers={"Authorization": "Bearer vtok"}).status_code == 200
    finally:
        stop_inline_worker()
        reset_settings()


def test_cli_new_commands(tmp_path, monkeypatch, capsys):
    from services.match import doctor as doctor_module
    from services.match import reports as reports_module

    # doctor json true / false
    monkeypatch.setattr(doctor_module, "run_doctor", lambda **kwargs: {"ok": True, "checks": [{"name": "env", "ok": True, "detail": "ok"}]})
    assert cli.main(["doctor", "--json"]) == 0
    assert '"ok": true' in capsys.readouterr().out
    assert cli.main(["doctor"]) == 0
    assert "PASS env" in capsys.readouterr().out
    monkeypatch.setattr(doctor_module, "run_doctor", lambda **kwargs: {"ok": False, "checks": [{"name": "env", "ok": False, "detail": "missing"}]})
    assert cli.main(["doctor"]) == 1
    capsys.readouterr()

    # diagnose / report via patched _request
    def fake_request(base, path, **kwargs):
        if path.endswith("diagnostic?format=zip"):
            return 200, b"PK-fake"
        if path.endswith("diagnostic"):
            return 200, {"schema": "melee.diagnostic.v1", "ok": True}
        if path.endswith("report?format=html"):
            return 200, b"<html>report</html>"
        if path.endswith("report?format=json"):
            return 200, {"matchId": "m1", "manifest": {"root": "x"}}
        return 404, {"detail": "no"}

    monkeypatch.setattr(cli, "_request", fake_request)
    assert cli.main(["diagnose", "m1", "--out", str(tmp_path / "d.json")]) == 0
    assert json.loads((tmp_path / "d.json").read_text())["schema"] == "melee.diagnostic.v1"
    assert cli.main(["diagnose", "m1", "--out", str(tmp_path / "d.zip")]) == 0
    assert (tmp_path / "d.zip").read_bytes().startswith(b"PK")
    assert cli.main(["diagnose", "m1"]) == 0
    assert cli.main(["report", "m1", "--format", "html", "--out", str(tmp_path / "r.html")]) == 0
    assert "report" in (tmp_path / "r.html").read_text()
    assert cli.main(["report", "m1", "--out", str(tmp_path / "r.json")]) == 0
    assert cli.main(["report", "m1"]) == 0
    capsys.readouterr()
    # failing request path
    monkeypatch.setattr(cli, "_request", lambda *a, **k: (404, {"detail": "missing"}))
    assert cli.main(["diagnose", "missing"]) == 1
    assert cli.main(["report", "missing"]) == 1
    capsys.readouterr()

    # verify-report valid / tampered / invalid json / --json
    report = {"matchId": "m", "events": [], "config": {}, "insights": {}, "recap": {},
              "manifest": {"algorithm": "sha256", "sections": {}, "root": ""}}
    # build real hashes via reports module to make valid
    hashes = {name: reports_module._sha256(report[name]) for name in ("events", "config", "insights", "recap")}
    report["manifest"] = {"algorithm": "sha256", "sections": hashes, "root": reports_module._root_hash(hashes)}
    good = tmp_path / "good.json"
    good.write_text(json.dumps(report), encoding="utf-8")
    assert cli.main(["verify-report", str(good)]) == 0
    assert "report ok" in capsys.readouterr().out
    assert cli.main(["verify-report", str(good), "--json"]) == 0
    report["recap"] = {"tampered": True}
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(report), encoding="utf-8")
    assert cli.main(["verify-report", str(bad)]) == 1
    capsys.readouterr()
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{nope", encoding="utf-8")
    assert cli.main(["verify-report", str(invalid)]) == 1
    capsys.readouterr()

    # media-gc
    from services.match import storage

    monkeypatch.setattr(storage, "gc_media", lambda db, apply=False: {"dryRun": not apply, "orphans": []})
    assert cli.main(["media-gc", "--db", str(tmp_path / "x.db")]) == 0
    assert cli.main(["media-gc", "--db", str(tmp_path / "x.db"), "--apply"]) == 0
    capsys.readouterr()
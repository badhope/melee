"""v2.6.1 deep-audit regressions: template escaping, safe storage, URL encoding."""

from __future__ import annotations

import argparse
import asyncio
import json

from services.match import cli
from services.match.agents.scripted import _web_coding_document
from services.match.db import open_schema
from services.match.engine.web_coding import prompt_for, score_submission


def test_scripted_web_coding_escapes_player_and_survives_sandbox_storage():
    prompt = prompt_for(0)
    html = _web_coding_document(prompt, '<img src=x onerror=alert(1)>', 0)
    assert "<img src=x" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "if False" not in html
    # The preview iframe is sandboxed without same-origin: storage access must be guarded,
    # otherwise clicking Add/Enter throws SecurityError before render().
    line = next(line for line in html.splitlines() if "localStorage.setItem" in line)
    assert "try {" in line and "catch" in line and "render();" in line
    assert sum(score_submission(html, prompt).values()) >= 34


def test_mcp_tools_percent_encode_ids_and_query_values(monkeypatch):
    from services.match import mcp_server

    calls: list[str] = []

    def fake_call(path, **_kwargs):
        calls.append(path)
        return {}

    monkeypatch.setattr(mcp_server, "_call", fake_call)
    server = mcp_server.build_server()

    async def run():
        await server.call_tool("read_events", {"match_id": "m/1?x=2", "after": 7})
        await server.call_tool("match_recap", {"match_id": "m/1", "lang": "zh"})
        await server.call_tool("season_standings", {"season_id": "s/1"})

    asyncio.run(run())
    assert calls == [
        "/matches/m%2F1%3Fx%3D2/events?after=7",
        "/matches/m%2F1/recap?lang=zh",
        "/seasons/s%2F1",
    ]


def test_cli_encodes_ids_and_sanitizes_default_export_name(monkeypatch, tmp_path):
    calls: list[str] = []

    def fake_request(base, path, **kwargs):
        calls.append(path)
        return 200, {"events": []}

    def fake_fetch(args, path):
        calls.append(path)
        return 0, {"oneLine": "ok", "turns": 1, "rejected": 0, "problems": [], "highlights": []}

    monkeypatch.setattr(cli, "_request", fake_request)
    monkeypatch.setattr(cli, "_fetch", fake_fetch)
    monkeypatch.setattr(cli, "webbrowser", argparse.Namespace(open=lambda url: calls.append(url)))

    events_args = argparse.Namespace(
        api="http://api", match_id="m/1?x=2", after=-1, token="", lang="en", type="", follow=False, interval=0.1
    )
    assert cli._cmd_match_events(events_args) == 0
    get_args = argparse.Namespace(api="http://api", match_id="m/1", lang="zh", token="", json=False)
    assert cli._cmd_match_get(get_args) == 0
    cli._open_watch("http://api", "m/1?x=2", "zh")
    assert calls[0] == "/matches/m%2F1%3Fx%3D2/events?after=-1"
    assert calls[1] == "/matches/m%2F1/recap?lang=zh"
    assert calls[2] == "http://api/watch.html?match=m%2F1%3Fx%3D2&lang=zh"

    monkeypatch.chdir(tmp_path)
    export_args = argparse.Namespace(
        api="http://api", match_id="../../outside", format="json", reveal=False, out="", token=""
    )
    assert cli._cmd_match_export(export_args) == 0
    assert (tmp_path / "outside.melee.json").exists()
    assert (tmp_path / "outside.melee.json").read_text(encoding="utf-8") == json.dumps({"events": []}, ensure_ascii=False, indent=2)


def test_db_open_schema_creates_parent_and_surfaces_table(tmp_path):
    db = tmp_path / "nested" / "schema.db"
    conn = open_schema(db, "CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, name TEXT);", "audit261")
    try:
        conn.execute("INSERT INTO items (name) VALUES ('x')")
        conn.commit()
    finally:
        conn.close()
    assert db.exists()
    conn2 = open_schema(db, "CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, name TEXT);", "audit261")
    try:
        assert conn2.execute("SELECT name FROM items").fetchone()[0] == "x"
    finally:
        conn2.close()


def test_outbound_redirects_fail_closed_for_webhooks_and_clients():
    import http.server
    import threading
    import urllib.error
    import urllib.request

    import pytest

    from services.match import webhooks
    from services.match.outbound import open_no_redirect

    class Handler(http.server.BaseHTTPRequestHandler):
        seen: list[str] = []

        def do_GET(self):
            self._respond()

        def do_POST(self):
            self._respond()

        def _respond(self):
            Handler.seen.append(self.path)
            if self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "/target")
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with pytest.raises(urllib.error.HTTPError) as exc:
            open_no_redirect(urllib.request.Request(base + "/redirect"), timeout=2)
        assert exc.value.code == 302
        assert Handler.seen == ["/redirect"]
        ok, delivery = webhooks._deliver(base + "/redirect", b"{}", {}, 2, retries=0)
        assert ok is False and delivery.status == "http_error" and delivery.http_code == 302
        assert Handler.seen == ["/redirect", "/redirect"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

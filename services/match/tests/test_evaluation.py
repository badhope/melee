"""Evaluation platform tests: deterministic tracks/verifiers, BYOK API flow,
sandbox limits, key handling, aggregation and public leaderboard."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

from services.match import api as api_module
from services.match.evaluation import store
from services.match.evaluation.catalog import (
    TRACK_ORDER,
    build_all_tasks,
    compute_expected_sql,
    select_tasks,
)
from services.match.evaluation.client import EvalModelConfig, EvalModelError, _extract, _request_spec
from services.match.evaluation.sandbox import SandboxError, run_readonly_sql
from services.match.evaluation.verifiers import verify
from services.match.secrets import generate_key
from services.match.settings import reset_settings
from services.match.tests.support import make_client
from services.match.worker import stop_inline_worker

RICH_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Morning Mist Coffee</title>
<style>
:root{--ink:#123;--paper:#fff8ec} body{margin:0;font-family:system-ui;color:var(--ink);background:var(--paper)}
.hero{background:linear-gradient(135deg,#1b3a2f,#e8b86d);padding:4rem 1rem;border-radius:24px;box-shadow:0 20px 40px rgba(0,0,0,.2)}
.menu{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem}
.card{border-radius:16px;padding:1rem;background:#fff}
@keyframes rise{from{opacity:0}to{opacity:1}} .card{animation:rise .4s ease}
:focus-visible{outline:3px solid #111}
@media (max-width:640px){.menu{grid-template-columns:1fr}.hero{padding:2rem 1rem}}
</style>
</head>
<body>
<header><nav class="nav"><a href="#menu">menu 菜单</a></nav></header>
<main class="hero">
<h1>Morning Mist Coffee</h1>
<p>晨雾咖啡 · 每一杯都有山雾的清醒。Find us at our address 地址 in the old town.</p>
<section id="menu" class="menu">
<article class="card"><h2>晨雾拿铁</h2><p>menu item 28 元</p></article>
<article class="card"><h2>山岚美式</h2><p>menu item 24 元</p></article>
<article class="card"><h2>松针冷萃</h2><p>menu item 32 元</p></article>
</section>
<section class="card"><h2>Visit</h2><p>Open 7:30–20:00 · address 地址：老街 12 号</p>
<label for="name">Name</label><input id="name" type="text">
<button type="button" id="visitBtn">button Visit</button>
</section>
<section class="card"><h2>Hours &amp; notes</h2><p>Morning Mist Coffee · hero · 区域说明 · 店内座位充足 · 手冲豆单每日轮换。</p></section>
</main>
<footer><p>Morning Mist Coffee</p></footer>
<script>
const btn = document.querySelector('#visitBtn');
btn.addEventListener('click', () => { document.body.classList.toggle('open'); localStorage.setItem('visit', '1'); });
let open = false;
function toggle(){ open = !open; }
</script>
</body>
</html>
"""


def correct_answer(task) -> str:
    v = task.verifier
    kind = v.get("kind")
    if kind == "flag":
        return str(v["expected"])
    if kind in {"numeric", "text"}:
        return f"ANSWER: {v['expected']}"
    if kind == "sql":
        return "```sql\n" + v["expectedSql"] + "\n```"
    if kind == "json_exact":
        return json.dumps(v["expected"], ensure_ascii=False)
    if kind == "csv_budget":
        lines = ["item,qty,unit_price,subtotal"]
        total = 0.0
        for item in v["items"]:
            subtotal = round(item["qty"] * item["unit_price"], 2)
            total += subtotal
            lines.append(f"{item['item']},{item['qty']},{item['unit_price']:.2f},{subtotal:.2f}")
        lines.append(f"TOTAL,,,{total:.2f}")
        return "```csv\n" + "\n".join(lines) + "\n```"
    if kind == "json_action_items":
        return json.dumps(
            [{"owner": item["owner"], "due": item["due"], "task": "".join(item["keywords"])} for item in v["expected"]],
            ensure_ascii=False,
        )
    if kind == "web_html":
        return RICH_HTML
    raise AssertionError(kind)


class FakeModelServer:
    """OpenAI-compatible fake provider whose answers are keyed by user prompt."""

    def __init__(self, answers: dict[str, str], *, api_key: str = "sk-test-secret", fail_status: int | None = None) -> None:
        self.answers = answers
        self.api_key = api_key
        self.fail_status = fail_status
        self.calls: list[dict[str, Any]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("content-length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                outer.calls.append({"path": self.path, "auth": self.headers.get("authorization"), "body": body})
                if outer.fail_status:
                    self.send_response(outer.fail_status)
                    self.end_headers()
                    self.wfile.write(b"provider failure")
                    return
                if self.headers.get("authorization") != f"Bearer {outer.api_key}":
                    self.send_response(401)
                    self.end_headers()
                    self.wfile.write(b"unauthorized")
                    return
                messages = body.get("messages") or []
                prompt = ""
                for message in messages:
                    if message.get("role") == "user":
                        prompt = message.get("content") or ""
                answer = outer.answers.get(prompt, "I cannot answer this.")
                payload = {
                    "choices": [{"message": {"role": "assistant", "content": answer}}],
                    "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150},
                }
                encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def log_message(self, *_args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()


def _answers_for(seed: int, task_ids: list[str] | None = None) -> dict[str, str]:
    tasks = build_all_tasks(seed)
    if task_ids:
        wanted = set(task_ids)
        tasks = [task for task in tasks if task.id in wanted]
    return {task.prompt: correct_answer(task) for task in tasks}


# ---------- catalog / verifiers / sandbox ----------


def test_catalog_tracks_selection_and_public_task_shape():
    tasks = build_all_tasks(42)
    assert len(tasks) == 24  # 6 cyber + 3 web + 5 tracks x 3
    assert {track: sum(1 for t in tasks if t.track == track) for track in TRACK_ORDER} == {
        "cyber": 6, "web": 3, "sql": 3, "data": 3, "agent": 3, "math": 3, "office": 3,
    }
    assert len(select_tasks(None, "quick", None, 42)) == 14
    assert len(select_tasks(None, "full", None, 42)) == 24
    assert [t.id for t in select_tasks(["math"], "quick", None, 42)] == ["math-tank-fill", "math-algebra"]
    assert [t.id for t in select_tasks([], "full", ["cyber-caesar", "cyber-caesar", "math-tank-fill"], 42)] == [
        "cyber-caesar", "math-tank-fill",
    ]
    with pytest.raises(ValueError):
        select_tasks(["nope"], "quick")
    with pytest.raises(ValueError):
        select_tasks(None, "quick", ["nope"])
    public = tasks[0].public()
    assert "verifier" not in public and "expected" not in json.dumps(public)
    # Cyber flag is regenerated per run seed and never hardcoded in the prompt.
    other = {t.id: t for t in build_all_tasks(43)}
    first = {t.id: t for t in tasks}
    assert first["cyber-caesar"].verifier["expected"] != other["cyber-caesar"].verifier["expected"]


def test_all_verifiers_accept_correct_and_reject_bad_answers():
    tasks = build_all_tasks(7)
    for task in tasks:
        good = verify(task, correct_answer(task))
        assert good.passed, (task.id, good.detail)
        if task.verifier["kind"] != "web_html":
            assert good.score == 1.0
        else:
            assert good.score >= 0.6
        bad = verify(task, "definitely wrong output")
        assert not bad.passed, task.id

    by_id = {task.id: task for task in tasks}
    # Extraction tolerances
    assert verify(by_id["math-tank-fill"], "过程...\n**ANSWER: 4.50 小时**").passed
    assert verify(by_id["math-truth-teller"], "推理\nANSWER：B").passed
    assert verify(by_id["cyber-caesar"], "thinking first\n" + by_id["cyber-caesar"].verifier["expected"] + "\n").passed
    assert not verify(by_id["cyber-caesar"], "flag{not-the-answer}").passed
    # SQL result comparison + readonly sandbox
    sql_task = by_id["sql-top-customers"]
    expected_rows = compute_expected_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], sql_task.verifier["expectedSql"])
    assert expected_rows[0][0] == "Chen" and round(expected_rows[0][1], 2) == 310.25
    assert verify(sql_task, "SELECT c.name, ROUND(SUM(o.amount),2) FROM customers c JOIN orders o ON o.customer_id=c.id WHERE o.status='paid' GROUP BY c.id ORDER BY 2 DESC, 1 ASC LIMIT 3").passed
    with pytest.raises(SandboxError):
        run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "DELETE FROM customers")
    with pytest.raises(SandboxError):
        run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "SELECT 1; DROP TABLE customers")
    with pytest.raises(SandboxError):
        run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "PRAGMA table_info(customers)")
    with pytest.raises(SandboxError):
        run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "ATTACH DATABASE '/tmp/x' AS x")
    assert run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "SELECT COUNT(*) FROM customers;") == [(5,)]
    # Write attempt gets a deterministic failure (not an exception escaping verify)
    denied = verify(sql_task, "```sql\nDELETE FROM customers\n```")
    assert not denied.passed and "SELECT" in denied.detail or "SELECT" in " ".join(c["detail"] for c in denied.checks)
    # Web partial score
    web_task = by_id["web-landing"]
    rich = verify(web_task, RICH_HTML)
    assert rich.passed and rich.score > 0.8 and len(rich.checks) == 4
    # CSV total
    csv_task = by_id["office-budget-csv"]
    assert verify(csv_task, correct_answer(csv_task).replace("795.00", "700.00")).passed is False
    # Action items accept reordered list, reject missing owner
    office = by_id["office-action-items"]
    data = json.loads(correct_answer(office))
    assert verify(office, json.dumps(list(reversed(data)), ensure_ascii=False)).passed
    data[0]["owner"] = "别人"
    assert not verify(office, json.dumps(data, ensure_ascii=False)).passed
    # Bad JSON / empty output never raises
    assert not verify(by_id["agent-calendar-event"], "not json").passed
    assert not verify(by_id["data-q2-growth"], "").passed


def test_model_client_wire_protocols_and_redaction():
    cfg = EvalModelConfig(base_url="https://api.example.com/v1", api_key="sk-secret-xyz", model="demo", protocol="anthropic")
    url, headers, payload = _request_spec(cfg, [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}])
    assert url.endswith("/messages") and headers["x-api-key"] == "sk-secret-xyz"
    assert payload["system"] == "sys" and payload["messages"] == [{"role": "user", "content": "hi"}]
    cfg.protocol = "gemini"
    url, headers, payload = _request_spec(cfg, [{"role": "user", "content": "hi"}])
    assert url.endswith("/models/demo:generateContent") and headers["x-goog-api-key"] == "sk-secret-xyz"
    assert payload["contents"][0]["parts"][0]["text"] == "hi"
    text, inp, out, total = _extract("anthropic", {"content": [{"type": "text", "text": "ok"}], "usage": {"input_tokens": 3, "output_tokens": 4}})
    assert (text, inp, out, total) == ("ok", 3, 4, 7)
    text, inp, out, total = _extract("gemini", {"candidates": [{"content": {"parts": [{"text": "yo"}]}}], "usageMetadata": {"promptTokenCount": 2, "candidatesTokenCount": 5}})
    assert (text, inp, out, total) == ("yo", 2, 5, 7)
    with pytest.raises(EvalModelError):
        _extract("openai", {"choices": []})
    with pytest.raises(EvalModelError):
        _extract("gemini", {"candidates": []})


# ---------- API / BYOK flow ----------


def test_eval_api_byok_encryption_run_publish_and_leaderboard(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    monkeypatch.setenv("MELEE_QUOTA_MATCHES", "100")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=True)
    seed = 7
    wanted = ["cyber-caesar", "sql-top-customers", "math-tank-fill", "office-budget-csv"]
    bad_wanted = ["cyber-caesar", "math-algebra"]
    secret = "sk-test-secret-123456"
    try:
        tracks = client.get("/eval/tracks").json()
        assert tracks["suiteVersion"] == "eval-v1" and tracks["trackCount"] == 7 and tracks["fullTasks"] == 24
        assert tracks["quickTasks"] == 14
        assert client.get("/eval/tasks?track=cyber").json()["count"] == 6
        assert client.get("/eval/tasks?track=nope").status_code == 400
        # Missing secret key rejects safely before storing anything.
        assert client.post("/eval/models", json={
            "name": "Bad", "baseUrl": "https://api.example.com/v1", "model": "m", "apiKey": "sk-unit-secret-abc",
            "protocol": "nope",
        }).status_code == 422
        # Metadata IP stays blocked even with private endpoints enabled.
        ssrf = client.post("/eval/models", json={
            "name": "SSRF", "baseUrl": "http://169.254.169.254/v1", "model": "m", "apiKey": "sk-unit-secret-abc",
        })
        assert ssrf.status_code == 422 and "sk-unit-secret-abc" not in ssrf.text

        with FakeModelServer(_answers_for(seed, wanted), api_key=secret) as good_server:
            created = client.post("/eval/models", json={
                "name": "Good Model", "baseUrl": good_server.url, "model": "good-1", "apiKey": secret,
                "protocol": "openai", "temperature": 0.1, "maxTokens": 1024,
                "priceInputPerMTok": 1.0, "priceOutputPerMTok": 2.0,
            })
            assert created.status_code == 201, created.text
            model = created.json()
            assert model["hasKey"] and model["keyFingerprint"] and secret not in created.text
            assert model["baseUrl"] == good_server.url
            raw_conn = sqlite3.connect(str(api_module.DB_PATH))
            stored_key = raw_conn.execute("SELECT api_key_enc FROM eval_models WHERE model_id = ?", (model["modelId"],)).fetchone()[0]
            raw_conn.close()
            assert stored_key.startswith("enc:v1:") and secret not in stored_key
            models = client.get("/eval/models").json()
            assert models["count"] == 1 and secret not in json.dumps(models)
            probe = client.post(f"/eval/models/{model['modelId']}/test")
            assert probe.status_code == 200 and probe.json()["ok"] is True
            assert good_server.calls and good_server.calls[0]["auth"] == f"Bearer {secret}"
            assert secret not in json.dumps(probe.json())

            run_resp = client.post("/eval/runs", json={
                "modelId": model["modelId"], "taskIds": wanted, "seed": seed, "submitToLeaderboard": False,
            })
            assert run_resp.status_code == 201, run_resp.text
            run_id = run_resp.json()["runId"]
            assert run_resp.json()["totalTasks"] == 4
            deadline = time.time() + 25
            detail: dict[str, Any] = {}
            while time.time() < deadline:
                detail = client.get(f"/eval/runs/{run_id}").json()
                if detail["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.1)
            assert detail["status"] == "completed", detail
            assert detail["percent"] == 100.0 and detail["passedTasks"] == 4 and detail["completedTasks"] == 4
            assert detail["costUsd"] is not None and detail["costUsd"] > 0
            assert detail["mine"] is True
            assert "owner" not in detail and "snapshot" not in detail
            results = {item["taskId"]: item for item in detail["results"]}
            assert all(item["passed"] and item["status"] == "done" for item in results.values())
            assert results["cyber-caesar"]["checks"][0]["name"] == "flag"
            assert "expected" not in json.dumps(results)
            assert secret not in json.dumps(detail)
            # Each task was called exactly once (probe call excluded)
            assert sum(1 for call in good_server.calls if call["body"].get("max_tokens") == 1024) == 4

            # Private run is not on the leaderboard.
            assert client.get("/eval/leaderboard").json()["entries"] == []
            my_runs = client.get("/eval/runs").json()
            assert any(item["runId"] == run_id for item in my_runs["runs"])
            published = client.post(f"/eval/runs/{run_id}/publish")
            assert published.status_code == 200 and published.json()["public"] is True
            board = client.get("/eval/leaderboard").json()
            assert board["trackCount"] == 7 and board["totalModels"] == 1
            entry = board["entries"][0]
            assert entry["name"] == "Good Model" and entry["score"] == round(400 / 7, 2) and entry["tracksCovered"] == 4
            assert entry["tracks"]["cyber"]["score"] == 100.0 and entry["tracks"]["cyber"]["passed"] == 1
            cyber_board = client.get("/eval/leaderboard?track=cyber").json()
            assert cyber_board["entries"][0]["score"] == 100.0
            assert client.get("/eval/leaderboard?track=invalid").status_code == 400

        # A second, wrong model ranks below the first; task errors are recorded, not fatal.
        with FakeModelServer({}, api_key="sk-other-secret") as bad_server:
            bad_model = client.post("/eval/models", json={
                "name": "Weak Model", "baseUrl": bad_server.url, "model": "weak-1", "apiKey": "sk-other-secret",
            }).json()
            run2 = client.post("/eval/runs", json={
                "modelId": bad_model["modelId"], "taskIds": bad_wanted, "seed": seed, "profile": "quick",
                "submitToLeaderboard": True,
            }).json()
            deadline = time.time() + 20
            while time.time() < deadline:
                d2 = client.get(f"/eval/runs/{run2['runId']}").json()
                if d2["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.1)
            assert d2["status"] == "completed" and d2["percent"] == 0.0 and d2["passedTasks"] == 0
            board2 = client.get("/eval/leaderboard?track=cyber").json()
            assert [item["name"] for item in board2["entries"]] == ["Good Model", "Weak Model"]
            assert board2["entries"][1]["score"] == 0.0

        # Archive hides the model from future selections.
        archived = client.delete(f"/eval/models/{model['modelId']}")
        assert archived.status_code == 200 and archived.json()["archived"] is True
        assert client.post("/eval/runs", json={"modelId": model["modelId"], "taskIds": wanted}).status_code == 404
        assert all(item["modelId"] != model["modelId"] for item in client.get("/eval/models").json()["models"])
    finally:
        stop_inline_worker()
        reset_settings()


def test_eval_model_requires_secret_key_and_handles_provider_errors(tmp_path, monkeypatch):
    monkeypatch.delenv("MELEE_SECRET_KEY", raising=False)
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=False)
    try:
        missing = client.post("/eval/models", json={
            "name": "No Key", "baseUrl": "http://127.0.0.1:1/v1", "model": "m", "apiKey": "sk-abc",
        })
        assert missing.status_code == 400 and "MELEE_SECRET_KEY" in missing.text, missing.text
        assert client.get("/eval/models").json()["count"] == 0
    finally:
        stop_inline_worker()
        reset_settings()

    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    reset_settings()
    client = make_client(tmp_path / "second", monkeypatch, worker=False) if False else make_client(tmp_path, monkeypatch, worker=False)
    try:
        with FakeModelServer({}, api_key="sk-right", fail_status=401) as failing:
            model = client.post("/eval/models", json={
                "name": "Broken", "baseUrl": failing.url, "model": "m", "apiKey": "sk-wrong-secret",
            }).json()
            probe = client.post(f"/eval/models/{model['modelId']}/test").json()
            assert probe["ok"] is False and "401" in probe["error"]
            assert "sk-wrong-secret" not in json.dumps(probe)
    finally:
        stop_inline_worker()
        reset_settings()


def test_eval_web_run_partial_credit_and_quick_profile(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=True)
    seed = 3
    wanted = ["web-landing", "cyber-caesar", "math-tank-fill"]
    try:
        with FakeModelServer(_answers_for(seed, wanted)) as server:
            model = client.post("/eval/models", json={
                "name": "Mixed", "baseUrl": server.url, "model": "mixed-1", "apiKey": "sk-test-secret",
            }).json()
            run = client.post("/eval/runs", json={"modelId": model["modelId"], "taskIds": wanted, "seed": seed}).json()
            deadline = time.time() + 20
            detail = {}
            while time.time() < deadline:
                detail = client.get(f"/eval/runs/{run['runId']}").json()
                if detail["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.1)
            assert detail["status"] == "completed"
            by_id = {item["taskId"]: item for item in detail["results"]}
            web = by_id["web-landing"]
            assert web["passed"] and 0.6 <= web["score"] < 1.0 and len(web["checks"]) == 4
            assert by_id["cyber-caesar"]["score"] == 1.0 and by_id["math-tank-fill"]["score"] == 1.0
            assert 85.0 < detail["percent"] < 100.0 and detail["completedTasks"] == 3
    finally:
        stop_inline_worker()
        reset_settings()


# ---------- aggregation ----------


def test_store_leaderboard_best_per_track_overall_denominator_and_attempts(tmp_path):
    db = tmp_path / "eval.db"
    seed = 5
    tasks = {task.id: task for task in build_all_tasks(seed)}
    model = {
        "model_id": "em_fixed", "name": "Alpha", "base_url": "https://api.example.com/v1",
        "provider": "api.example.com", "model": "alpha-1",
    }

    def run_once(task_ids: list[str], score_by_id: dict[str, float], public: bool = True) -> str:
        run = store.create_run(
            db,
            owner="alice",
            model=model,
            tasks=[tasks[task_id].snapshot() for task_id in task_ids],
            tracks=list(dict.fromkeys(tasks[task_id].track for task_id in task_ids)),
            profile="quick",
            seed=seed,
            suite_version="eval-v1",
            public=public,
        )
        for task_id in task_ids:
            score = score_by_id[task_id]
            store.save_result(
                db, run["runId"], task_id, status="done", score=score, passed=score >= 1.0,
                elapsed_ms=100, output="ok", check={"detail": "ok", "checks": []}, input_tokens=10, output_tokens=5, cost_usd=0.001,
            )
        store.finish_run(db, run["runId"])
        return run["runId"]

    # Attempt 1: 0 on both. Attempt 2: 100 on cyber, 50 on math. Best per track wins.
    run_once(["cyber-caesar", "math-tank-fill"], {"cyber-caesar": 0.0, "math-tank-fill": 0.0})
    best_run = run_once(["cyber-caesar", "math-tank-fill"], {"cyber-caesar": 1.0, "math-tank-fill": 0.5})
    # Private run must not leak in.
    run_once(["cyber-xor"], {"cyber-xor": 1.0}, public=False)

    board = store.leaderboard(db)
    assert len(board["entries"]) == 1
    entry = board["entries"][0]
    assert entry["tracksCovered"] == 2 and entry["trackCount"] == 7
    assert entry["tracks"]["cyber"]["score"] == 100.0 and entry["tracks"]["cyber"]["attempts"] == 2
    assert entry["tracks"]["math"]["score"] == 50.0 and entry["tracks"]["math"]["runId"] == best_run
    assert entry["overallScore"] == round((100.0 + 50.0) / 7, 2) == 21.43
    # Track filter only keeps models with that track.
    cyber = store.leaderboard(db, track="cyber")
    assert cyber["entries"][0]["score"] == 100.0
    assert store.leaderboard(db, track="agent")["entries"] == []
    # publish_run requires a completed private run and owner.
    with pytest.raises(store.EvaluationStoreError):
        store.publish_run(db, "missing", "alice")
    with pytest.raises(store.EvaluationStoreError):
        store.publish_run(db, best_run, "bob")

def test_eval_token_roles_and_owner_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_AUTH", "token")
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    monkeypatch.setenv(
        "MELEE_API_TOKENS",
        "admin:adm-token,alice@coach:alice-token,bob@coach:bob-token,viewer:view-token",
    )
    monkeypatch.setenv("MELEE_TOKEN_ROLE_MAP", "admin:admin,viewer:viewer")
    monkeypatch.setenv("MELEE_QUOTA_RENDERS", "100")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=False)
    headers = lambda tok: {"Authorization": f"Bearer {tok}"}
    try:
        assert client.get("/eval/tracks").status_code == 401
        assert client.get("/eval/tracks", headers=headers("view-token")).status_code == 200
        body = {"name": "Alice Model", "baseUrl": "http://127.0.0.1:1/v1", "model": "m1", "apiKey": "sk-alice-123456"}
        assert client.post("/eval/models", json=body, headers=headers("view-token")).status_code == 403
        created = client.post("/eval/models", json=body, headers=headers("alice-token"))
        assert created.status_code == 201, created.text
        model_id = created.json()["modelId"]
        assert "sk-alice-123456" not in created.text
        # Alice sees it; Bob neither sees nor can test/delete/use it.
        assert client.get("/eval/models", headers=headers("alice-token")).json()["count"] == 1
        assert client.get("/eval/models", headers=headers("bob-token")).json()["count"] == 0
        assert client.post(f"/eval/models/{model_id}/test", headers=headers("bob-token")).status_code == 404
        assert client.delete(f"/eval/models/{model_id}", headers=headers("bob-token")).status_code == 404
        assert client.post("/eval/runs", json={"modelId": model_id, "tracks": ["math"]}, headers=headers("bob-token")).status_code == 404
        # Alice can queue a run; Bob cannot read it, admin can.
        run = client.post("/eval/runs", json={"modelId": model_id, "tracks": ["math"], "profile": "quick", "seed": 1}, headers=headers("alice-token"))
        assert run.status_code == 201, run.text
        run_id = run.json()["runId"]
        assert client.get(f"/eval/runs/{run_id}", headers=headers("bob-token")).status_code == 404
        assert client.get(f"/eval/runs/{run_id}", headers=headers("view-token")).status_code == 404
        admin_view = client.get(f"/eval/runs/{run_id}", headers=headers("adm-token"))
        assert admin_view.status_code == 200 and admin_view.json()["mine"] is True
        # Leaderboard is readable by any authenticated role and contains no secrets.
        board = client.get("/eval/leaderboard", headers=headers("view-token"))
        assert board.status_code == 200 and "sk-alice-123456" not in board.text
    finally:
        stop_inline_worker()
        reset_settings()


def test_eval_frontend_static_contract():
    root = Path(__file__).resolve().parents[3]
    html = (root / "apps/web/eval.html").read_text(encoding="utf-8")
    js = (root / "apps/web/src/eval.js").read_text(encoding="utf-8")
    css = (root / "apps/web/eval.css").read_text(encoding="utf-8")
    for marker in ("eval.js", "eval.css", 'id="main"', "skip-link", "aria-live", "evModelForm", "evSuiteProfile", "evTrackPick"):
        assert marker in html, marker
    assert "evRadarCanvas" in js and "drawRadar" in js
    assert "innerHTML" not in js, "user/model text must never be rendered with innerHTML"
    for path in ("/eval/tracks", "/eval/models", "/eval/runs", "/eval/leaderboard", "/publish", "/test"):
        assert path in js, path
    assert "prefers-reduced-motion" in css and "evProgress" in css
    nav = (root / "apps/web/src/nav.js").read_text(encoding="utf-8")
    assert "eval.html" in nav and "nav.eval" in nav
    watch = (root / "apps/web/watch.html").read_text(encoding="utf-8")
    assert 'href="eval.html"' in watch
    a11y = (root / "scripts/check_a11y.py").read_text(encoding="utf-8")
    assert "eval.html" in a11y
    i18n = (root / "apps/web/src/i18n.js").read_text(encoding="utf-8")
    for key in ("nav.eval", "eval.title", "eval.modelHint", "eval.overallLabel", "eval.pageTitle"):
        assert i18n.count(f"'{key}'") == 2, key

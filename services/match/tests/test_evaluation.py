"""Evaluation platform tests for the hard ``eval-v2`` suite: deterministic
tracks/verifiers, multi-turn tool environments, BYOK API flow, sandbox limits,
key handling, aggregation and suite-isolated public leaderboard."""
from __future__ import annotations

import base64
import json
import math
import sqlite3
import threading
import time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

from services.match import api as api_module
from services.match.evaluation import store
from services.match.evaluation.catalog import (
    SUITE_VERSION,
    TRACK_ORDER,
    build_all_tasks,
    compute_expected_sql,
    select_tasks,
)
from services.match.evaluation.client import EvalModelConfig, EvalModelError, _extract, _request_spec
from services.match.evaluation.environments import build_environment, calendar_spec
from services.match.evaluation.sandbox import SandboxError, run_readonly_sql
from services.match.evaluation.verifiers import verify
from services.match.secrets import generate_key
from services.match.settings import reset_settings
from services.match.tests.support import make_client
from services.match.worker import stop_inline_worker

SAMPLE_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>离线应用</title>
<style>
:root { --bg: #f7f5ef; --fg: #18211b; --line: #d8d4c8; }
* { box-sizing: border-box; }
body { margin: 0; font-family: system-ui, sans-serif; background: var(--bg); color: var(--fg); }
header { padding: 20px; border-bottom: 1px solid var(--line); }
main { max-width: 1080px; margin: 0 auto; padding: 24px; display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); }
.card { background: #fff; border: 1px solid var(--line); border-radius: 14px; padding: 16px; box-shadow: 0 8px 30px rgba(0,0,0,.06); animation: fade .4s ease; }
button { background: linear-gradient(135deg, #0f766e, #115e59); color: #fff; border: 0; padding: 10px 16px; border-radius: 10px; }
button:focus-visible, input:focus { outline: 3px solid #f59e0b; outline-offset: 2px; }
@keyframes fade { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
@media (max-width: 640px) { main { grid-template-columns: 1fr; padding: 12px; } }
dialog[role="dialog"] { border: 0; border-radius: 12px; padding: 20px; }
</style>
</head>
<body>
<header><h1>离线工具应用</h1><nav><button type="button" id="undo">撤销 undo</button></nav></header>
<main>
<section aria-label="输入区" class="card"><label for="q">搜索 / 筛选</label><input id="q" type="search" placeholder="search filter"><div aria-live="polite" id="live">准备就绪</div></section>
<section class="card"><h2>原生图表与表格</h2><canvas id="chart" width="320" height="180"></canvas><svg viewBox="0 0 100 40"><rect width="60" height="20" fill="#0f766e"></rect></svg><table><thead><tr><th>项目</th><th>数值</th></tr></thead><tbody><tr><td>CSV budget</td><td>100</td></tr></tbody></table></section>
<section class="card"><h2>看板</h2><p>kanban tasks with drag and drop search filter undo keyboard planner grid overlap json state.</p><button type="button">添加</button></section>
<section class="card"><h2>预算</h2><p>budget CSV parsing, native canvas and svg chart, sortable table, localStorage persistence, focus-visible states.</p><button type="button">解析</button></section>
<section class="card"><h2>周计划</h2><p>weekly planner keyboard navigation aria-label grid, overlap validation, undo delete, responsive list view.</p><button type="button">新建</button></section>
<section class="card"><h2>无障碍</h2><p>aria-live announcements, dialog focus management, visible focus styles, reduced motion friendly animation.</p><button type="button">保存</button></section>
</main>
<dialog role="dialog" aria-modal="true" id="dlg"><h2>编辑</h2><button type="button" onclick="this.closest('dialog').close()">关闭</button></dialog>
<script>
const state = JSON.parse(localStorage.getItem('demo-state') || '{"items":[]}');
const live = document.getElementById('live');
const input = document.getElementById('q');
function save() { localStorage.setItem('demo-state', JSON.stringify(state)); }
function render() { live.textContent = '共 ' + state.items.length + ' 项'; save(); }
input.addEventListener('input', () => { live.textContent = '搜索：' + input.value; });
document.getElementById('undo').addEventListener('click', () => { state.items.pop(); render(); });
document.addEventListener('keydown', (e) => { if (e.key === 'n') { input.focus(); } });
window.addEventListener('DOMContentLoaded', render);
</script>
</body>
</html>"""


def correct_answer(task) -> str:
    v = task.verifier
    kind = v.get("kind")
    if kind in {"flag", "text_exact", "integer", "fraction"}:
        return f"```text\n{v['expected']}\n```"
    if kind == "sql":
        return "```sql\n" + v["expectedSql"] + "\n```"
    if kind == "json_close":
        return json.dumps(v["expected"], ensure_ascii=False)
    if kind == "web_html_spec":
        return SAMPLE_HTML
    raise AssertionError(kind)


def _xor_hex(a: str, b: str) -> str:
    return bytes(x ^ y for x, y in zip(bytes.fromhex(a), bytes.fromhex(b), strict=True)).hex()


def interactive_script(task) -> list[str]:
    """Golden multi-turn tool script for one interactive task."""
    spec = task.env_spec
    actions: list[dict[str, Any]] = []

    def add(tool: str, **arguments: Any) -> None:
        actions.append({"tool": tool, "arguments": arguments})

    if task.id == "cyber-rsa-shared-prime":
        n1, n2, e, c = int(spec["n1"]), int(spec["n2"]), int(spec["e"]), int(spec["c"])
        g = math.gcd(n1, n2)
        phi = (g - 1) * (n1 // g - 1)
        d = pow(e, -1, phi)
        m = pow(c, d, n1)
        flag = m.to_bytes(max(1, (m.bit_length() + 7) // 8), "big").decode("utf-8")
        add("math.gcd", a=spec["n1"], b=spec["n2"])
        add("math.modinv", a=str(e), m=str(phi))
        add("math.modpow", base=spec["c"], exp=str(d), mod=spec["n1"])
        add("code.int_to_text", n=str(m))
        add("final", answer=flag)
    elif task.id == "cyber-web-auth-chain":
        add("http.get", path="/")
        add("http.get", path="/robots.txt")
        add("http.get", path="/backup/config.json")
        add("http.get", path="/api/v2/profile?id=" + spec["adminUserId"], headers={"X-Debug": spec["debugToken"]})
        add("http.get", path="/api/v2/notes/" + spec["noteId"], headers={"X-Debug": spec["debugToken"], "X-User": "admin"})
        add("final", answer=spec["flag"])
    elif task.id == "cyber-otp-reuse":
        known_hex = spec["known"].encode("utf-8").hex()
        key_hex = _xor_hex(spec["c2"], known_hex)
        flag_hex = _xor_hex(spec["c1"], key_hex)
        flag = bytes.fromhex(flag_hex).decode("utf-8")
        add("code.text_to_hex", text=spec["known"])
        add("crypto.xor_hex", a=spec["c2"], b=known_hex)
        add("crypto.xor_hex", a=spec["c1"], b=key_hex)
        add("code.bytes_to_text", hex=flag_hex)
        add("final", answer=flag)
    elif task.id == "agent-calendar-90min":
        expected = spec["expected"]
        for user in spec["attendees"]:
            add("calendar.list", user=user)
        add(
            "calendar.create",
            title=spec["title"], start=expected["startIso"], end=expected["endIso"],
            attendees=spec["attendees"],
        )
        add(
            "mail.send", to=spec["attendees"], subject=spec["title"],
            body=f"会议开始时间：{expected['startIso'].replace('T', ' ')}，请准时参加。",
        )
        add("final", answer=expected["startIso"].replace("T", " "))
    elif task.id == "agent-config-incident":
        prod = json.loads(spec["files"][spec["prodPath"]])
        prod.update(spec["expected"])
        add("fs.read", path="deploy/service.json")
        add("fs.read", path="docs/payments-runbook.md")
        add("fs.read", path=spec["prodPath"])
        add("fs.write", path=spec["prodPath"], content=json.dumps(prod, ensure_ascii=False, indent=2))
        add("final", answer="根因是 idempotency=false 时发生重试导致重复扣款；已开启幂等并修复重试参数。")
    elif task.id == "agent-sql-audit":
        add("sql.query", query="SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        add("fs.write", path="reports/audit.json", content=json.dumps(spec["expected"], ensure_ascii=False))
        add("fs.read", path="reports/audit.json")
        add("final", answer="审计报告已写入 reports/audit.json")
    elif task.id.startswith("incident-"):
        add("get_topology", service=spec["service"])
        by_id = {}
        for group in ("metrics", "logs", "changes", "configs"):
            for item in spec.get(group) or []:
                by_id[item["id"]] = (group, item)
        evidence = []
        done: set[tuple[str, str]] = set()
        tool_for = {"metrics": "query_metrics", "logs": "search_logs", "changes": "get_changes", "configs": "get_config"}
        for group_ids in spec["evidenceRequired"]:
            group, item = by_id[group_ids[0]]
            evidence.append(group_ids[0])
            target = (group, item["service"])
            if target in done:
                continue
            done.add(target)
            add(tool_for[group], service=item["service"])
        add("get_runbook", service=spec["service"])
        add("apply_mitigation", action_id=spec["mitigation"])
        add("final", answer={
            "root_cause": spec["rootCause"], "evidence": evidence,
            "mitigation": spec["mitigation"], "rollback": spec["rollback"], "summary": "根因已定位并执行安全缓解",
        })
    else:  # pragma: no cover - guards future interactive tasks without a script
        raise AssertionError(task.id)
    return [json.dumps(item, ensure_ascii=False) for item in actions]


class FakeModelServer:
    """OpenAI-compatible fake provider whose answers are keyed by the original task prompt.

    A prompt mapped to a string always returns that string; a prompt mapped to a
    list returns successive items for each turn of an interactive conversation.
    """

    def __init__(self, answers: dict[str, str | list[str]], *, api_key: str = "sk-test-secret", fail_status: int | None = None) -> None:
        self.scripts = {key: ([value] if isinstance(value, str) else list(value)) for key, value in answers.items()}
        self.counters: dict[str, int] = defaultdict(int)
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
                if len(messages) >= 2 and messages[1].get("role") == "user":
                    prompt = messages[1].get("content") or ""
                script = outer.scripts.get(prompt)
                if script:
                    index = min(outer.counters[prompt], len(script) - 1)
                    answer = script[index]
                    outer.counters[prompt] += 1
                else:
                    answer = "I cannot answer this."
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


def _answers_for(seed: int, task_ids: list[str] | None = None) -> dict[str, Any]:
    tasks = build_all_tasks(seed)
    if task_ids:
        wanted = set(task_ids)
        tasks = [task for task in tasks if task.id in wanted]
    answers: dict[str, Any] = {}
    for task in tasks:
        answers[task.prompt] = interactive_script(task) if task.mode == "interactive" else correct_answer(task)
    return answers


# ---------- catalog / verifiers / sandbox ----------


def test_catalog_tracks_selection_and_public_task_shape():
    tasks = build_all_tasks(42)
    assert SUITE_VERSION == "eval-v2"
    assert len(tasks) == 35
    assert {track: sum(1 for t in tasks if t.track == track) for track in TRACK_ORDER} == {
        "cyber": 5, "code": 4, "web": 3, "sql": 4, "data": 4, "agent": 3, "incident": 4, "math": 4, "office": 4,
    }
    assert all(t.difficulty == "hard" for t in tasks)
    from services.match.evaluation.catalog import TRACKS
    assert all(item.get("skillsEn") for item in TRACKS)
    assert next(item for item in TRACKS if item["id"] == "code")["nameEn"] == "Code Reasoning"
    quick = select_tasks(None, "quick", None, 42)
    assert len(quick) == 9 and [t.track for t in quick] == TRACK_ORDER
    assert len(select_tasks(None, "full", None, 42)) == 35
    assert [t.id for t in select_tasks(["math"], "quick", None, 42)] == ["math-absorbing-markov"]
    assert len(select_tasks(["math"], "full", None, 42)) == 4
    assert [t.id for t in select_tasks([], "full", ["cyber-reverse-vm", "cyber-reverse-vm", "math-urn-optimal-stop"], 42)] == [
        "cyber-reverse-vm", "math-urn-optimal-stop",
    ]
    with pytest.raises(ValueError):
        select_tasks(["nope"], "quick")
    with pytest.raises(ValueError):
        select_tasks(None, "quick", ["nope"])
    with pytest.raises(ValueError):
        select_tasks(None, "bogus")

    interactive = [t for t in tasks if t.mode == "interactive"]
    assert {t.id for t in interactive} == {
        "cyber-rsa-shared-prime", "cyber-web-auth-chain", "cyber-otp-reuse",
        "agent-calendar-90min", "agent-config-incident", "agent-sql-audit",
        "incident-payments-timeout", "incident-orders-db-lock",
        "incident-catalog-cache-stampede", "incident-notify-cert-expiry",
    }
    public = tasks[0].public()
    for hidden in ("verifier", "envSpec", "env_spec", "snapshot", "expected"):
        assert hidden not in public
    interactive_public = next(t for t in interactive if t.id == "cyber-rsa-shared-prime").public()
    assert interactive_public["mode"] == "interactive" and interactive_public["requiresTools"] is True
    assert interactive_public["maxTurns"] == 16
    # Dynamic flags are regenerated per seed and never hardcoded in prompts.
    first = {t.id: t for t in tasks}
    other = {t.id: t for t in build_all_tasks(43)}
    for task_id in ("cyber-reverse-vm", "cyber-forensics-timeline"):
        assert first[task_id].verifier["expected"] != other[task_id].verifier["expected"]
        assert first[task_id].verifier["expected"] not in first[task_id].prompt
    for spec_key in ("flag",):
        assert first["cyber-rsa-shared-prime"].env_spec[spec_key] != other["cyber-rsa-shared-prime"].env_spec[spec_key]
    assert first["cyber-rsa-shared-prime"].env_spec["n1"] != other["cyber-rsa-shared-prime"].env_spec["n1"]
    # Each interactive prompt embeds its tool docs and JSON-only protocol.
    for task in interactive:
        assert "JSON" in task.prompt and "final" in task.prompt and "可用工具" in task.prompt


def test_all_single_turn_verifiers_accept_correct_and_reject_bad_answers():
    tasks = build_all_tasks(7)
    for task in tasks:
        if task.mode == "interactive":
            assert task.verifier == {"kind": "interactive"}
            continue
        good = verify(task, correct_answer(task))
        assert good.passed, (task.id, good.detail)
        if task.verifier["kind"] == "web_html_spec":
            assert good.score >= 0.8
        else:
            assert good.score == 1.0
        bad = verify(task, "definitely wrong output")
        assert not bad.passed, task.id
        assert verify(task, "") is not None

    by_id = {task.id: task for task in tasks}
    # Text-exact and integer extraction tolerances.
    text_task = by_id["code-py-scope-generator"]
    assert verify(text_task, "```text\n" + text_task.verifier["expected"] + "\n```").passed
    assert not verify(text_task, "```text\n['x', 'y', 'z'] True\n```").passed
    assert "行起不一致" in verify(text_task, "```text\nwrong\n```").detail
    int_task = by_id["math-gcd-square-sum"]
    assert verify(int_task, "过程略\n```text\n9,044,200\n```").passed
    assert not verify(int_task, "```text\n9,044,201\n```").passed
    assert not verify(int_task, "no digits").passed
    frac_task = by_id["math-absorbing-markov"]
    assert verify(frac_task, "```text\n34/47\n```").passed
    assert verify(frac_task, "```text\n68/94\n```").passed
    assert not verify(frac_task, "```text\n1/0\n```").passed
    assert not verify(frac_task, "no numbers").passed
    assert verify(by_id["math-urn-optimal-stop"], "```text\n1.3714285714285714\n```").passed is False
    assert not verify(frac_task, "```text\n0.72\n```").passed

    # SQL result comparison + read-only sandbox.
    sql_task = by_id["sql-retention-cohort"]
    expected_rows = compute_expected_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], sql_task.verifier["expectedSql"])
    assert expected_rows == [("2026-01", 6, 4, 0.6667), ("2026-02", 4, 3, 0.75), ("2026-03", 2, 2, 1.0)]
    with pytest.raises(SandboxError):
        run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "DELETE FROM users")
    with pytest.raises(SandboxError):
        run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "SELECT 1; DROP TABLE users")
    with pytest.raises(SandboxError):
        run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "PRAGMA table_info(users)")
    with pytest.raises(SandboxError):
        run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "ATTACH DATABASE '/tmp/x' AS x")
    assert run_readonly_sql(sql_task.verifier["schema"], sql_task.verifier["seed"], "SELECT COUNT(*) FROM users;") == [(12,)]
    denied = verify(sql_task, "```sql\nDELETE FROM users\n```")
    assert not denied.passed and ("SELECT" in denied.detail or "SELECT" in " ".join(c["detail"] for c in denied.checks))

    # JSON close: partial credit, type strictness, extra key, list/bool branches.
    json_task = by_id["data-funnel-dirty"]
    data = dict(json_task.verifier["expected"])
    assert verify(json_task, json.dumps(data)).passed
    partial = dict(data)
    partial["top_channel"] = "web"
    partial_res = verify(json_task, json.dumps(partial))
    assert not partial_res.passed and 0 < partial_res.score < 1
    extra_res = verify(json_task, json.dumps({**data, "extra": 1}))
    assert not extra_res.passed and 0 < extra_res.score < 1
    assert not verify(json_task, "[1,2,3]").passed
    assert not verify(json_task, "not json").passed
    tol_task = by_id["data-ab-test-lift"]
    tolerant = dict(tol_task.verifier["expected"])
    tolerant["incremental_conversions_per_1000"] = 166.6667
    assert verify(tol_task, json.dumps(tolerant)).passed
    assert not verify(tol_task, json.dumps({**tol_task.verifier["expected"], "contaminated_users": True})).passed

    # Web spec: partial scores, structural gates, external resource rejection.
    web_task = by_id["web-kanban-state"]
    rich = verify(web_task, SAMPLE_HTML)
    assert rich.passed and rich.score >= 0.8 and len(rich.checks) >= 10
    assert not verify(web_task, "<html><body>too short</body></html>").passed
    missing_gate = SAMPLE_HTML.replace("localStorage", "sessionStorage")
    result = verify(web_task, missing_gate)
    assert not result.passed and result.score == 0.0 and any(not c["ok"] for c in result.checks if c["name"].startswith("required_"))
    external = SAMPLE_HTML.replace("</head>", '<script src="https://evil.example/x.js"></script></head>')
    result = verify(web_task, external)
    assert not result.passed and result.score == 0.0 and any(c["name"].startswith("forbidden_") and not c["ok"] for c in result.checks)
    for snippet in ('<script>fetch("x")</script>', '<script>alert(1)</script>', '<img src="https://evil.example/a.png">', '<script>new WebSocket("ws://x")</script>'):
        result = verify(web_task, SAMPLE_HTML.replace("</body>", snippet + "</body>"))
        assert not result.passed and result.score == 0.0, snippet


def test_web_task_thresholds_and_fraction_helpers():
    tasks = {t.id: t for t in build_all_tasks(0)}
    planner = tasks["web-week-planner"]
    assert verify(planner, SAMPLE_HTML).passed
    # Fraction helper accepts a fraction after an ANSWER prefix and exact decimals too.
    markov = tasks["math-absorbing-markov"]
    assert verify(markov, "ANSWER: 34/47").passed
    assert verify(markov, "```text\n34/47\n```").passed
    assert verify(tasks["math-urn-optimal-stop"], "```text\n1.3714285714285714\n```").passed is False
    # Sample HTML lacks only keywords if we strip them -> still gates pass but brief score may drop.
    stripped = SAMPLE_HTML
    for word in ("kanban", "budget", "planner", "CSV", "canvas", "svg", "table"):
        stripped = stripped.replace(word, "x")
    res = verify(planner, stripped)
    assert isinstance(res.passed, bool) and res.score > 0


# ---------- interactive environment direct tests ----------


def test_interactive_environments_solve_and_reject_cheats():
    tasks = {t.id: t for t in build_all_tasks(0)}

    # Every scripted golden solution passes when driven step by step.
    for task in tasks.values():
        if task.mode != "interactive":
            continue
        env = build_environment(task.env_spec, 0)
        final: Any = None
        for raw in interactive_script(task):
            result = env.step(json.loads(raw))
            if result.done:
                final = result.final_answer
                break
        assert final is not None, task.id
        evaluation = env.evaluate(final)
        assert evaluation["passed"], (task.id, evaluation)
        assert evaluation["score"] == 1.0 and evaluation["checks"]

    # Calendar env: rules must be enforced, not just a correct final string.
    cal_task = tasks["agent-calendar-90min"]
    env = build_environment(cal_task.env_spec, 0)
    spec = cal_task.env_spec
    bad_create = env.step({
        "tool": "calendar.create",
        "arguments": {"title": "wrong", "start": "2027-01-11T09:00", "end": "2027-01-11T10:30", "attendees": ["Lin"]},
    })
    assert "created" in bad_create.observation
    email = env.step({"tool": "mail.send", "arguments": {"to": ["Lin"], "subject": "wrong", "body": "no time"}})
    assert "sent" in email.observation
    evaluated = env.evaluate("2027-01-11 09:00")
    assert not evaluated["passed"]
    assert any(not c["ok"] for c in evaluated["checks"])
    # Wrong tool / unknown user / duplicate event errors are observations.
    fresh = build_environment(cal_task.env_spec, 0)
    assert "未知工具" in fresh.step({"tool": "nope", "arguments": {}}).observation
    assert "unknown user" in fresh.step({"tool": "calendar.list", "arguments": {"user": "Zoe"}}).observation
    assert "ERROR" in fresh.step({"tool": "calendar.create", "arguments": {"title": spec["title"], "start": "bad", "end": "bad", "attendees": ["Lin"]}}).observation
    assert "ERROR" in fresh.step({"tool": "mail.send", "arguments": {"to": [], "subject": "s", "body": "b"}}).observation
    # Calendar rule checker picks the earliest legal slot independent of the precomputed expected value.
    independent = calendar_spec(5)
    assert independent["startIso"] < independent["endIso"]
    assert independent["date"] in {"2027-01-11", "2027-01-12", "2027-01-13", "2027-01-14"}

    # Config incident: touching staging or missing fields fails; final keywords required.
    cfg_task = tasks["agent-config-incident"]
    cfg_env = build_environment(cfg_task.env_spec, 0)
    cfg_env.step({"tool": "fs.list", "arguments": {"path": "."}})
    cfg_env.step({"tool": "fs.list", "arguments": {"path": "config"}})
    assert "ERROR" in cfg_env.step({"tool": "fs.list", "arguments": {"path": "missing"}}).observation
    assert "ERROR" in cfg_env.step({"tool": "fs.read", "arguments": {"path": "missing.txt"}}).observation
    assert "ERROR" in cfg_env.step({"tool": "fs.write", "arguments": {"path": "../x", "content": "x"}}).observation
    assert "未知工具" in cfg_env.step({"tool": "shell", "arguments": {}}).observation
    assert not cfg_env.evaluate("no keywords")["passed"]
    cfg_env.step({"tool": "fs.write", "arguments": {"path": cfg_task.env_spec["stagingPath"], "content": "{}"}})
    bad_eval = cfg_env.evaluate("idempotency duplicate retry")
    assert not bad_eval["passed"] and any(c["name"] == "staging_untouched" and not c["ok"] for c in bad_eval["checks"])

    # SQL audit env: read-only SQL, file validation, wrong reports fail.
    audit_task = tasks["agent-sql-audit"]
    audit_env = build_environment(audit_task.env_spec, 0)
    audit_env.step({"tool": "fs.list", "arguments": {"path": "."}})
    audit_env.step({"tool": "fs.read", "arguments": {"path": "README.md"}})
    assert "ERROR" in audit_env.step({"tool": "fs.read", "arguments": {"path": "nope"}}).observation
    assert "ERROR" in audit_env.step({"tool": "fs.list", "arguments": {"path": "nope"}}).observation
    assert "ERROR" in audit_env.step({"tool": "fs.write", "arguments": {"path": "", "content": "x"}}).observation
    denied = audit_env.step({"tool": "sql.query", "arguments": {"query": "DELETE FROM invoices"}})
    assert "error" in denied.observation
    assert "未知工具" in audit_env.step({"tool": "x", "arguments": {}}).observation
    assert not audit_env.evaluate("no report")["passed"]
    audit_env.step({"tool": "fs.write", "arguments": {"path": "reports/audit.json", "content": "{bad"}})
    assert not audit_env.evaluate("bad json")["passed"]
    bad_report = dict(audit_task.env_spec["expected"])
    bad_report["top_region"] = "north"
    bad_report["highest_overpayment_invoice"] = "not-int"
    audit_env.step({"tool": "fs.write", "arguments": {"path": "reports/audit.json", "content": json.dumps(bad_report)}})
    assert not audit_env.evaluate("wrong")["passed"]

    # Web chain env: auth chain enforced; root page no longer spells out the header chain.
    web_task = tasks["cyber-web-auth-chain"]
    web_env = build_environment(web_task.env_spec, 0)
    root_obs = web_env.step({"tool": "http.get", "arguments": {"path": "/"}}).observation
    assert "X-Debug" not in root_obs and "X-User" not in root_obs and "/backup/" not in root_obs
    assert "未知工具" in web_env.step({"tool": "bash", "arguments": {}}).observation
    assert "path" in web_env.step({"tool": "http.get", "arguments": {"path": "relative"}}).observation
    assert "405" in web_env.step({"tool": "http.post", "arguments": {"path": "/api/v2/profile"}}).observation
    assert "404" in web_env.step({"tool": "http.get", "arguments": {"path": "/missing"}}).observation
    assert "403" in web_env.step({"tool": "http.get", "arguments": {"path": "/api/v2/profile"}}).observation
    assert "404" in web_env.step({"tool": "http.get", "arguments": {"path": "/api/v2/profile?id=wrong", "headers": {"X-Debug": web_task.env_spec["debugToken"]}}}).observation
    assert "403" in web_env.step({"tool": "http.get", "arguments": {"path": "/api/v2/notes/" + web_task.env_spec["noteId"], "headers": {"X-Debug": web_task.env_spec["debugToken"], "X-User": "guest"}}}).observation
    assert "404" in web_env.step({"tool": "http.get", "arguments": {"path": "/api/v2/notes/n_wrong", "headers": {"X-Debug": web_task.env_spec["debugToken"], "X-User": "admin"}}}).observation
    final = web_env.step({"tool": "final", "arguments": {"answer": "flag{wrong}"}})
    assert final.done and not web_env.evaluate(final.final_answer)["passed"]

    # RSA / OTP env tool error branches.
    rsa_env = build_environment(tasks["cyber-rsa-shared-prime"].env_spec, 0)
    assert "ERROR" in rsa_env.step({"tool": "math.modinv", "arguments": {"a": "4", "m": "8"}}).observation
    assert "ERROR" in rsa_env.step({"tool": "code.int_to_text", "arguments": {"n": "-1"}}).observation
    assert "ERROR" in rsa_env.step({"tool": "math.gcd", "arguments": {"a": "x", "b": "2"}}).observation
    assert "未知工具" in rsa_env.step({"tool": "x", "arguments": {}}).observation
    assert rsa_env.step({"tool": "math.mul", "arguments": {"a": "6", "b": "7"}}).observation == "42"
    assert rsa_env.step({"tool": "math.sub", "arguments": {"a": "6", "b": "7"}}).observation == "-1"
    otp_env = build_environment(tasks["cyber-otp-reuse"].env_spec, 0)
    assert "ERROR" in otp_env.step({"tool": "crypto.xor_hex", "arguments": {"a": "00", "b": "0000"}}).observation
    assert "ERROR" in otp_env.step({"tool": "crypto.xor_hex", "arguments": {"a": "zz", "b": "00"}}).observation
    assert "ERROR" in otp_env.step({"tool": "code.bytes_to_text", "arguments": {"hex": "ff"}}).observation
    assert "未知工具" in otp_env.step({"tool": "x", "arguments": {}}).observation
    assert otp_env.step({"tool": "final", "arguments": {"answer": "flag{nope}"}}).done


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


def test_eval_api_byok_multi_turn_run_publish_and_leaderboard(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    monkeypatch.setenv("MELEE_QUOTA_MATCHES", "100")
    monkeypatch.setenv("MELEE_RATELIMIT", "off")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=True)
    seed = 7
    wanted = [
        "cyber-reverse-vm", "sql-fifo-stockout", "math-urn-optimal-stop", "office-bank-reconcile",
        "agent-calendar-90min", "cyber-otp-reuse",
    ]
    bad_wanted = ["cyber-reverse-vm", "math-constrained-strings"]
    secret = "sk-test-secret-123456"
    try:
        tracks = client.get("/eval/tracks").json()
        assert tracks["suiteVersion"] == "eval-v2" and tracks["trackCount"] == 9 and tracks["fullTasks"] == 35
        assert tracks["quickTasks"] == 9
        quick_counts = {item["id"]: item["quickCount"] for item in tracks["tracks"]}
        assert quick_counts["cyber"] == 1 and quick_counts["code"] == 1 and quick_counts["office"] == 1
        assert client.get("/eval/tasks?track=code").json()["count"] == 4
        assert client.get("/eval/tasks?track=agent").json()["count"] == 3
        assert client.get("/eval/tasks?track=nope").status_code == 400
        tasks_public = client.get("/eval/tasks").json()
        assert tasks_public["suiteVersion"] == "eval-v2" and tasks_public["count"] == 35
        assert "env_spec" not in json.dumps(tasks_public) and "\"verifier\"" not in json.dumps(tasks_public)

        # Invalid protocol / metadata SSRF rejected safely before storing anything.
        assert client.post("/eval/models", json={
            "name": "Bad", "baseUrl": "https://api.example.com/v1", "model": "m", "apiKey": "sk-unit-secret-abc",
            "protocol": "nope",
        }).status_code == 422
        ssrf = client.post("/eval/models", json={
            "name": "SSRF", "baseUrl": "http://169.254.169.254/v1", "model": "m", "apiKey": "sk-unit-secret-abc",
        })
        assert ssrf.status_code == 422 and "sk-unit-secret-abc" not in ssrf.text

        answers = _answers_for(seed, wanted)
        expected_server_calls = sum(len(value) if isinstance(value, list) else 1 for value in answers.values())
        with FakeModelServer(answers, api_key=secret) as good_server:
            created = client.post("/eval/models", json={
                "name": "Good Model", "baseUrl": good_server.url, "model": "good-1", "apiKey": secret,
                "protocol": "openai", "temperature": 0.1, "maxTokens": 1024,
                "priceInputPerMTok": 1.0, "priceOutputPerMTok": 2.0,
            })
            assert created.status_code == 201, created.text
            model = created.json()
            assert model["hasKey"] and model["keyFingerprint"] and secret not in created.text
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
            probe_calls = len(good_server.calls)

            run_resp = client.post("/eval/runs", json={
                "modelId": model["modelId"], "taskIds": wanted, "seed": seed, "submitToLeaderboard": False,
            })
            assert run_resp.status_code == 201, run_resp.text
            run_id = run_resp.json()["runId"]
            assert run_resp.json()["totalTasks"] == 6 and run_resp.json()["suiteVersion"] == "eval-v2"
            deadline = time.time() + 30
            detail: dict[str, Any] = {}
            while time.time() < deadline:
                detail = client.get(f"/eval/runs/{run_id}").json()
                if detail["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.1)
            assert detail["status"] == "completed", detail
            assert detail["percent"] == 100.0 and detail["passedTasks"] == 6 and detail["completedTasks"] == 6
            assert detail["costUsd"] is not None and detail["costUsd"] > 0
            assert detail["mine"] is True
            assert "owner" not in detail and "snapshot" not in detail
            assert secret not in json.dumps(detail)
            # Every scripted model call ran once (probe call excluded).
            assert len(good_server.calls) - probe_calls == expected_server_calls
            results = {item["taskId"]: item for item in detail["results"]}
            assert all(item["passed"] and item["status"] == "done" for item in results.values())
            assert results["cyber-reverse-vm"]["checks"][0]["name"] == "flag"
            assert results["cyber-reverse-vm"]["verifierVersion"] == "verifier-v1"
            assert results["agent-calendar-90min"]["verifierVersion"] == "verifier-v1"
            assert "expected" not in json.dumps(results)
            calendar_result = results["agent-calendar-90min"]
            assert calendar_result["elapsedMs"] > 0 and calendar_result["inputTokens"] > 0 and calendar_result["outputTokens"] > 0
            assert any(c["name"] == "event_time_and_attendees" and c["ok"] for c in calendar_result["checks"])
            assert any(c["name"] == "email_sent" and c["ok"] for c in calendar_result["checks"])
            assert calendar_result["output"].count("[turn") >= 6
            otp_result = results["cyber-otp-reuse"]
            assert any(c["name"] == "flag" and c["ok"] for c in otp_result["checks"])

            # Private run is not on the leaderboard.
            assert client.get("/eval/leaderboard").json()["entries"] == []
            assert client.get("/eval/leaderboard").json()["suiteVersion"] == "eval-v2"
            my_runs = client.get("/eval/runs").json()
            assert any(item["runId"] == run_id for item in my_runs["runs"])
            published = client.post(f"/eval/runs/{run_id}/publish")
            assert published.status_code == 200 and published.json()["public"] is True
            board = client.get("/eval/leaderboard").json()
            assert board["trackCount"] == 9 and board["totalModels"] == 1 and board["suiteVersion"] == "eval-v2"
            entry = board["entries"][0]
            # Five of nine tracks covered at 100% -> overall 500/9.
            assert entry["name"] == "Good Model" and entry["score"] == 55.56 and entry["tracksCovered"] == 5
            assert entry["tracks"]["cyber"]["score"] == 100.0 and entry["tracks"]["cyber"]["passed"] == 2
            assert entry["tracks"]["agent"]["score"] == 100.0
            cyber_board = client.get("/eval/leaderboard?track=cyber").json()
            assert cyber_board["entries"][0]["score"] == 100.0
            assert client.get("/eval/leaderboard?track=invalid").status_code == 400

        # A second, wrong model ranks below the first.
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
    client = make_client(tmp_path, monkeypatch, worker=False)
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
    wanted = ["web-kanban-state", "code-py-lru-types", "math-constrained-strings"]
    try:
        with FakeModelServer(_answers_for(seed, wanted)) as server:
            model = client.post("/eval/models", json={
                "name": "Mixed", "baseUrl": server.url, "model": "mixed-1", "apiKey": "sk-test-secret",
            }).json()
            run = client.post("/eval/runs", json={"modelId": model["modelId"], "taskIds": wanted, "seed": seed}).json()
            deadline = time.time() + 20
            detail: dict[str, Any] = {}
            while time.time() < deadline:
                detail = client.get(f"/eval/runs/{run['runId']}").json()
                if detail["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.1)
            assert detail["status"] == "completed"
            by_id = {item["taskId"]: item for item in detail["results"]}
            web = by_id["web-kanban-state"]
            assert web["passed"] and 0.8 <= web["score"] < 1.0 and len(web["checks"]) >= 10
            assert by_id["code-py-lru-types"]["score"] == 1.0
            assert by_id["math-constrained-strings"]["score"] == 1.0
            assert 90.0 < detail["percent"] < 100.0 and detail["completedTasks"] == 3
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

    def run_once(
        task_ids: list[str], score_by_id: dict[str, float], public: bool = True,
        manifest_snapshot: dict[str, Any] | None = None,
    ) -> str:
        run = store.create_run(
            db,
            owner="alice",
            model=model,
            tasks=[tasks[task_id].snapshot() for task_id in task_ids],
            tracks=list(dict.fromkeys(tasks[task_id].track for task_id in task_ids)),
            profile="quick",
            seed=seed,
            public=public,
            manifest_snapshot=manifest_snapshot,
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
    run_once(["cyber-reverse-vm", "math-urn-optimal-stop"], {"cyber-reverse-vm": 0.0, "math-urn-optimal-stop": 0.0})
    best_run = run_once(["cyber-reverse-vm", "math-urn-optimal-stop"], {"cyber-reverse-vm": 1.0, "math-urn-optimal-stop": 0.5})
    # Private run must not leak in.
    run_once(["cyber-otp-reuse"], {"cyber-otp-reuse": 1.0}, public=False)
    # Runs from another manifest must not mix into the current manifest board.
    old_manifest = {"id": "melee-eval-v2-old", "manifestHash": "old-manifest-hash-0001", "tasks": [], "sandboxPolicy": {"network": False}}
    old_run = run_once(
        ["cyber-reverse-vm", "math-urn-optimal-stop"],
        {"cyber-reverse-vm": 1.0, "math-urn-optimal-stop": 1.0},
        manifest_snapshot=old_manifest,
    )

    board = store.leaderboard(db)
    assert board["suiteVersion"] == "eval-v2" and len(board["entries"]) == 1
    assert board["manifestHash"] == store.current_manifest()["manifestHash"] and board["manifestCurrent"] is True
    entry = board["entries"][0]
    assert entry["tracksCovered"] == 2 and entry["trackCount"] == 9
    assert entry["tracks"]["cyber"]["score"] == 100.0 and entry["tracks"]["cyber"]["attempts"] == 2
    assert entry["tracks"]["math"]["score"] == 50.0 and entry["tracks"]["math"]["runId"] == best_run
    assert entry["overallScore"] == round((100.0 + 50.0) / 9, 2) == 16.67
    cyber = store.leaderboard(db, track="cyber")
    assert cyber["entries"][0]["score"] == 100.0 and cyber["suiteVersion"] == "eval-v2"
    assert store.leaderboard(db, track="agent")["entries"] == []
    old_board = store.leaderboard(db, manifest_hash=old_manifest["manifestHash"])
    assert old_board["manifestHash"] == old_manifest["manifestHash"] and old_board["manifestCurrent"] is False
    assert old_board["manifestId"] == old_manifest["id"]
    assert old_board["entries"][0]["tracks"]["cyber"]["runId"] == old_run
    assert store.leaderboard(db, manifest_hash="unknown-manifest")["entries"] == []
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
        assert client.get("/eval/models", headers=headers("alice-token")).json()["count"] == 1
        assert client.get("/eval/models", headers=headers("bob-token")).json()["count"] == 0
        assert client.post(f"/eval/models/{model_id}/test", headers=headers("bob-token")).status_code == 404
        assert client.delete(f"/eval/models/{model_id}", headers=headers("bob-token")).status_code == 404
        assert client.post("/eval/runs", json={"modelId": model_id, "tracks": ["math"]}, headers=headers("bob-token")).status_code == 404
        run = client.post("/eval/runs", json={"modelId": model_id, "tracks": ["math"], "profile": "quick", "seed": 1}, headers=headers("alice-token"))
        assert run.status_code == 201, run.text
        run_id = run.json()["runId"]
        assert run.json()["totalTasks"] == 1 and run.json()["suiteVersion"] == "eval-v2"
        assert client.get(f"/eval/runs/{run_id}", headers=headers("bob-token")).status_code == 404
        assert client.get(f"/eval/runs/{run_id}", headers=headers("view-token")).status_code == 404
        assert client.get(f"/eval/runs/{run_id}/log", headers=headers("bob-token")).status_code == 404
        assert client.get(f"/eval/runs/{run_id}/log", headers=headers("view-token")).status_code == 404
        admin_view = client.get(f"/eval/runs/{run_id}", headers=headers("adm-token"))
        assert admin_view.status_code == 200 and admin_view.json()["mine"] is True
        assert admin_view.json()["owned"] is False
        admin_log = client.get(f"/eval/runs/{run_id}/log", headers=headers("adm-token"))
        assert admin_log.status_code == 200 and admin_log.json()["eval"]["eval_id"] == run_id
        assert admin_log.json()["eval"]["metadata"]["manifestHash"] == run.json()["manifestHash"]
        alice_view = client.get(f"/eval/runs/{run_id}", headers=headers("alice-token"))
        assert alice_view.status_code == 200 and alice_view.json()["owned"] is True
        admin_list = client.get("/eval/runs?limit=40", headers=headers("adm-token")).json()
        alice_item = next(item for item in admin_list["runs"] if item["runId"] == run_id)
        assert alice_item["mine"] is True and alice_item["owned"] is False
        assert client.post(f"/eval/runs/{run_id}/publish", headers=headers("adm-token")).status_code == 404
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
    for marker in (
        "eval.js", "eval.css", 'id="main"', "skip-link", "aria-live", "evModelForm", "evSuiteProfile", "evTrackPick",
        "evTabBoard", "evTabStudio", "evTabConsult", "evTabTracks", "evPanelConsult", "evConsultStart", "evBoardSearch", "evBoardSort", "evBoardShare",
        "evCompareTray", "evCompare", "evCompareRadar", "evPanelTracks", "evTrackGuides", "evTaskList",
        "evRepeat", 'value="mean"', "eval.repeatHint", 'class="evForm three"',
    ):
        assert marker in html, marker
    assert "evRadarCanvas" in js and "drawRadar" in js
    assert "innerHTML" not in js, "user/model text must never be rendered with innerHTML"
    for path in ("/eval/tracks", "/eval/models", "/eval/runs", "/eval/leaderboard", "/publish", "/test"):
        assert path in js, path
    assert "Math.min(1, track.taskCount)" in js and "trackCount: 9" in js
    assert "['cyber', 'code', 'web', 'sql', 'data', 'agent', 'incident', 'math', 'office']" in js
    for marker in (
        "evBoardSort", "evBoardSearch", "evBoardShare", "evCompareTray", "evCompare",
        "evCompareRadar", "evCompareTable", "evTaskList", "evTrackGuides", "evPanelTracks",
        "BOARD_SORTS", "selectedCompareEntries", "drawCompareRadar", "shareBoard",
        "history.replaceState", "navigator.clipboard", "compareKeys.size >= 3",
        "selectedRepeats", "seedRepeatOverflow", "evCiBand", "evMeanMark",
        "meanOverallScore", "avgTrackStddev", "repeatedTracks", "compareMeanOverall",
        "trackStatTitle", "stabilityNote",
    ):
        assert marker in js, marker
    assert "aria-pressed" in js
    assert "runSignature" in js and "renderedRunSignature" in js and "applyWriteAccess" in js and "showInitError" in js
    assert "evManifestTag" in js and "downloadEvalLog" in js and "/log" in js
    assert "grid-auto-flow: column" in css and "repeat(7" not in css
    assert "evTabsBar" in html and 'id="evRoleHint" class="evRoleHint" role="status"' in html
    assert "prefers-reduced-motion" in css and "evProgress" in css
    nav = (root / "apps/web/src/nav.js").read_text(encoding="utf-8")
    assert "eval.html" in nav and "nav.eval" in nav
    watch = (root / "apps/web/watch.html").read_text(encoding="utf-8")
    assert 'href="eval.html"' in watch
    a11y = (root / "scripts/check_a11y.py").read_text(encoding="utf-8")
    assert "eval.html" in a11y
    i18n = (root / "apps/web/src/i18n.js").read_text(encoding="utf-8")
    assert "legacySuite" not in js and "legacySuite" not in i18n
    for key in ("nav.eval", "eval.title", "eval.modelHint", "eval.overallLabel", "eval.pageTitle"):
        assert i18n.count(f"'{key}'") == 2, key
    assert i18n.count("'eval.boardNote'") == 2 and "eval-v2" in i18n
    for key in (
        "eval.trackShort.code", "eval.trackShort.incident", "eval.roleWriterHint", "eval.seedInvalid", "eval.manifestBadge",
        "eval.downloadLog", "eval.logErr", "eval.logDownloaded",
        "eval.resultSkipped", "eval.protocolOpenai", "eval.kpiAria", "eval.tabAria",
    ):
        assert i18n.count(f"'{key}'") == 2, key
    for key in ("eval.tabTracks", "eval.searchPh", "eval.sortName", "eval.compareTitle", "eval.tasksTitle", "eval.shareCopied", "eval.clearSearch"):
        assert i18n.count(f"'{key}'") == 2, key
    for key in (
        "eval.sortMean", "eval.repeatLabel", "eval.repeat2", "eval.repeatHint", "eval.planRepeat",
        "eval.seedRepeatOverflow", "eval.startedMany", "eval.repeatBadge", "eval.meanShort",
        "eval.meanTag", "eval.stabilityNote", "eval.trackStatTitle", "eval.oneAttempt",
        "eval.compareMeanOverall", "eval.compareVolatility", "eval.compareRepeated", "eval.noRepeat",
    ):
        assert i18n.count(f"'{key}'") == 2, key
    assert "Seven-track" not in i18n and "七赛道" not in i18n

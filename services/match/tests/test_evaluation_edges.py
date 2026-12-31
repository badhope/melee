"""Edge-branch coverage for the hard evaluation platform: protocol failures,
sandbox limits, new verifier helpers, multi-turn environments, runner
recovery and store corruption."""
from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

from services.match.evaluation import runner, store
from services.match.evaluation.catalog import build_all_tasks, select_tasks
from services.match.evaluation.client import (
    CompletionResult,
    EvalModelConfig,
    EvalModelError,
    _extract,
    _request_spec,
    complete,
    redact_text,
)
from services.match.evaluation.environments import (
    _next_prime,
    _overlap,
    build_environment,
    derive_token,
    tool_docs_for,
    xor_bytes,
)
from services.match.evaluation.sandbox import SandboxError, rows_equal, run_readonly_sql, run_readonly_sql_table
from services.match.evaluation.verifiers import (
    _close_compare,
    _normalize_json,
    _parse_number,
    _scan_json,
    extract_answer_text,
    extract_code_block,
    extract_html,
    extract_json,
    extract_sql,
    verify,
)
from services.match.model_wire import as_int, content_text
from services.match.secrets import cipher_from_env, fingerprint, generate_key
from services.match.settings import reset_settings
from services.match.tests.support import make_client
from services.match.tests.test_evaluation import SAMPLE_HTML, correct_answer, interactive_script
from services.match.worker import stop_inline_worker


class ProtocolServer:
    def __init__(self) -> None:
        self.flaky_calls = 0
        self.secret = "sk-secret-edge-987"

        class Handler(BaseHTTPRequestHandler):
            def do_POST(inner):  # noqa: N802
                length = int(inner.headers.get("content-length") or 0)
                body = json.loads(inner.rfile.read(length) or b"{}")
                model = str(body.get("model") or "")
                text = "ok"
                if model == "badjson":
                    raw = b"not-json"
                elif model == "empty":
                    raw = json.dumps({"choices": [{"message": {"content": ""}}]}).encode()
                elif model == "nochoices":
                    raw = json.dumps({"choices": []}).encode()
                elif model == "fail400":
                    inner.send_response(400)
                    inner.end_headers()
                    inner.wfile.write(f"bad request secret={outer_secret}".encode())
                    return
                elif model == "flaky":
                    self_server.flaky_calls += 1
                    if self_server.flaky_calls == 1:
                        inner.send_response(503)
                        inner.end_headers()
                        inner.wfile.write(b"busy")
                        return
                    raw = json.dumps({"choices": [{"message": {"content": "retried ok"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 2}}).encode()
                elif inner.path.endswith("/messages"):
                    raw = json.dumps({"content": [{"type": "text", "text": "anthropic ok"}], "usage": {"input_tokens": 2, "output_tokens": 3}}).encode()
                elif ":generateContent" in inner.path:
                    raw = json.dumps({"candidates": [{"content": {"parts": [{"text": "gemini ok"}]}}], "usageMetadata": {"promptTokenCount": 2, "candidatesTokenCount": 4}}).encode()
                elif model == "listcontent":
                    raw = json.dumps({"choices": [{"message": {"content": [{"text": "part1"}, "part2"]}}]}).encode()
                else:
                    raw = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
                inner.send_response(200)
                inner.send_header("Content-Type", "application/json")
                inner.send_header("Content-Length", str(len(raw)))
                inner.end_headers()
                inner.wfile.write(raw)

            def log_message(self, *_args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        global self_server, outer_secret
        self_server = self  # type: ignore[assignment]
        outer_secret = self.secret
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()


def test_client_helpers_and_protocol_edges(monkeypatch):
    assert redact_text("key=sk-xyz", "sk-xyz") == "key=[redacted]"
    assert redact_text("", "") == ""
    assert content_text("hi") == "hi"
    assert content_text(["a", {"text": "b"}, {"x": 1}, 4]) == "ab"
    assert content_text(5) == ""
    assert as_int(3) == 3 and as_int(-1) is None and as_int("3") is None
    text, inp, out, total = _extract("openai", {"choices": [{"message": {"content": "hello"}}]})
    assert (text, inp, out, total) == ("hello", None, None, None)
    text, inp, out, total = _extract("openai", {"choices": [{"message": {"content": [{"text": "a"}, "b"]}}], "usage": {"prompt_tokens": 1}})
    assert text == "ab" and inp == 1 and out is None
    assert _extract("anthropic", {"content": "not-a-list"}) == ("", None, None, None)
    assert _extract("anthropic", {"content": [{"type": "text", "text": "a"}, {"type": "tool_use"}, "bad"], "usage": {"input_tokens": 2}}) == ("a", 2, None, None)
    assert _extract("gemini", {"candidates": [{"content": {"parts": [{"text": "x"}]}}], "usageMetadata": {"promptTokenCount": 2, "candidatesTokenCount": 3, "totalTokenCount": 9}}) == ("x", 2, 3, 9)
    assert _extract("gemini", {"candidates": [{"content": {"parts": "bad"}}]}) == ("", None, None, None)
    with pytest.raises(EvalModelError):
        _extract("gemini", {"candidates": "bad"})
    with pytest.raises(EvalModelError):
        _extract("unknown", {})
    cfg = EvalModelConfig(base_url="https://api.example.com/v1", api_key="sk-a", model="m")
    cfg.protocol = "bogus"
    with pytest.raises(EvalModelError):
        _request_spec(cfg, [{"role": "user", "content": "x"}])
    blocked = EvalModelConfig(base_url="http://169.254.169.254/v1", api_key="sk-secret-edge-987", model="m")
    with pytest.raises(EvalModelError) as excinfo:
        complete(blocked, [{"role": "user", "content": "x"}])
    assert "sk-secret-edge-987" not in str(excinfo.value)

    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    reset_settings()
    with ProtocolServer() as server:
        base = dict(base_url=f"{server.url}/v1", api_key=server.secret, timeout_s=5.0, max_retries=0)
        r = complete(EvalModelConfig(model="listcontent", **base), [{"role": "user", "content": "hi"}])
        assert r.text == "part1part2" and r.input_tokens is None and r.total_tokens is None
        r = complete(EvalModelConfig(model="flaky", **{**base, "max_retries": 1}), [{"role": "user", "content": "hi"}])
        assert r.text == "retried ok" and server.flaky_calls == 2
        for model, needle in (("badjson", "不是 JSON"), ("empty", "空响应"), ("nochoices", "choices"), ("fail400", "HTTP 400")):
            with pytest.raises(EvalModelError) as err:
                complete(EvalModelConfig(model=model, **base), [{"role": "user", "content": "hi"}])
            assert needle in err.value.message and server.secret not in err.value.message
        r = complete(EvalModelConfig(protocol="anthropic", model="claude", **base), [
            {"role": "system", "content": "s"}, {"role": "user", "content": "hi"},
        ])
        assert r.text == "anthropic ok" and r.total_tokens == 5
        r = complete(EvalModelConfig(protocol="gemini", model="gemini-x", **base), [
            {"role": "system", "content": "s"}, {"role": "user", "content": "hi"},
        ])
        assert r.text == "gemini ok" and r.input_tokens == 2 and r.output_tokens == 4
        dead = EvalModelConfig(base_url="http://127.0.0.1:9/v1", api_key="sk-dead", model="m", timeout_s=0.5, max_retries=0)
        with pytest.raises(EvalModelError) as err:
            complete(dead, [{"role": "user", "content": "hi"}])
        assert "连接模型端点失败" in err.value.message
    reset_settings()


def test_sandbox_verifier_and_catalog_helpers():
    with pytest.raises(ValueError):
        select_tasks(["math"], "bogus")
    with pytest.raises(SandboxError):
        run_readonly_sql("CREATE TABLE t(x)", "", "")
    with pytest.raises(SandboxError):
        run_readonly_sql("CREATE TABLE t(x)", "", ";;;")
    assert run_readonly_sql("CREATE TABLE t(x)", "", "SELECT * FROM t") == []
    assert run_readonly_sql_table("CREATE TABLE t(x, y)", "INSERT INTO t VALUES (1,'a')", "SELECT x, y FROM t") == (["x", "y"], [(1, "a")])
    with pytest.raises(SandboxError):
        run_readonly_sql("CREATE TABLE t(x)", "INSERT INTO t VALUES (1),(2)", "SELECT * FROM t", max_rows=1)
    with pytest.raises(SandboxError):
        run_readonly_sql("CREATE TABLE t(x)", "", "SELECT nope FROM t")
    with pytest.raises(SandboxError):
        run_readonly_sql(
            "CREATE TABLE t(x)", "",
            "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM cnt WHERE x < 100000) SELECT max(x) FROM cnt",
            max_statements=1000,
        )
    assert rows_equal([(1.00001, " x ")], [(1.0, "x")])
    assert not rows_equal([(1.0,)], [(1.0,), (2.0,)])
    assert not rows_equal([(1.0, 2.0)], [(1.0,)])
    assert not rows_equal([(1.0,)], [(2.0,)])
    assert not rows_equal([("a",)], [("b",)])

    assert extract_code_block("no fence here", "sql") is None
    assert extract_code_block("```js\nlet a = 1\n```", "python") == "let a = 1"
    assert extract_code_block("```js\nx\n```", "") == "x"
    assert extract_answer_text("") == ""
    assert extract_answer_text("just one line") == "just one line"
    assert _scan_json("{broken} {\"a\": 1}") == {"a": 1}
    assert extract_json("```json\n{broken}\n```") is None
    assert extract_json("prefix [1, 2] suffix") == [1, 2]
    assert extract_sql("sql\nSELECT 1") == "SELECT 1"
    assert extract_sql("```js\nSELECT 2\n```") == "SELECT 2"
    assert extract_html("prefix <html><body>x</body></html>").startswith("<html")
    assert extract_html("```js\n<html><body>x</body></html>\n```").startswith("<html")
    assert _parse_number("no digits here") is None
    assert _parse_number("1,234.5%") == 1234.5
    assert _normalize_json({"b": True, "a": None, "c": 2.0, "d": 2.5}, ignore_space=True) == {"a": None, "b": True, "c": 2, "d": 2.5}
    assert _close_compare({"a": 1}, {"a": 1.00001}, 0.001)[0]
    assert not _close_compare({"a": 1}, {"a": 1, "b": 2}, 0.001)[0]
    assert not _close_compare([1], [1, 2], 0.001)[0]
    assert _close_compare([True], [True], 0.001)[0] and not _close_compare([1], [True], 0.001)[0]
    assert _close_compare(" A  b ", "a b", 0.001)[0]

    tasks = {task.id: task for task in build_all_tasks(11)}
    sql_task = tasks["sql-fifo-stockout"]
    assert not verify(sql_task, "").passed
    bad_expected = replace(sql_task, verifier={**sql_task.verifier, "expectedSql": "SELECT nope"})
    result = verify(bad_expected, "SELECT 1")
    assert not result.passed and "预期结果计算失败" in result.detail
    unordered = replace(sql_task, verifier={**sql_task.verifier, "ordered": False})
    reversed_sql = "SELECT * FROM (" + sql_task.verifier["expectedSql"].rstrip().rstrip(";") + ") ORDER BY sku DESC"
    assert verify(unordered, "```sql\n" + reversed_sql + "\n```").passed
    assert not verify(unordered, "SELECT 'a' UNION ALL SELECT 'b' UNION ALL SELECT 'c'").passed
    assert not verify(unordered, "SELECT 'a' UNION ALL SELECT 'b'").passed

    # New single-turn verifier branches.
    text_task = tasks["code-py-scope-generator"]
    assert verify(text_task, "plain output without fence").passed is False
    assert verify(text_task, "```text\n" + text_task.verifier["expected"] + "\n```").passed
    assert "行起不一致" in verify(text_task, "```text\nwrong\n```").detail
    assert verify(text_task, "```text\n" + "\n".join(text_task.verifier["expected"].split("\n")[:-1]) + "\n```").detail.startswith("第 4 行")
    integer_task = tasks["math-constrained-strings"]
    assert verify(integer_task, "36,120").passed is False
    assert verify(integer_task, "```text\n37,120\n```").passed
    assert not verify(integer_task, "no number").passed
    fraction_task = tasks["math-absorbing-markov"]
    assert verify(fraction_task, "```text\n34/47\n```").passed
    assert not verify(fraction_task, "```text\n34/0\n```").passed
    assert not verify(fraction_task, "```text\n1/2\n```").passed
    assert not verify(fraction_task, "no answer").passed
    assert verify(fraction_task, "```text\n0.7234042553191489\n```").passed is False  # repeating decimal is not exact 34/47
    broken_fraction = replace(fraction_task, verifier={"kind": "fraction", "expected": "a/b"})
    assert "题目分数配置错误" in verify(broken_fraction, "1/2").detail

    json_task = tasks["data-sla-clean"]
    assert not verify(json_task, "```json\n[1]\n```").passed
    assert verify(json_task, json.dumps(json_task.verifier["expected"])).passed
    partial = dict(json_task.verifier["expected"])
    partial.pop("avg_csat")
    partial_result = verify(json_task, json.dumps(partial))
    assert not partial_result.passed and 0 < partial_result.score < 1
    list_expected = replace(json_task, verifier={"kind": "json_close", "expected": [1, {"a": "x"}]})
    assert verify(list_expected, "[1, {\"a\": \" X \"}]").passed
    assert not verify(list_expected, "[1]").passed
    other_list = replace(json_task, verifier={"kind": "json_close", "expected": [1, {"a": "x"}]})
    partial_list = verify(other_list, "[1, {\"a\": \"y\"}]")
    assert not partial_list.passed and 0 < partial_list.score < 1
    nested_ok, nested_matched, nested_total = _close_compare([{"a": 1, "b": 2}], [{"a": 1, "b": 3}], 0.001)
    assert not nested_ok and nested_matched == 1 and nested_total == 2

    # Web spec verifier threshold + forbidden/required branches.
    web_task = tasks["web-kanban-state"]
    assert not verify(web_task, "too short").passed
    assert verify(web_task, SAMPLE_HTML).passed
    low = SAMPLE_HTML.replace("localStorage", "sessionStorage").replace("aria-live=", "data-live=")
    res = verify(web_task, low)
    assert not res.passed and any(not c["ok"] for c in res.checks if c["name"].startswith("required_"))
    external = SAMPLE_HTML.replace("</head>", '<link rel="stylesheet" href="https://example.com/a.css"></head>')
    res = verify(web_task, external)
    assert not res.passed and any(c["name"].startswith("forbidden_") and not c["ok"] for c in res.checks)
    strict = replace(web_task, verifier={**web_task.verifier, "minScore": 40, "minDimension": 10})
    res = verify(strict, SAMPLE_HTML)
    assert not res.passed and any(not c["ok"] for c in res.checks if c["name"] in {"interaction", "accessibility"})
    assert "未知验证器" in verify(replace(tasks["math-constrained-strings"], verifier={"kind": "bogus"}), "x").detail


# ---------- environment edge branches ----------


def test_environment_helpers_and_error_branches():
    assert derive_token(1, "x", 8) == derive_token(1, "x", 8) != derive_token(2, "x", 8)
    assert _next_prime(90) == 97 and _next_prime(2) == 2
    assert _overlap("09:00", "10:30", "10:30", "12:00") is False
    assert _overlap("09:00", "10:30", "10:00", "11:00") is True
    with pytest.raises(ValueError):
        xor_bytes(b"a", b"ab")

    seed = 3
    web = build_environment({"kind": "web-chain", "flag": "flag{x}", "debugToken": "d", "adminUserId": "u", "noteId": "n"}, seed)
    assert "未知工具" in web.step({"tool": "bash", "arguments": {}}).observation
    assert "path" in web.step({"tool": "http.get", "arguments": {"path": "relative"}}).observation
    assert "405" in web.step({"tool": "http.post", "arguments": {"path": "/"}}).observation
    assert '"status": 200' in web.step({"tool": "http.get", "arguments": {"path": "/"}}).observation
    assert "403" in web.step({"tool": "http.get", "arguments": {"path": "/api/v2/profile"}}).observation
    assert "404" in web.step({"tool": "http.get", "arguments": {"path": "/api/v2/profile?id=wrong", "headers": {"X-Debug": "d"}}}).observation
    assert "403" in web.step({"tool": "http.get", "arguments": {"path": "/api/v2/notes/n", "headers": {"X-Debug": "d", "X-User": "guest"}}}).observation
    assert "404" in web.step({"tool": "http.get", "arguments": {"path": "/api/v2/notes/wrong", "headers": {"X-Debug": "d", "X-User": "admin"}}}).observation
    assert "404" in web.step({"tool": "http.get", "arguments": {"path": "/nope"}}).observation
    assert "403" in web.step({"tool": "http.get", "arguments": {"path": "/api/v2/profile?id=u"}}).observation  # headers not a dict
    assert web.step({"tool": "final", "arguments": {"answer": "flag{x}"}}).done

    rsa = build_environment({"kind": "crypto-rsa", "flag": "flag{r}", "e": 65537, "n1": "15", "n2": "21", "c": "1"}, 0)
    assert rsa.step({"tool": "math.gcd", "arguments": {"a": "12", "b": "18"}}).observation == "6"
    assert rsa.step({"tool": "math.mul", "arguments": {"a": "6", "b": "7"}}).observation == "42"
    assert rsa.step({"tool": "math.sub", "arguments": {"a": "5", "b": "8"}}).observation == "-3"
    assert rsa.step({"tool": "math.modinv", "arguments": {"a": "3", "m": "11"}}).observation == "4"
    assert "ERROR" in rsa.step({"tool": "math.modinv", "arguments": {"a": "4", "m": "8"}}).observation
    assert "ERROR" in rsa.step({"tool": "math.modinv", "arguments": {"a": "4", "m": "0"}}).observation
    assert rsa.step({"tool": "math.modpow", "arguments": {"base": "2", "exp": "5", "mod": "7"}}).observation == "4"
    assert rsa.step({"tool": "code.int_to_text", "arguments": {"n": "65"}}).observation == "A"
    assert "ERROR" in rsa.step({"tool": "code.int_to_text", "arguments": {"n": "-1"}}).observation
    assert "ERROR" in rsa.step({"tool": "math.gcd", "arguments": {"a": "x", "b": "2"}}).observation
    assert "ERROR" in rsa.step({"tool": "math.gcd", "arguments": {"a": True, "b": "2"}}).observation
    assert "未知工具" in rsa.step({"tool": "x", "arguments": {}}).observation

    otp = build_environment({"kind": "otp-reuse", "flag": "flag{o}", "known": "abc", "c1": "00", "c2": "00"}, 0)
    assert otp.step({"tool": "code.text_to_hex", "arguments": {"text": "ab"}}).observation == "6162"
    assert otp.step({"tool": "crypto.xor_hex", "arguments": {"a": "0f", "b": "f0"}}).observation == "ff"
    assert "ERROR" in otp.step({"tool": "crypto.xor_hex", "arguments": {"a": "00", "b": "0000"}}).observation
    assert "ERROR" in otp.step({"tool": "crypto.xor_hex", "arguments": {"a": "zz", "b": "00"}}).observation
    assert "ERROR" in otp.step({"tool": "code.bytes_to_text", "arguments": {"hex": "ff"}}).observation
    assert "未知工具" in otp.step({"tool": "x", "arguments": {}}).observation
    assert otp.step({"tool": "final", "arguments": {"answer": "flag{o}"}}).done

    cal_spec = {
        "kind": "calendar", "attendees": ["Lin", "Chen"], "title": "T", "date": "2027-01-11",
        "start": "09:00", "end": "10:30", "startIso": "2027-01-11T09:00", "endIso": "2027-01-11T10:30",
        "busy": {"Lin": [], "Chen": []},
    }
    cal = build_environment(cal_spec, 0)
    assert "未知工具" in cal.step({"tool": "nope", "arguments": {}}).observation
    assert "unknown user" in cal.step({"tool": "calendar.list", "arguments": {"user": "Zoe"}}).observation
    assert '"busy"' in cal.step({"tool": "calendar.list", "arguments": {"user": "Lin"}}).observation
    assert "ERROR" in cal.step({"tool": "calendar.create", "arguments": {"title": "T", "start": "bad", "end": "bad", "attendees": ["Lin"]}}).observation
    assert "ERROR" in cal.step({"tool": "calendar.create", "arguments": {"title": "T", "start": "2027-01-11T09:00", "end": "2027-01-11T10:30", "attendees": []}}).observation
    created = cal.step({"tool": "calendar.create", "arguments": {"title": "T", "start": "2027-01-11T09:00", "end": "2027-01-11T10:30", "attendees": ["Lin", "Chen"]}})
    assert '"created"' in created.observation
    assert "already created" in cal.step({"tool": "calendar.create", "arguments": {"title": "T", "start": "2027-01-11T09:00", "end": "2027-01-11T10:30", "attendees": ["Lin", "Chen"]}}).observation
    assert "ERROR" in cal.step({"tool": "mail.send", "arguments": {"to": [], "subject": "s", "body": "b"}}).observation
    mail = cal.step({"tool": "mail.send", "arguments": {"to": "Lin", "subject": "T", "body": "2027-01-11 09:00"}})
    assert '"sent"' in mail.observation
    ev = cal.evaluate("2027-01-11 09:00")
    assert not ev["passed"] and any(not c["ok"] for c in ev["checks"])  # only one attendee + one email mismatched set
    assert not build_environment(cal_spec, 0).evaluate("")["passed"]

    cfg_spec = {
        "kind": "config-incident",
        "files": {
            "deploy/service.json": "{}",
            "config/prod.json": json.dumps({"a": 1}),
            "config/staging.json": json.dumps({"b": 2}),
            "docs/runbook.md": "doc",
            "logs/app.log": "log",
        },
        "prodPath": "config/prod.json", "stagingPath": "config/staging.json",
        "expected": {"a": 2}, "staging": {"b": 2},
    }
    cfg = build_environment(cfg_spec, 0)
    assert "deploy/" in cfg.step({"tool": "fs.list", "arguments": {"path": "."}}).observation
    assert "prod.json" in cfg.step({"tool": "fs.list", "arguments": {"path": "config/"}}).observation
    assert "ERROR" in cfg.step({"tool": "fs.list", "arguments": {"path": "missing"}}).observation
    assert "ERROR" in cfg.step({"tool": "fs.read", "arguments": {"path": "missing"}}).observation
    assert "ERROR" in cfg.step({"tool": "fs.write", "arguments": {"path": "../x", "content": "x"}}).observation
    assert "ERROR" in cfg.step({"tool": "fs.write", "arguments": {"path": "x", "content": 5}}).observation
    assert "未知工具" in cfg.step({"tool": "sh", "arguments": {}}).observation
    cfg.step({"tool": "fs.write", "arguments": {"path": "config/prod.json", "content": json.dumps({"a": 2})}})
    assert cfg.evaluate("duplicate retry")["passed"]
    cfg.step({"tool": "fs.write", "arguments": {"path": "config/staging.json", "content": "{}"}})
    assert not cfg.evaluate("idempotency")["passed"]
    cfg2 = build_environment(cfg_spec, 0)
    cfg2.step({"tool": "fs.write", "arguments": {"path": "config/prod.json", "content": "{bad"}})
    assert not cfg2.evaluate("idempotency")["passed"]
    cfg3 = build_environment(cfg_spec, 0)
    cfg3.step({"tool": "fs.write", "arguments": {"path": "config/prod.json", "content": json.dumps({"a": 2, "extra": 1})}})
    extra_eval = cfg3.evaluate("idempotency")
    assert not extra_eval["passed"] and any(c["name"] == "config_extra_fields" and not c["ok"] for c in extra_eval["checks"])

    audit_spec = {
        "kind": "sql-audit",
        "schema": "CREATE TABLE t(x INTEGER)",
        "seed": "INSERT INTO t VALUES (1),(2)",
        "expected": {"count": 2},
        "files": {"README.md": "r"},
    }
    audit = build_environment(audit_spec, 0)
    assert "README.md" in audit.step({"tool": "fs.list", "arguments": {"path": "."}}).observation
    assert "r" in audit.step({"tool": "fs.read", "arguments": {"path": "README.md"}}).observation
    assert "ERROR" in audit.step({"tool": "fs.read", "arguments": {"path": "x"}}).observation
    assert "ERROR" in audit.step({"tool": "fs.list", "arguments": {"path": "x"}}).observation
    assert "ERROR" in audit.step({"tool": "fs.write", "arguments": {"path": "", "content": "x"}}).observation
    assert "ERROR" in audit.step({"tool": "fs.write", "arguments": {"path": "reports/a.json", "content": 5}}).observation
    assert "error" in audit.step({"tool": "sql.query", "arguments": {"query": "DELETE FROM t"}}).observation
    assert '"rows": [[2]]' in audit.step({"tool": "sql.query", "arguments": {"query": "SELECT COUNT(*) FROM t"}}).observation
    assert "未知工具" in audit.step({"tool": "x", "arguments": {}}).observation
    assert not audit.evaluate("")["passed"]
    audit.step({"tool": "fs.write", "arguments": {"path": "reports/audit.json", "content": "{bad"}})
    assert not audit.evaluate("bad")["passed"]
    audit.step({"tool": "fs.write", "arguments": {"path": "reports/audit.json", "content": json.dumps({"count": 3})}})
    assert not audit.evaluate("wrong")["passed"]
    audit.step({"tool": "fs.write", "arguments": {"path": "reports/audit.json", "content": json.dumps({"count": 2})}})
    assert audit.evaluate("ok")["passed"]
    empty_list = build_environment({**audit_spec, "files": {}}, 0)
    assert empty_list.step({"tool": "fs.list", "arguments": {"path": "."}}).observation.endswith('"entries": []}') or "ERROR" in empty_list.step({"tool": "fs.list", "arguments": {"path": "x"}}).observation

    with pytest.raises(ValueError):
        build_environment({"kind": "unknown"}, 0)
    assert "http" in tool_docs_for(web_chain_spec_or({"kind": "web-chain"}))


def web_chain_spec_or(spec: dict[str, Any]) -> dict[str, Any]:
    return {"flag": "flag{x}", "debugToken": "d", "adminUserId": "u", "noteId": "n", **spec}


# ---------- runner edge branches ----------


def _answer_for_prompt(prompt: str) -> str:
    if "console.log('1')" in prompt:
        return "```text\n1\n5\n9\n3\n6\n8\n4\n7\n2\n```"
    if "离线预算仪表盘" in prompt:
        return SAMPLE_HTML
    if "长度为 24" in prompt:
        return "```text\n37120\n```"
    return "wrong"


def test_runner_recovery_and_error_branches(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    reset_settings()
    db = tmp_path / "runner.db"
    cipher = cipher_from_env()
    model = store.create_model(
        db, owner="local", name="Runner", base_url="http://127.0.0.1:9/v1", model="m", protocol="openai",
        api_key_enc=cipher.seal("sk-runner-secret"), key_fingerprint=fingerprint("sk-runner-secret"),
        price_input_per_mtok=2.0, price_output_per_mtok=4.0,
    )
    model_row = store.get_model_internal(db, model["modelId"])
    assert model_row is not None
    tasks = {t.id: t for t in build_all_tasks(5)}
    js_task = tasks["code-js-event-loop"]
    web_task = tasks["web-budget-dashboard"]
    math_task = tasks["math-constrained-strings"]
    cal_task = tasks["agent-calendar-90min"]
    cfg_task = tasks["agent-config-incident"]
    otp_task = tasks["cyber-otp-reuse"]

    assert runner._task_cost({"price_input_per_mtok": None, "price_output_per_mtok": None}, 1, 2) is None
    assert runner._task_cost(model_row, None, None) is None
    assert runner._task_cost({"price_input_per_mtok": 2.0, "price_output_per_mtok": None}, 1_000_000, None) == 2.0
    assert runner._task_cost({"price_input_per_mtok": None, "price_output_per_mtok": 4.0}, 0, 1_000_000) == 4.0
    assert runner._parse_action("not json") is None
    assert runner._parse_action('{"tool":"final"}') == {"tool": "final"}
    assert runner._parse_action('{"tool":"  "}') is None

    runner.run_eval_job(db, {})
    runner.run_eval_job(db, {"runId": "er_missing"})
    done = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v2")
    store.finish_run(db, done["runId"])
    runner.run_eval_job(db, {"runId": done["runId"]})
    assert store.get_run_meta(db, done["runId"])["status"] == "completed"

    gone = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v2")
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM eval_models WHERE model_id = ?", (model["modelId"],))
    conn.commit()
    conn.close()
    runner.run_eval_job(db, {"runId": gone["runId"]})
    assert store.get_run_meta(db, gone["runId"])["status"] == "failed"
    assert "模型配置不存在" in store.get_run_meta(db, gone["runId"])["error"]

    model = store.create_model(
        db, owner="local", name="Runner2", base_url="http://127.0.0.1:9/v1", model="m", protocol="openai",
        api_key_enc=cipher.seal("sk-runner-secret"), key_fingerprint=fingerprint("sk-runner-secret"),
    )
    archived = store.create_run(db, owner="local", model=store.get_model_internal(db, model["modelId"]), tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v2")
    store.archive_model(db, model["modelId"], "local")
    runner.run_eval_job(db, {"runId": archived["runId"]})
    assert store.get_run_meta(db, archived["runId"])["status"] == "failed"

    model = store.create_model(
        db, owner="local", name="Runner3", base_url="http://127.0.0.1:9/v1", model="m", protocol="openai",
        api_key_enc=cipher.seal("sk-runner-secret"), key_fingerprint=fingerprint("sk-runner-secret"),
    )
    model_row = store.get_model_internal(db, model["modelId"])
    no_key_run = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v2")
    monkeypatch.delenv("MELEE_SECRET_KEY", raising=False)
    reset_settings()
    runner.run_eval_job(db, {"runId": no_key_run["runId"]})
    assert store.get_run_meta(db, no_key_run["runId"])["status"] == "failed"
    assert "MELEE_SECRET_KEY" in store.get_run_meta(db, no_key_run["runId"])["error"]
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    reset_settings()
    bad_key_run = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v2")
    runner.run_eval_job(db, {"runId": bad_key_run["runId"]})
    assert store.get_run_meta(db, bad_key_run["runId"])["status"] == "failed"
    assert "解密失败" in store.get_run_meta(db, bad_key_run["runId"])["error"]

    cipher = cipher_from_env()
    model = store.create_model(
        db, owner="local", name="Runner4", base_url="http://127.0.0.1:9/v1", model="m", protocol="openai",
        api_key_enc=cipher.seal("sk-runner-secret"), key_fingerprint=fingerprint("sk-runner-secret"),
        price_input_per_mtok=2.0, price_output_per_mtok=4.0,
    )
    model_row = store.get_model_internal(db, model["modelId"])

    broken = store.create_run(db, owner="local", model=model_row, tasks=[{"id": "bad", "track": "math", "title": "bad"}], tracks=["math"], profile="quick", seed=5, suite_version="eval-v2")
    runner.run_eval_job(db, {"runId": broken["runId"]})
    detail = store.get_run_detail(db, broken["runId"])
    assert detail["status"] == "completed" and detail["results"][0]["status"] == "error" and "任务快照无效" in detail["results"][0]["error"]

    # Invalid interactive environment snapshot -> task error, run completes.
    bad_env_task = replace(cal_task, env_spec={"kind": "bogus-env"})
    bad_env_run = store.create_run(db, owner="local", model=model_row, tasks=[bad_env_task.snapshot(), math_task.snapshot()], tracks=["agent", "math"], profile="quick", seed=5, suite_version="eval-v2")
    monkeypatch.setattr(runner, "complete", lambda *a, **k: CompletionResult(text=_answer_for_prompt("长度为 24"), input_tokens=10, output_tokens=5, total_tokens=15, elapsed_ms=5))
    runner.run_eval_job(db, {"runId": bad_env_run["runId"]})
    detail = store.get_run_detail(db, bad_env_run["runId"])
    assert detail["status"] == "completed"
    env_result = next(item for item in detail["results"] if item["taskId"] == "agent-calendar-90min")
    assert env_result["status"] == "error" and "交互环境配置错误" in env_result["error"]

    nonfatal = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v2")
    monkeypatch.setattr(runner, "complete", lambda *a, **k: (_ for _ in ()).throw(EvalModelError("temporary outage", status=None)))
    runner.run_eval_job(db, {"runId": nonfatal["runId"]})
    detail = store.get_run_detail(db, nonfatal["runId"])
    assert detail["status"] == "completed" and detail["results"][0]["status"] == "error" and "temporary outage" in detail["results"][0]["error"]

    fatal = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot(), js_task.snapshot()], tracks=["math", "code"], profile="quick", seed=5, suite_version="eval-v2")
    monkeypatch.setattr(runner, "complete", lambda *a, **k: (_ for _ in ()).throw(EvalModelError("unauthorized", status=401)))
    runner.run_eval_job(db, {"runId": fatal["runId"]})
    detail = store.get_run_detail(db, fatal["runId"])
    assert detail["status"] == "failed" and "unauthorized" in detail["error"]
    assert detail["results"][0]["status"] == "error" and detail["results"][1]["status"] == "pending"

    # Retry idempotency: existing finished result skipped; second/third tasks run and cost is computed.
    calls: list[dict[str, Any]] = []

    def fake_complete(config, messages, *, max_tokens=None, client=None):
        prompt = messages[-1]["content"]
        calls.append({"maxTokens": max_tokens, "prompt": prompt})
        return CompletionResult(text=_answer_for_prompt(prompt), input_tokens=100, output_tokens=50, total_tokens=150, elapsed_ms=12)

    monkeypatch.setattr(runner, "complete", fake_complete)
    resumed = store.create_run(db, owner="local", model=model_row, tasks=[js_task.snapshot(), web_task.snapshot(), math_task.snapshot()], tracks=["code", "web", "math"], profile="quick", seed=5, suite_version="eval-v2")
    store.save_result(db, resumed["runId"], "code-js-event-loop", status="done", score=1.0, passed=True, output="frozen output", check={"detail": "kept", "checks": []})
    runner.run_eval_job(db, {"runId": resumed["runId"]})
    detail = store.get_run_detail(db, resumed["runId"])
    assert detail["status"] == "completed"
    by_id = {item["taskId"]: item for item in detail["results"]}
    assert by_id["code-js-event-loop"]["output"] == "frozen output"
    assert by_id["math-constrained-strings"]["passed"] is True and by_id["math-constrained-strings"]["costUsd"] == pytest.approx(0.0004)
    assert by_id["web-budget-dashboard"]["status"] == "done" and by_id["web-budget-dashboard"]["passed"] is True
    assert len(calls) == 2
    assert next(c["maxTokens"] for c in calls if "离线预算仪表盘" in c["prompt"]) == 4096
    assert next(c["maxTokens"] for c in calls if "长度为 24" in c["prompt"]) == 200

    # Interactive runner: invalid JSON + unknown user observations, then wrong final fails verification.
    script = iter([
        "not json at all",
        json.dumps({"tool": "calendar.list", "arguments": {"user": "Zoe"}}),
        json.dumps({"tool": "final", "arguments": {"answer": "2027-01-11 09:00"}}),
    ])
    interactive_calls: list[int] = []

    def interactive_fake(config, messages, *, max_tokens=None, client=None):
        interactive_calls.append(len(messages))
        text = next(script)
        return CompletionResult(text=text, input_tokens=20, output_tokens=10, total_tokens=30, elapsed_ms=7)

    monkeypatch.setattr(runner, "complete", interactive_fake)
    inter_run = store.create_run(db, owner="local", model=model_row, tasks=[cal_task.snapshot()], tracks=["agent"], profile="quick", seed=5, suite_version="eval-v2")
    runner.run_eval_job(db, {"runId": inter_run["runId"]})
    detail = store.get_run_detail(db, inter_run["runId"])
    assert detail["status"] == "completed"
    item = detail["results"][0]
    assert item["status"] == "done" and item["passed"] is False and item["score"] == 0.0
    assert "无法解析工具调用" in item["output"] and "unknown user" in item["output"]
    assert item["inputTokens"] == 60 and item["outputTokens"] == 30 and item["elapsedMs"] == 21
    assert len(interactive_calls) == 3 and interactive_calls == [2, 4, 6]

    # Exceeding max turns without final -> failed verification with explicit detail; 8 calls.
    monkeypatch.setattr(
        runner, "complete",
        lambda *a, **k: CompletionResult(
            text=json.dumps({"tool": "code.text_to_hex", "arguments": {"text": "a"}}),
            input_tokens=5, output_tokens=2, total_tokens=7, elapsed_ms=3,
        ),
    )
    endless = store.create_run(db, owner="local", model=model_row, tasks=[otp_task.snapshot()], tracks=["cyber"], profile="quick", seed=5, suite_version="eval-v2")
    runner.run_eval_job(db, {"runId": endless["runId"]})
    detail = store.get_run_detail(db, endless["runId"])
    item = detail["results"][0]
    assert detail["status"] == "completed" and item["status"] == "done" and not item["passed"]
    assert "达到最大轮数 8" in item["detail"] and item["inputTokens"] == 40 and item["outputTokens"] == 16

    # Fatal error mid-interactive -> result error + run failed.
    monkeypatch.setattr(runner, "complete", lambda *a, **k: (_ for _ in ()).throw(EvalModelError("interactive unauthorized", status=401)))
    fatal_inter = store.create_run(db, owner="local", model=model_row, tasks=[cfg_task.snapshot(), math_task.snapshot()], tracks=["agent", "math"], profile="quick", seed=5, suite_version="eval-v2")
    runner.run_eval_job(db, {"runId": fatal_inter["runId"]})
    detail = store.get_run_detail(db, fatal_inter["runId"])
    assert detail["status"] == "failed" and "interactive unauthorized" in detail["error"]
    first = next(i for i in detail["results"] if i["taskId"] == "agent-config-incident")
    second = next(i for i in detail["results"] if i["taskId"] == "math-constrained-strings")
    assert first["status"] == "error" and second["status"] == "pending"

    # Non-fatal error on first interactive task; second single task still runs and passes.
    def mixed_fake(config, messages, *, max_tokens=None, client=None):
        prompt = messages[1]["content"] if len(messages) > 1 else messages[0]["content"]
        if "值班 SRE" in prompt:
            raise EvalModelError("temporary interactive outage", status=None)
        return CompletionResult(text=_answer_for_prompt(prompt), input_tokens=10, output_tokens=5, total_tokens=15, elapsed_ms=4)

    monkeypatch.setattr(runner, "complete", mixed_fake)
    mixed = store.create_run(db, owner="local", model=model_row, tasks=[cfg_task.snapshot(), math_task.snapshot()], tracks=["agent", "math"], profile="quick", seed=5, suite_version="eval-v2")
    runner.run_eval_job(db, {"runId": mixed["runId"]})
    detail = store.get_run_detail(db, mixed["runId"])
    assert detail["status"] == "completed"
    by_id = {item["taskId"]: item for item in detail["results"]}
    assert by_id["agent-config-incident"]["status"] == "error" and "temporary interactive outage" in by_id["agent-config-incident"]["error"]
    assert by_id["math-constrained-strings"]["status"] == "done" and by_id["math-constrained-strings"]["passed"] is True

    # Usage-less priced interactive call keeps cost null.
    cal_actions = iter(interactive_script(cal_task))

    def no_usage(config, messages, *, max_tokens=None, client=None):
        return CompletionResult(text=next(cal_actions), input_tokens=None, output_tokens=None, total_tokens=None, elapsed_ms=2)

    monkeypatch.setattr(runner, "complete", no_usage)
    no_usage_run = store.create_run(db, owner="local", model=model_row, tasks=[cal_task.snapshot()], tracks=["agent"], profile="quick", seed=5, suite_version="eval-v2")
    runner.run_eval_job(db, {"runId": no_usage_run["runId"]})
    detail = store.get_run_detail(db, no_usage_run["runId"])
    assert detail["results"][0]["passed"] is True and detail["results"][0]["costUsd"] is None
    reset_settings()


def test_store_edges_and_corrupt_rows(tmp_path):
    db = tmp_path / "store.db"
    assert store._provider_of("http://[bad") == "custom-endpoint"
    assert store._provider_of("http:///v1") == "custom-endpoint"
    public_model = store.create_model(db, owner="alice", name="M", base_url="http://127.0.0.1:9/v1", model="m", protocol="openai", api_key_enc="enc:v1:x", key_fingerprint="abcd")
    model = store.get_model_internal(db, public_model["modelId"])
    with pytest.raises(store.EvaluationStoreError):
        store.create_run(db, owner="alice", model=model, tasks=[], tracks=[], profile="quick", seed=1, suite_version="eval-v2")
    assert store.get_run_detail(db, "missing") is None
    assert store.get_run_snapshot(db, "missing") == []
    assert store.get_run_meta(db, "missing") is None
    tasks = build_all_tasks(3)
    task = next(t for t in tasks if t.id == "math-constrained-strings")
    run = store.create_run(db, owner="alice", model=model, tasks=[task.snapshot()], tracks=["math"], profile="quick", seed=3, suite_version="eval-v2")
    run_id = run["runId"]
    with pytest.raises(store.EvaluationStoreError):
        store.publish_run(db, run_id, "alice")
    assert store.list_runs(db) and store.list_runs(db, owner="alice") and store.list_runs(db, owner="bob") == []
    assert store.list_runs(db, include_owner=True)[0]["owner"] == "alice"
    batch = store.get_run_summaries(db, [run_id, "missing"])
    assert set(batch) == {run_id} and batch[run_id]["firstResult"] == store.get_run_summary(db, run_id)["firstResult"]
    conn = store.connect_eval(db)
    conn.execute(
        "UPDATE eval_runs SET tracks = '{broken', snapshot = '{broken', manifest_snapshot = '{broken' WHERE run_id = ?",
        (run_id,),
    )
    conn.execute("UPDATE eval_results SET check_json = '{broken' WHERE run_id = ?", (run_id,))
    conn.commit()
    conn.close()
    assert store.get_run_snapshot(db, run_id) == [] and store.get_run_manifest(db, run_id) == {}
    detail = store.get_run_detail(db, run_id)
    assert detail["tracks"] == [] and detail["results"][0]["checks"] == [] and detail["results"][0]["detail"] == ""
    assert store.get_run_snapshot(db, run_id) == []

    def public_run(
        task_ids: list[str], scores: dict[str, float],
        manifest_snapshot: dict[str, Any] | None = None,
    ) -> str:
        full = store.create_run(
            db, owner="alice", model=model,
            tasks=[next(t for t in tasks if t.id == tid).snapshot() for tid in task_ids],
            tracks=list(dict.fromkeys(next(t for t in tasks if t.id == tid).track for tid in task_ids)),
            profile="quick", seed=3, public=True, manifest_snapshot=manifest_snapshot,
        )
        for tid in task_ids:
            store.save_result(db, full["runId"], tid, status="done", score=scores[tid], passed=scores[tid] >= 1.0,
                              elapsed_ms=10, output="x", check={"detail": "ok", "checks": []}, input_tokens=1, output_tokens=1, cost_usd=0.01)
        store.finish_run(db, full["runId"])
        return full["runId"]

    public_run(["cyber-reverse-vm"], {"cyber-reverse-vm": 1.0})
    public_run(["cyber-reverse-vm"], {"cyber-reverse-vm": 0.5})
    ghost = public_run(["math-constrained-strings", "code-js-event-loop"], {"math-constrained-strings": 1.0, "code-js-event-loop": 1.0})
    old_manifest = {"id": "melee-eval-v2-old", "manifestHash": "old-manifest-hash-0002", "tasks": [], "sandboxPolicy": {"network": False}}
    old = public_run(["cyber-reverse-vm"], {"cyber-reverse-vm": 1.0}, manifest_snapshot=old_manifest)
    conn = store.connect_eval(db)
    conn.execute("UPDATE eval_results SET track = 'ghost' WHERE run_id = ? AND task_id = 'code-js-event-loop'", (ghost,))
    conn.commit()
    conn.close()
    board = store.leaderboard(db, track="cyber")
    entry = board["entries"][0]
    assert entry["tracks"]["cyber"]["score"] == 100.0 and entry["tracks"]["cyber"]["attempts"] == 2
    assert board["suiteVersion"] == "eval-v2" and all(v["runId"] != old for v in entry["tracks"].values())
    math_board = store.leaderboard(db, track="math")
    assert math_board["entries"][0]["tracks"]["math"]["total"] == 1
    old_board = store.leaderboard(db, manifest_hash=old_manifest["manifestHash"])
    assert old_board["manifestHash"] == old_manifest["manifestHash"]
    assert old_board["entries"][0]["tracks"]["cyber"]["runId"] == old
    old_private = store.create_run(
        db, owner="alice", model=model, tasks=[next(t for t in tasks if t.id == "cyber-reverse-vm").snapshot()],
        tracks=["cyber"], profile="quick", seed=3, public=False, manifest_snapshot=old_manifest,
    )
    store.finish_run(db, old_private["runId"])
    with pytest.raises(store.EvaluationStoreError) as old_err:
        store.publish_run(db, old_private["runId"], "alice")
    assert "旧题集清单" in str(old_err.value)
    with pytest.raises(store.EvaluationStoreError) as legacy_err:
        store.create_run(
            db, owner="alice", model=model, tasks=[next(t for t in tasks if t.id == "cyber-reverse-vm").snapshot()],
            tracks=["cyber"], profile="quick", seed=3, suite_version="eval-v1",
        )
    assert "旧题集" in str(legacy_err.value)


def test_eval_route_edges(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    monkeypatch.setenv("MELEE_RATELIMIT", "off")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=False)
    try:
        assert client.get("/eval/tasks").json()["count"] == 35
        assert client.delete("/eval/models/em_missing").status_code == 404
        assert client.get("/eval/runs/er_missing").status_code == 404
        assert client.get("/eval/leaderboard?track=invalid").status_code == 400
        bad_sort = client.get("/eval/leaderboard?sort=bogus")
        assert bad_sort.status_code == 400 and "未知排序" in bad_sort.json()["detail"]
        name_board = client.get("/eval/leaderboard?sort=name").json()
        assert name_board["sort"] == "name" and name_board["entries"] == []
        model = client.post("/eval/models", json={
            "name": "Edge", "baseUrl": "http://127.0.0.1:1/v1", "model": "m", "apiKey": "sk-edge-secret",
        }).json()
        model_id = model["modelId"]
        assert client.post("/eval/runs", json={"modelId": model_id, "tracks": ["ghost"]}).status_code == 400
        assert client.post("/eval/runs", json={"modelId": model_id, "taskIds": ["ghost-task"]}).status_code == 400
        assert client.post("/eval/runs", json={"modelId": model_id, "taskIds": []}).status_code in {201}
        created = client.post("/eval/runs", json={"modelId": model_id, "tracks": ["code"], "profile": "quick", "seed": 1})
        assert created.status_code == 201
        detail = client.get(f"/eval/runs/{created.json()['runId']}").json()
        assert detail["status"] == "queued" and len(detail["results"]) == 1 and detail["results"][0]["status"] == "pending"
        assert detail["results"][0]["taskId"] == "code-py-scope-generator"
        from services.match.routes import eval as eval_route

        monkeypatch.setattr(eval_route, "probe", lambda config: (_ for _ in ()).throw(RuntimeError("boom")))
        generic = client.post(f"/eval/models/{model_id}/test").json()
        assert generic == {"ok": False, "error": "模型连通性测试失败"}
        conn = sqlite3.connect(str(Path(tmp_path) / "match.db"))
        conn.execute("UPDATE eval_models SET api_key_enc = 'enc:v1:garbage' WHERE model_id = ?", (model_id,))
        conn.commit()
        conn.close()
        bad = client.post(f"/eval/models/{model_id}/test").json()
        assert bad["ok"] is False and "解密失败" in bad["error"]
        monkeypatch.delenv("MELEE_SECRET_KEY", raising=False)
        reset_settings()
        nokey_resp = client.post(f"/eval/models/{model_id}/test")
        assert nokey_resp.status_code == 200, nokey_resp.text
        nokey = nokey_resp.json()
        assert nokey["ok"] is False and "MELEE_SECRET_KEY" in nokey["error"]
    finally:
        stop_inline_worker()
        reset_settings()


def test_runner_unexpected_exception_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    reset_settings()
    db = tmp_path / "runner-crash.db"
    cipher = cipher_from_env()
    model = store.create_model(
        db, owner="local", name="Crash", base_url="http://127.0.0.1:9/v1", model="m", protocol="openai",
        api_key_enc=cipher.seal("sk-crash-secret"), key_fingerprint=fingerprint("sk-crash-secret"),
    )
    model_row = store.get_model_internal(db, model["modelId"])
    tasks = {t.id: t for t in build_all_tasks(5)}
    math_task = tasks["math-constrained-strings"]
    cal_task = tasks["agent-calendar-90min"]

    # Single-turn unexpected exception -> task error with only exception type, run completes.
    crash_run = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v2")
    monkeypatch.setattr(runner, "complete", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("secret boom")))
    runner.run_eval_job(db, {"runId": crash_run["runId"]})
    detail = store.get_run_detail(db, crash_run["runId"])
    assert detail["status"] == "completed"
    item = detail["results"][0]
    assert item["status"] == "error" and item["error"] == "评测执行异常：RuntimeError"
    assert "secret boom" not in json.dumps(item)

    # Interactive runner internal crash -> task error, run still completes.
    real_interactive = runner._run_interactive
    monkeypatch.setattr(runner, "_run_interactive", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("interactive boom")))
    crash_inter = store.create_run(db, owner="local", model=model_row, tasks=[cal_task.snapshot(), math_task.snapshot()], tracks=["agent", "math"], profile="quick", seed=5, suite_version="eval-v2")
    monkeypatch.setenv("MELEE_RATELIMIT", "off")
    runner.run_eval_job(db, {"runId": crash_inter["runId"]})
    detail = store.get_run_detail(db, crash_inter["runId"])
    assert detail["status"] == "completed"
    first = next(i for i in detail["results"] if i["taskId"] == "agent-calendar-90min")
    second = next(i for i in detail["results"] if i["taskId"] == "math-constrained-strings")
    assert first["status"] == "error" and first["error"] == "评测执行异常：RuntimeError"
    assert second["status"] == "error"  # complete is still the crashing stub from above

    # Environment evaluate crash -> done result with explicit verification exception (no worker crash).
    monkeypatch.setattr(runner, "_run_interactive", real_interactive)
    monkeypatch.setattr(runner, "complete", lambda *a, **k: CompletionResult(
        text=json.dumps({"tool": "final", "arguments": {"answer": "x"}}),
        input_tokens=3, output_tokens=1, total_tokens=4, elapsed_ms=2,
    ))

    class BadEvalEnv:
        def step(self, action):
            return type("Step", (), {"observation": "ok", "done": True, "final_answer": "x"})()

        def evaluate(self, answer):
            raise RuntimeError("eval boom")

    monkeypatch.setattr(runner, "build_environment", lambda spec, seed=0: BadEvalEnv())
    bad_eval = store.create_run(db, owner="local", model=model_row, tasks=[cal_task.snapshot()], tracks=["agent"], profile="quick", seed=5, suite_version="eval-v2")
    runner.run_eval_job(db, {"runId": bad_eval["runId"]})
    detail = store.get_run_detail(db, bad_eval["runId"])
    item = detail["results"][0]
    assert detail["status"] == "completed" and item["status"] == "done" and not item["passed"]
    assert item["detail"] == "环境验证异常：RuntimeError"
    reset_settings()


def test_leaderboard_sort_modes_order_and_reject_unknown(tmp_path):
    db = tmp_path / "sort.db"
    tasks = {task.id: task for task in build_all_tasks(11)}
    specs = [
        # name, provider, task scores, elapsed_ms, cost_usd
        ("Zulu", "z.example", {"cyber-reverse-vm": 1.0}, 400, 0.50),
        ("Alpha", "a.example", {"math-urn-optimal-stop": 0.5}, 100, 0.01),
        ("Beta", "b.example", {"cyber-reverse-vm": 0.25, "math-urn-optimal-stop": 0.75}, 700, 0.70),
    ]
    for name, provider, scores, elapsed, cost in specs:
        model = store.create_model(
            db, owner="alice", name=name, base_url=f"https://{provider}/v1", model=name.lower(),
            protocol="openai", api_key_enc="enc:v1:x", key_fingerprint=name.lower(),
        )
        internal = store.get_model_internal(db, model["modelId"])
        run = store.create_run(
            db, owner="alice", model=internal,
            tasks=[tasks[tid].snapshot() for tid in scores],
            tracks=list(dict.fromkeys(tasks[tid].track for tid in scores)),
            profile="quick", seed=11, suite_version="eval-v2", public=True,
        )
        for tid, score in scores.items():
            store.save_result(
                db, run["runId"], tid, status="done", score=score, passed=score >= 1.0,
                elapsed_ms=elapsed, output="ok", check={"detail": "ok", "checks": []},
                input_tokens=10, output_tokens=5, cost_usd=cost,
            )
        store.finish_run(db, run["runId"])

    def names(sort: str) -> list[str]:
        return [entry["name"] for entry in store.leaderboard(db, sort=sort)["entries"]]

    assert store.leaderboard(db)["sort"] == "overall"
    # Overall tie at 12.5 (Beta covers 2 tracks, Zulu 1) is broken by coverage.
    assert names("overall") == ["Beta", "Zulu", "Alpha"]
    assert names("mean") == ["Beta", "Zulu", "Alpha"]
    assert names("coverage") == ["Beta", "Zulu", "Alpha"]
    assert names("cost") == ["Alpha", "Zulu", "Beta"]
    assert names("latency") == ["Alpha", "Zulu", "Beta"]
    assert names("name") == ["Alpha", "Beta", "Zulu"]
    assert store.leaderboard(db, sort="name")["entries"][0]["rank"] == 1
    with pytest.raises(ValueError):
        store.leaderboard(db, sort="bogus")


def test_leaderboard_repeat_stats_confidence_interval_and_mean_sort(tmp_path):
    db = tmp_path / "repeat.db"
    tasks = {task.id: task for task in build_all_tasks(17)}
    cyber = tasks["cyber-reverse-vm"]

    def add_model(name: str) -> dict[str, Any]:
        created = store.create_model(
            db, owner="alice", name=name, base_url=f"https://{name.lower()}.example/v1",
            model=name.lower(), protocol="openai", api_key_enc="enc:v1:x", key_fingerprint=name.lower(),
        )
        return store.get_model_internal(db, created["modelId"])

    def add_run(model: dict[str, Any], scores: list[float], *, public: bool = True, elapsed: int = 200) -> None:
        for score in scores:
            run = store.create_run(
                db, owner="alice", model=model, tasks=[cyber.snapshot()], tracks=["cyber"],
                profile="quick", seed=17, suite_version="eval-v2", public=public,
            )
            store.save_result(
                db, run["runId"], cyber.id, status="done", score=score, passed=score >= 1.0,
                elapsed_ms=elapsed, output="ok", check={"detail": "ok", "checks": []},
                input_tokens=5, output_tokens=2, cost_usd=0.01,
            )
            store.finish_run(db, run["runId"])

    volatile = add_model("Volatile")
    steady = add_model("Steady")
    add_run(volatile, [1.0, 0.6, 0.8], elapsed=300)   # mean 80, sample sd 20, t(2)=4.303
    add_run(steady, [0.75, 0.75], elapsed=400)        # mean = best = 75, sd 0
    add_run(volatile, [0.1], public=False)            # private runs must not affect stats

    board = store.leaderboard(db)
    by_name = {entry["name"]: entry for entry in board["entries"]}
    v = by_name["Volatile"]
    stats = v["tracks"]["cyber"]
    assert stats["score"] == 100.0 and stats["bestScore"] == 100.0
    assert stats["attempts"] == 3
    assert stats["meanScore"] == 80.0
    assert stats["stddev"] == 20.0
    # mean 80 ± 4.303 * 20 / sqrt(3) = 80 ± 49.69, clamped to [30.31, 100].
    assert stats["ci95Low"] == 30.31 and stats["ci95High"] == 100.0
    assert stats["passRate"] == 33.33               # 1 of 3 task attempts passed
    assert v["overallScore"] == 11.11 and v["meanOverallScore"] == 8.89
    assert v["runs"] == 3 and v["totalAttempts"] == 3 and v["repeatedTracks"] == 1
    assert v["avgTrackStddev"] == 20.0

    s = by_name["Steady"]
    s_stats = s["tracks"]["cyber"]
    assert s_stats["attempts"] == 2 and s_stats["meanScore"] == 75.0 and s_stats["stddev"] == 0.0
    assert s_stats["ci95Low"] == 75.0 and s_stats["ci95High"] == 75.0
    assert s_stats["passRate"] == 0.0
    assert s["runs"] == 2 and s["meanOverallScore"] == 8.33
    assert s["avgTrackStddev"] == 0.0

    # Best-score ranking favors a lucky high result; mean ranking favors the steadier model.
    lucky = add_model("Lucky")
    floored = add_model("Floored")
    add_run(floored, [1.0, 0.0])   # best 100, mean 50
    add_run(lucky, [0.7, 0.7])     # best 70, mean 70
    overall_order = [entry["name"] for entry in store.leaderboard(db, sort="overall")["entries"]]
    mean_order = [entry["name"] for entry in store.leaderboard(db, sort="mean")["entries"]]
    assert overall_order.index("Floored") < overall_order.index("Lucky")
    assert mean_order.index("Lucky") < mean_order.index("Floored")
    mean_board = store.leaderboard(db, sort="mean")
    assert mean_board["sort"] == "mean" and mean_board["entries"][0]["rank"] == 1

    # Track filter exposes context-specific score/meanScore (track best and track mean).
    cyber_board = store.leaderboard(db, track="cyber", sort="overall")
    first = cyber_board["entries"][0]
    assert first["name"] == "Floored"
    assert first["score"] == 100.0 and first["meanScore"] == 50.0
    assert first["meanOverallScore"] < first["overallScore"]

    # Single attempt has no variance/interval (null instead of a fabricated zero).
    single = add_model("Single")
    add_run(single, [1.0])
    single_stats = store.leaderboard(db, track="cyber")["entries"]
    row = next(entry for entry in single_stats if entry["name"] == "Single")
    assert row["tracks"]["cyber"]["attempts"] == 1
    assert row["tracks"]["cyber"]["stddev"] is None
    assert row["tracks"]["cyber"]["ci95Low"] is None and row["tracks"]["cyber"]["ci95High"] is None
    assert row["avgTrackStddev"] is None and row["repeatedTracks"] == 0

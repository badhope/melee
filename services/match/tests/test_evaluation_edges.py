"""Edge-branch coverage for the evaluation platform: protocol failures,
sandbox limits, verifier helpers, runner recovery and store corruption."""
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
from services.match.evaluation.catalog import _caesar, build_all_tasks, select_tasks
from services.match.evaluation.client import (
    CompletionResult,
    EvalModelConfig,
    EvalModelError,
    _as_int,
    _content_text,
    _extract,
    _request_spec,
    complete,
    redact_text,
)
from services.match.evaluation.sandbox import SandboxError, rows_equal, run_readonly_sql
from services.match.evaluation.verifiers import (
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
from services.match.secrets import cipher_from_env, fingerprint, generate_key
from services.match.settings import reset_settings
from services.match.tests.support import make_client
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
    assert _content_text("hi") == "hi"
    assert _content_text(["a", {"text": "b"}, {"x": 1}, 4]) == "ab"
    assert _content_text(5) == ""
    assert _as_int(3) == 3 and _as_int(-1) is None and _as_int("3") is None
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
    text, inp, out, total = _extract("openai", {"choices": [{"message": {"content": "hi"}}]})
    assert text == "hi"
    cfg.protocol = "bogus"
    with pytest.raises(EvalModelError):
        _request_spec(cfg, [{"role": "user", "content": "x"}])
    # Blocked metadata URL is rejected before any network call.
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
        # Non-JSON / empty / missing choices / HTTP 400 are safe errors without key leaks.
        for model, needle in (("badjson", "不是 JSON"), ("empty", "空响应"), ("nochoices", "choices"), ("fail400", "HTTP 400")):
            with pytest.raises(EvalModelError) as err:
                complete(EvalModelConfig(model=model, **base), [{"role": "user", "content": "hi"}])
            assert needle in err.value.message and server.secret not in err.value.message
        # Anthropic and Gemini wire paths.
        r = complete(EvalModelConfig(protocol="anthropic", model="claude", **base), [
            {"role": "system", "content": "s"}, {"role": "user", "content": "hi"},
        ])
        assert r.text == "anthropic ok" and r.total_tokens == 5
        r = complete(EvalModelConfig(protocol="gemini", model="gemini-x", **base), [
            {"role": "system", "content": "s"}, {"role": "user", "content": "hi"},
        ])
        assert r.text == "gemini ok" and r.input_tokens == 2 and r.output_tokens == 4
        # Unreachable endpoint (connection error) and retry-free path.
        dead = EvalModelConfig(base_url="http://127.0.0.1:9/v1", api_key="sk-dead", model="m", timeout_s=0.5, max_retries=0)
        with pytest.raises(EvalModelError) as err:
            complete(dead, [{"role": "user", "content": "hi"}])
        assert "连接模型端点失败" in err.value.message
    reset_settings()


def test_sandbox_and_verifier_helper_edges():
    assert _caesar("AZaz", 1) == "BAba"
    with pytest.raises(ValueError):
        select_tasks(["math"], "bogus")
    with pytest.raises(SandboxError):
        run_readonly_sql("CREATE TABLE t(x)", "", "")
    with pytest.raises(SandboxError):
        run_readonly_sql("CREATE TABLE t(x)", "", ";;;")
    assert run_readonly_sql("CREATE TABLE t(x)", "", "SELECT * FROM t") == []
    with pytest.raises(SandboxError):
        run_readonly_sql("CREATE TABLE t(x)", "INSERT INTO t VALUES (1),(2)", "SELECT * FROM t", max_rows=1)
    with pytest.raises(SandboxError):
        run_readonly_sql("CREATE TABLE t(x)", "", "SELECT nope FROM t")
    with pytest.raises(SandboxError):
        run_readonly_sql(
            "CREATE TABLE t(x)",
            "",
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

    tasks = {task.id: task for task in build_all_tasks(11)}
    sql_task = tasks["sql-top-customers"]
    assert not verify(sql_task, "").passed
    bad_expected = replace(sql_task, verifier={**sql_task.verifier, "expectedSql": "SELECT nope"})
    result = verify(bad_expected, "SELECT 1")
    assert not result.passed and "预期结果计算失败" in result.detail
    unordered = replace(sql_task, verifier={**sql_task.verifier, "ordered": False})
    reversed_sql = "SELECT * FROM (" + sql_task.verifier["expectedSql"] + ") ORDER BY total_amount ASC"
    assert verify(unordered, "```sql\n" + reversed_sql + "\n```").passed
    assert not verify(unordered, "SELECT 'a' UNION ALL SELECT 'b' UNION ALL SELECT 'c'").passed
    # CSV without fences / wrong header / missing numbers
    csv_task = tasks["office-budget-csv"]
    good_csv = (
        "item,qty,unit_price,subtotal\n"
        "笔记本电脑保护套,2,39.50,79.00\n"
        "机械键盘,1,329.00,329.00\n"
        "USB-C 扩展坞,3,129.00,387.00\n"
        "TOTAL,,,795.00"
    )
    assert verify(csv_task, good_csv).passed
    assert not verify(csv_task, "x,y,z,w\n1,2,3,4").passed
    assert not verify(csv_task, "item,qty,unit_price,subtotal\nA,2,1,2").passed
    assert not verify(csv_task, "item,qty,unit_price,subtotal\n笔记本电脑保护套,x,39.50,79.00\n机械键盘,1,329.00,329.00\nUSB-C 扩展坞,3,129.00,387.00\nTOTAL,,,795.00").passed
    # Action items structure branches
    action_task = tasks["office-action-items"]
    assert not verify(action_task, "{}").passed
    assert not verify(action_task, "[]").passed
    assert not verify(action_task, json.dumps([{"owner": "林晓", "task": "安全评测任务集", "due": "2027-01-09"}, {"owner": "周远", "task": "上线榜单页面", "due": "2027-01-12"}], ensure_ascii=False)).passed
    # Unknown verifier kind, broken verifier config, short HTML
    assert "未知验证器" in verify(replace(tasks["math-algebra"], verifier={"kind": "bogus"}), "x").detail
    assert "验证器异常" in verify(replace(tasks["math-algebra"], verifier={"kind": "numeric"}), "ANSWER: 1").detail
    web_task = tasks["web-landing"]
    assert not verify(web_task, "too short").passed
    assert not verify(tasks["agent-weather-forecast"], "```json\n{bad\n```").passed
    assert verify(tasks["office-spreadsheet-formula"], '{"d2_formula": "=b2 * c2", "total": 1580}').passed
    assert not verify(tasks["math-tank-fill"], "ANSWER: abc").passed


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
    math_task = next(t for t in build_all_tasks(5) if t.id == "math-tank-fill")
    algebra_task = next(t for t in build_all_tasks(5) if t.id == "math-algebra")
    web_task = next(t for t in build_all_tasks(5) if t.id == "web-landing")

    assert runner._task_cost({"price_input_per_mtok": None, "price_output_per_mtok": None}, 1, 2) is None
    assert runner._task_cost(model_row, None, None) is None
    assert runner._task_cost({"price_input_per_mtok": 2.0, "price_output_per_mtok": None}, 1_000_000, None) == 2.0
    assert runner._task_cost({"price_input_per_mtok": None, "price_output_per_mtok": 4.0}, 0, 1_000_000) == 4.0

    # No runId / missing run / finished run are no-ops.
    runner.run_eval_job(db, {})
    runner.run_eval_job(db, {"runId": "er_missing"})
    done = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v1")
    store.finish_run(db, done["runId"])
    runner.run_eval_job(db, {"runId": done["runId"]})
    assert store.get_run_internal(db, done["runId"])["status"] == "completed"

    # Missing model row -> failed run.
    gone = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v1")
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM eval_models WHERE model_id = ?", (model["modelId"],))
    conn.commit()
    conn.close()
    runner.run_eval_job(db, {"runId": gone["runId"]})
    assert store.get_run_internal(db, gone["runId"])["status"] == "failed"
    assert "模型配置不存在" in store.get_run_internal(db, gone["runId"])["error"]

    # Recreate model for further branches.
    model = store.create_model(
        db, owner="local", name="Runner2", base_url="http://127.0.0.1:9/v1", model="m", protocol="openai",
        api_key_enc=cipher.seal("sk-runner-secret"), key_fingerprint=fingerprint("sk-runner-secret"),
    )
    archived = store.create_run(db, owner="local", model=store.get_model_internal(db, model["modelId"]), tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v1")
    store.archive_model(db, model["modelId"], "local")
    runner.run_eval_job(db, {"runId": archived["runId"]})
    assert store.get_run_internal(db, archived["runId"])["status"] == "failed"

    # Cipher disabled -> failed.
    model = store.create_model(
        db, owner="local", name="Runner3", base_url="http://127.0.0.1:9/v1", model="m", protocol="openai",
        api_key_enc=cipher.seal("sk-runner-secret"), key_fingerprint=fingerprint("sk-runner-secret"),
    )
    model_row = store.get_model_internal(db, model["modelId"])
    no_key_run = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v1")
    monkeypatch.delenv("MELEE_SECRET_KEY", raising=False)
    reset_settings()
    runner.run_eval_job(db, {"runId": no_key_run["runId"]})
    assert store.get_run_internal(db, no_key_run["runId"])["status"] == "failed"
    assert "MELEE_SECRET_KEY" in store.get_run_internal(db, no_key_run["runId"])["error"]
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    reset_settings()
    # Invalid ciphertext now cannot be decrypted with the new key -> failed run.
    bad_key_run = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v1")
    runner.run_eval_job(db, {"runId": bad_key_run["runId"]})
    assert store.get_run_internal(db, bad_key_run["runId"])["status"] == "failed"
    assert "解密失败" in store.get_run_internal(db, bad_key_run["runId"])["error"]

    # Fresh key/model for snapshot/error/fatal/retry cases.
    cipher = cipher_from_env()
    model = store.create_model(
        db, owner="local", name="Runner4", base_url="http://127.0.0.1:9/v1", model="m", protocol="openai",
        api_key_enc=cipher.seal("sk-runner-secret"), key_fingerprint=fingerprint("sk-runner-secret"),
        price_input_per_mtok=2.0, price_output_per_mtok=4.0,
    )
    model_row = store.get_model_internal(db, model["modelId"])

    # Invalid snapshot -> task error, run still completes.
    broken = store.create_run(db, owner="local", model=model_row, tasks=[{"id": "bad", "track": "math", "title": "bad"}], tracks=["math"], profile="quick", seed=5, suite_version="eval-v1")
    runner.run_eval_job(db, {"runId": broken["runId"]})
    detail = store.get_run_detail(db, broken["runId"])
    assert detail["status"] == "completed" and detail["results"][0]["status"] == "error" and "任务快照无效" in detail["results"][0]["error"]

    # Non-fatal model error: task error, run completes.
    nonfatal = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v1")
    monkeypatch.setattr(runner, "complete", lambda *a, **k: (_ for _ in ()).throw(EvalModelError("temporary outage", status=None)))
    runner.run_eval_job(db, {"runId": nonfatal["runId"]})
    detail = store.get_run_detail(db, nonfatal["runId"])
    assert detail["status"] == "completed" and detail["results"][0]["status"] == "error" and "temporary outage" in detail["results"][0]["error"]

    # Fatal model error: task error + run failed.
    fatal = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot(), algebra_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v1")
    monkeypatch.setattr(runner, "complete", lambda *a, **k: (_ for _ in ()).throw(EvalModelError("unauthorized", status=401)))
    runner.run_eval_job(db, {"runId": fatal["runId"]})
    detail = store.get_run_detail(db, fatal["runId"])
    assert detail["status"] == "failed" and "unauthorized" in detail["error"]
    assert detail["results"][0]["status"] == "error" and detail["results"][1]["status"] == "pending"

    # Retry idempotency: existing finished result skipped; second task runs and cost is computed.
    calls: list[dict[str, Any]] = []

    def fake_complete(config, messages, *, max_tokens=None, client=None):
        calls.append({"maxTokens": max_tokens, "prompt": messages[-1]["content"]})
        return CompletionResult(text="ANSWER: 34", input_tokens=100, output_tokens=50, total_tokens=150, elapsed_ms=12)

    monkeypatch.setattr(runner, "complete", fake_complete)
    resumed = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot(), web_task.snapshot(), algebra_task.snapshot()], tracks=["math", "web"], profile="quick", seed=5, suite_version="eval-v1")
    store.save_result(db, resumed["runId"], "math-tank-fill", status="done", score=1.0, passed=True, output="frozen output", check={"detail": "kept", "checks": []})
    runner.run_eval_job(db, {"runId": resumed["runId"]})
    detail = store.get_run_detail(db, resumed["runId"])
    assert detail["status"] == "completed"
    by_id = {item["taskId"]: item for item in detail["results"]}
    assert by_id["math-tank-fill"]["output"] == "frozen output"
    assert by_id["math-algebra"]["passed"] is True and by_id["math-algebra"]["costUsd"] == pytest.approx(0.0004)
    assert by_id["web-landing"]["status"] == "done"
    assert len(calls) == 2 and all(call["maxTokens"] == 4096 for call in calls)

    # Usage-less priced call keeps cost null.
    def no_usage(config, messages, *, max_tokens=None, client=None):
        return CompletionResult(text="ANSWER: 4.5", input_tokens=None, output_tokens=None, total_tokens=None, elapsed_ms=5)

    monkeypatch.setattr(runner, "complete", no_usage)
    no_usage_run = store.create_run(db, owner="local", model=model_row, tasks=[math_task.snapshot()], tracks=["math"], profile="quick", seed=5, suite_version="eval-v1")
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
        store.create_run(db, owner="alice", model=model, tasks=[], tracks=[], profile="quick", seed=1, suite_version="eval-v1")
    assert store.get_run_detail(db, "missing") is None
    assert store.get_run_snapshot(db, "missing") == []
    assert store.published_run_for(db, "missing") is None
    tasks = build_all_tasks(3)
    task = next(t for t in tasks if t.id == "math-tank-fill")
    run = store.create_run(db, owner="alice", model=model, tasks=[task.snapshot()], tracks=["math"], profile="quick", seed=3, suite_version="eval-v1")
    run_id = run["runId"]
    with pytest.raises(store.EvaluationStoreError):
        store.publish_run(db, run_id, "alice")  # queued/not completed
    assert store.list_runs(db) and store.list_runs(db, owner="alice") and store.list_runs(db, owner="bob") == []
    # Corrupted JSON columns degrade safely instead of crashing readers.
    conn = store.connect_eval(db)
    conn.execute("UPDATE eval_runs SET tracks = '{broken', snapshot = '{broken' WHERE run_id = ?", (run_id,))
    conn.execute("UPDATE eval_results SET check_json = '{broken' WHERE run_id = ?", (run_id,))
    conn.commit()
    conn.close()
    detail = store.get_run_detail(db, run_id)
    assert detail["tracks"] == [] and detail["results"][0]["checks"] == [] and detail["results"][0]["detail"] == ""
    assert store.get_run_snapshot(db, run_id) == []

    # Leaderboard attempts else-branch (new run lower than the best), unknown track rows ignored.
    def public_run(task_ids: list[str], scores: dict[str, float]) -> str:
        full = store.create_run(
            db, owner="alice", model=model,
            tasks=[next(t for t in tasks if t.id == tid).snapshot() for tid in task_ids],
            tracks=list(dict.fromkeys(next(t for t in tasks if t.id == tid).track for tid in task_ids)),
            profile="quick", seed=3, suite_version="eval-v1", public=True,
        )
        for tid in task_ids:
            store.save_result(db, full["runId"], tid, status="done", score=scores[tid], passed=scores[tid] >= 1.0,
                              elapsed_ms=10, output="x", check={"detail": "ok", "checks": []}, input_tokens=1, output_tokens=1, cost_usd=0.01)
        store.finish_run(db, full["runId"])
        return full["runId"]

    public_run(["cyber-caesar"], {"cyber-caesar": 1.0})
    public_run(["cyber-caesar"], {"cyber-caesar": 0.5})  # lower -> attempts increments without replacing best
    ghost = public_run(["math-tank-fill", "math-algebra"], {"math-tank-fill": 1.0, "math-algebra": 1.0})
    conn = store.connect_eval(db)
    conn.execute("UPDATE eval_results SET track = 'ghost' WHERE run_id = ? AND task_id = 'math-algebra'", (ghost,))
    conn.commit()
    conn.close()
    board = store.leaderboard(db, track="cyber")
    entry = board["entries"][0]
    assert entry["tracks"]["cyber"]["score"] == 100.0 and entry["tracks"]["cyber"]["attempts"] == 2
    math_board = store.leaderboard(db, track="math")
    assert math_board["entries"][0]["tracks"]["math"]["total"] == 1  # ghost track row ignored


def test_eval_route_edges(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", generate_key())
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=False)
    try:
        assert client.get("/eval/tasks").json()["count"] == 24
        assert client.delete("/eval/models/em_missing").status_code == 404
        assert client.get("/eval/runs/er_missing").status_code == 404
        model = client.post("/eval/models", json={
            "name": "Edge", "baseUrl": "http://127.0.0.1:1/v1", "model": "m", "apiKey": "sk-edge-secret",
        }).json()
        model_id = model["modelId"]
        assert client.post("/eval/runs", json={"modelId": model_id, "tracks": ["ghost"]}).status_code == 400
        assert client.post("/eval/runs", json={"modelId": model_id, "taskIds": ["ghost-task"]}).status_code == 400
        # queued run detail includes pending results
        created = client.post("/eval/runs", json={"modelId": model_id, "tracks": ["math"], "profile": "quick", "seed": 1})
        assert created.status_code == 201
        # Probe generic exception path is returned as a safe JSON error.
        from services.match.routes import eval as eval_route

        monkeypatch.setattr(eval_route, "probe", lambda config: (_ for _ in ()).throw(RuntimeError("boom")))
        generic = client.post(f"/eval/models/{model_id}/test").json()
        assert generic == {"ok": False, "error": "模型连通性测试失败"}
        # Corrupt ciphertext returns a decryption error instead of raising.
        conn = sqlite3.connect(str(Path(tmp_path) / "match.db"))
        conn.execute("UPDATE eval_models SET api_key_enc = 'enc:v1:garbage' WHERE model_id = ?", (model_id,))
        conn.commit()
        conn.close()
        bad = client.post(f"/eval/models/{model_id}/test").json()
        assert bad["ok"] is False and "解密失败" in bad["error"]
        # Missing server key makes the test endpoint report a useful error.
        monkeypatch.delenv("MELEE_SECRET_KEY", raising=False)
        reset_settings()
        nokey = client.post(f"/eval/models/{model_id}/test").json()
        assert nokey["ok"] is False and "MELEE_SECRET_KEY" in nokey["error"]
    finally:
        stop_inline_worker()
        reset_settings()
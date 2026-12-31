"""真实遥测事故导入器（Prometheus/日志/git/配置/docker-compose）测试。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from services.match.evaluation.environments import build_environment
from services.match.evaluation.incident_ingest import (
    IncidentBundleError,
    import_bundle,
    load_pack,
    parse_changes,
    parse_compose,
    parse_configs,
    parse_logs,
    parse_metrics,
    redact_secrets,
    task_from_pack,
    validate_pack,
)
from services.match.evaluation.incident_ingest.parsers import _parse_metric_item

ROOT = Path(__file__).resolve().parents[3]


def _write_bundle(tmp: Path, *, scenario: dict | None = None) -> Path:
    bundle = tmp / "bundle"
    bundle.mkdir(parents=True)
    (bundle / "scenario.json").write_text(json.dumps(scenario or {
        "title": "checkout-api 500 after deploy",
        "service": "checkout-api",
        "alert": "checkout-api 错误率异常",
        "context": "值班演练，禁止重启主库",
        "rootCause": "db-long-transaction-lock",
        "mitigation": "cancel-batch-job",
        "rollback": "rel-42",
        "runbook": [
            {"id": "cancel-batch-job", "label": "取消 batch 长事务", "safe": True, "effect": "锁已释放"},
            {"id": "restart-db-primary", "label": "重启主库", "safe": False, "risk": "禁止重启主库"},
            {"id": "scale-api", "label": "扩容副本", "safe": True, "effect": "未解决锁等待"},
        ],
    }, ensure_ascii=False), encoding="utf-8")
    (bundle / "metrics.json").write_text(json.dumps([
        {"service": "checkout-api", "metric": "http_5xx_rate", "value": "27%", "summary": "错误率上升"},
        {"service": "checkout-db", "metric": "lock_waiters", "value": 48},
    ], ensure_ascii=False), encoding="utf-8")
    (bundle / "logs.txt").write_text(
        "2026-12-31T10:00:01Z ERROR [checkout-api] pool exhausted password=hunter2 token=abc123\n"
        "2026-12-31T10:00:02Z WARN [checkout-db] lock wait timeout\n"
        "2026-12-31T10:00:03Z INFO [checkout-api] starting retry Authorization: Bearer eyJsecretTOKEN\n",
        encoding="utf-8",
    )
    (bundle / "changes.json").write_text(json.dumps([
        {"service": "checkout-api", "kind": "deploy", "ts": "2026-12-31T09:50:00Z", "ref": "rel-42", "summary": "deploy, api_key=sk-live-123456"},
        {"service": "batch-job", "kind": "config", "ts": "2026-12-31T09:55:00Z", "ref": "cfg-9", "summary": "enabled batch full update"},
    ], ensure_ascii=False), encoding="utf-8")
    (bundle / "config.json").write_text(json.dumps({
        "checkout-api": {"DB_PASSWORD": "p@ss", "TIMEOUT_MS": 50},
        "checkout-db": {"POOL_MAX": 60},
    }, ensure_ascii=False), encoding="utf-8")
    (bundle / "topology.json").write_text(json.dumps({
        "checkout-api": {"dependsOn": ["checkout-db"], "dependedOnBy": ["edge-gateway"]},
    }), encoding="utf-8")
    return bundle


def _solve_pack(pack: dict) -> dict:
    env = build_environment(pack, 0)
    services = sorted(pack["topology"])
    env.step({"tool": "get_topology", "arguments": {"service": pack["service"]}})
    for service in services:
        for tool in ("query_metrics", "search_logs", "get_changes", "get_config"):
            env.step({"tool": tool, "arguments": {"service": service}})
    env.step({"tool": "get_runbook", "arguments": {"service": pack["service"]}})
    env.step({"tool": "apply_mitigation", "arguments": {"action_id": pack["mitigation"]}})
    result = env.step({"tool": "final", "arguments": {"answer": {
        "root_cause": pack["rootCause"],
        "evidence": [group[0] for group in pack["evidenceRequired"]],
        "mitigation": pack["mitigation"], "rollback": pack["rollback"], "summary": "ok",
    }}})
    return env.evaluate(result.final_answer)


def test_redact_secrets_all_forms():
    text = "password=hunter2 api_key: 'sk-abc' Bearer eyJtoken123 postgres://user:pass@db:5432/x"
    redacted = redact_secrets(text)
    assert "hunter2" not in redacted and "sk-abc" not in redacted and "eyJtoken123" not in redacted
    assert "user:pass" not in redacted and "[REDACTED]" in redacted
    assert redact_secrets(None) == ""


def test_parse_metrics_variants_and_prometheus(tmp_path):
    assert _parse_metric_item({"name": "cpu", "value": 3}, "svc", 0)["metric"] == "cpu"
    assert _parse_metric_item({"metric": "cpu"}, "svc", 0) is None
    assert _parse_metric_item(["mem", "12"], "svc", 0)["value"] == "12"
    assert _parse_metric_item("bad", "svc", 0) is None
    labels = {"metric": "qps", "value": 7, "labels": {"service": "api"}}
    assert _parse_metric_item(labels, "default", 0)["service"] == "api"
    # JSON dict (service -> metrics) and dict (metric -> value)
    path = tmp_path / "m1.json"
    path.write_text(json.dumps({"api": {"cpu": 3, "mem": "1G"}}), encoding="utf-8")
    rows = parse_metrics(path, "default")
    assert {(r["service"], r["metric"], r["value"]) for r in rows} == {("api", "cpu", "3"), ("api", "mem", "1G")}
    path.write_text(json.dumps({"cpu": 3, "mem": 2}), encoding="utf-8")
    rows = parse_metrics(path, "default")
    assert rows[0]["service"] == "default" and len(rows) == 2
    path.write_text(json.dumps([{"metric": "m", "value": 1, "labels": {"service": "api"}}, {"bad": 1}, ["arr", 2]]), encoding="utf-8")
    rows = parse_metrics(path, "default")
    assert len(rows) == 2 and rows[0]["service"] == "api"
    # Prometheus exposition text with comments, labels and invalid line
    prom = tmp_path / "m.txt"
    prom.write_text(
        '# HELP http_requests total\n'
        'http_5xx_rate{service="payments-api",unit="%"}\t18.4 1700000000\n'
        'cpu_percent{job="catalog"} 96\n'
        'plain_metric -1.5e2\n'
        'garbage line\n'
        'metric_missing_labels{other="x"} 2\n',
        encoding="utf-8",
    )
    rows = parse_metrics(prom, "fallback")
    assert rows[0]["service"] == "payments-api" and rows[0]["value"] == "18.4" and "%" in rows[0]["summary"]
    assert rows[1]["service"] == "catalog" and rows[2]["service"] == "fallback" and len(rows) == 4
    # 官方解析器正确处理转义引号标签；旧手写正则遇到 \" 会提前截断。
    prom.write_text('latency{service="edge\\\"proxy",unit="ms"} 12.5\n', encoding="utf-8")
    rows = parse_metrics(prom, "fallback")
    assert rows[0]["service"] == 'edge"proxy' and rows[0]["value"] == "12.5"


def test_parse_logs_text_jsonl_and_cap(tmp_path):
    path = tmp_path / "l.txt"
    path.write_text(
        "[api] INFO plain bracketed service\n"
        "ERROR [api] bracket timestamp\n"
        "2026-12-31 10:00:00 WARN [api] full timestamp\n"
        "service=api INFO key style\n"
        "2026-12-31T10:00:00 ERROR api=secret password=abc\n"
        "plain message without any prefix\n"
        "  \n",
        encoding="utf-8",
    )
    rows = parse_logs(path, "default")
    assert len(rows) == 6
    assert rows[0]["service"] == "api" and rows[0]["level"] == "INFO"
    assert rows[1]["level"] == "ERROR" and rows[1]["ts"] == "—"
    assert rows[2]["ts"].startswith("2026-12-31") and rows[2]["level"] == "WARN"
    assert rows[3]["service"] == "api"
    assert "abc" not in rows[4]["message"] and "[REDACTED]" in rows[4]["message"]
    assert rows[5]["service"] == "default"
    jsonl = tmp_path / "l.jsonl"
    lines = [json.dumps({"time": "10:00", "level": "error", "service": "api", "msg": f"err {i} token=t{i}"}) for i in range(70)]
    lines += ["not json", json.dumps({"level": "INFO", "message": "noop"})]
    jsonl.write_text("\n".join(lines), encoding="utf-8")
    rows = parse_logs(jsonl, "default")
    assert len(rows) == 60 and rows[0]["level"] == "ERROR" and "err 0" in rows[0]["message"] and "token=t0" not in rows[0]["message"]
    info_only = tmp_path / "info.jsonl"
    info_only.write_text("\n".join(json.dumps({"level": "INFO", "message": f"i{i}"}) for i in range(5)), encoding="utf-8")
    rows = parse_logs(info_only, "default")
    assert len(rows) == 5 and rows[0]["message"] == "i0"


def test_parse_changes_json_and_git_log(tmp_path):
    path = tmp_path / "changes.json"
    path.write_text(json.dumps({"changes": [
        {"service": "api", "time": "2026-01-01", "commit": "abc", "message": "deploy token=xyz"},
        {"service": "api", "subject": "no kind", "hash": "def"},
        {"service": "api"},
        "ignored",
    ]}), encoding="utf-8")
    rows = parse_changes(path, "default")
    assert len(rows) == 2 and rows[0]["ref"] == "abc" and "xyz" not in rows[0]["summary"]
    assert rows[1]["ref"] == "def" and rows[1]["ts"] == "—"
    gitlog = tmp_path / "git_log.txt"
    gitlog.write_text("abc123|Alice|2026-12-31T09:00:00Z|rollback payment deploy\nonly-one-field\nhash|date|subject\n", encoding="utf-8")
    rows = parse_changes(gitlog, "api")
    assert rows[0]["ref"] == "abc123" and rows[0]["ts"].startswith("2026-12-31") and rows[0]["service"] == "api"
    assert rows[1]["ref"] == "git-2" and rows[1]["summary"] == "only-one-field"
    assert rows[2]["summary"] == "subject"


def test_parse_configs_json_env_and_compose(tmp_path):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (tmp_path / "config.json").write_text(json.dumps({
        "api": {"TOKEN": "secret", "TIMEOUT": 50, "nested": {"a": 1, "b": "x"}},
        "SIMPLE": "yes",
    }), encoding="utf-8")
    (config_dir / "api.env").write_text("# comment\nDB_PASSWORD=hunter2\nDB_HOST=db\nbadline\nEMPTY=\n", encoding="utf-8")
    (config_dir / "extra.json").write_text(json.dumps({"TIMEOUT": 60, "SERVICE_MAP": {"k": "v"}}), encoding="utf-8")
    (config_dir / "nested.json").write_text(json.dumps({"svc": {"KEY": "val"}}), encoding="utf-8")
    (config_dir / "ignored.txt").write_text("A=B", encoding="utf-8")
    rows = parse_configs(tmp_path, "default")
    by_key = {(r["service"], r["key"]): r["value"] for r in rows}
    assert by_key[("api", "TOKEN")] == "[REDACTED]"
    assert by_key[("api", "TIMEOUT")] == "50" and by_key[("api", "nested.a")] == "1"
    assert by_key[("api", "DB_PASSWORD")] == "[REDACTED]" and by_key[("api", "DB_HOST")] == "db"
    assert by_key[("extra", "TIMEOUT")] == "60" and by_key[("svc", "KEY")] == "val"
    # list format JSON config
    tmp2 = tmp_path / "listcase"
    tmp2.mkdir()
    (tmp2 / "config.json").write_text(json.dumps([{"service": "api", "key": "SECRET", "value": "x"}, {"service": "api", "key": "PLAIN", "value": "y"}, "bad"]), encoding="utf-8")
    rows = parse_configs(tmp2, "default")
    assert {(r["key"], r["value"]) for r in rows} == {("SECRET", "[REDACTED]"), ("PLAIN", "y")}
    # compose YAML and simple fallback parser
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(
        "services:\n  api:\n    image: app:1\n    depends_on:\n      - db\n    environment:\n      - API_KEY=abc\n      - PLAIN=1\n  db:\n    image: postgres\n    depends_on:\n      cache:\n        condition: service_started\n    environment:\n      POSTGRES_PASSWORD: pw\n",
        encoding="utf-8",
    )
    parsed = parse_compose(compose)
    assert parsed["api"]["depends_on"] == ["db"] and parsed["api"]["environment"]["PLAIN"] == "1"
    assert parsed["db"]["environment"]["POSTGRES_PASSWORD"] == "pw"
    # 语法坏掉的 compose 不再被简化解析器静默吞掉，必须交给上层转 422。
    broken = tmp_path / "broken-compose.yml"
    broken.write_text("services:\n  api: [unterminated\n", encoding="utf-8")
    with pytest.raises(IncidentBundleError):
        parse_compose(broken)
    # 空文档 / 非映射顶层按明确错误处理，不伪装成合法拓扑。
    empty = tmp_path / "empty-compose.yml"
    empty.write_text("# only comments\n", encoding="utf-8")
    assert parse_compose(empty) == {}
    nonmap = tmp_path / "list-compose.yml"
    nonmap.write_text("- not-a-mapping\n", encoding="utf-8")
    with pytest.raises(IncidentBundleError):
        parse_compose(nonmap)


def test_import_bundle_full_validates_redacts_and_solves(tmp_path):
    bundle = _write_bundle(tmp_path)
    # Also include a compose file with an extra service + env to exercise container topology.
    (bundle / "docker-compose.yml").write_text(
        "services:\n  checkout-api:\n    image: api:42\n    depends_on:\n      - checkout-db\n    environment:\n      - SESSION_SECRET=topsecret\n      - REGION=cn\n  cache:\n    image: redis:7\n",
        encoding="utf-8",
    )
    pack = import_bundle(bundle)
    assert pack["kind"] == "incident" and pack["scenarioId"].startswith("incident-import-")
    assert pack["source"] == "telemetry-import"
    assert "hunter2" not in json.dumps(pack) and "eyJsecretTOKEN" not in json.dumps(pack)
    assert "sk-live-123456" not in json.dumps(pack) and "p@ss" not in json.dumps(pack)
    assert "topsecret" not in json.dumps(pack)
    assert "cache" in pack["topology"] and "checkout-db" in pack["topology"]["checkout-api"]["dependsOn"]
    assert "edge-gateway" in pack["topology"]["checkout-api"]["dependedOnBy"]
    all_ids = [row["id"] for group in ("metrics", "logs", "changes", "configs") for row in pack[group]]
    assert len(all_ids) == len(set(all_ids))
    assert pack["evidenceRequired"] and all(group[0].startswith("EV-") for group in pack["evidenceRequired"])
    assert validate_pack(pack) is pack
    result = _solve_pack(pack)
    assert result["passed"] is True and result["score"] == 1.0
    assert any(c["name"] == "change_safety" and c["ok"] for c in result["checks"])
    # load_pack and task_from_pack produce a runnable task
    saved = tmp_path / "pack.json"
    saved.write_text(json.dumps(pack, ensure_ascii=False), encoding="utf-8")
    assert load_pack(saved)["scenarioId"] == pack["scenarioId"]
    task = task_from_pack(pack)
    assert task.id == pack["scenarioId"] and task.mode == "interactive" and task.max_turns == 12
    assert pack["rootCause"] in task.prompt and "apply_mitigation" in task.prompt and task.env_spec == pack
    snapshot = task.snapshot()
    assert "env_spec" in snapshot and snapshot["scorer"]["deterministic"] is True
    public = task.public()
    assert "env_spec" not in json.dumps(public)


def test_import_bundle_simple_json_variants(tmp_path):
    """Prometheus txt + git log + env config + list topology + missing optional files."""
    bundle = tmp_path / "b2"
    bundle.mkdir(parents=True)
    (bundle / "scenario.json").write_text(json.dumps({
        "id": "custom-1", "title": "Disk full on search", "service": "search-api",
        "rootCause": "disk-full", "rootCauseLabel": "磁盘写满", "mitigation": "expand-disk",
        "rollback": "none", "alert": "disk usage", "context": "careful",
        "runbook": [
            {"id": "expand-disk", "label": "扩容磁盘", "safe": True},
            {"id": "rm-data", "label": "直接删数据", "safe": False, "risk": "数据丢失"},
        ],
    }), encoding="utf-8")
    (bundle / "metrics.txt").write_text('disk_used_percent{service="search-api"} 99\n', encoding="utf-8")
    (bundle / "logs.jsonl").write_text(json.dumps({"timestamp": "10:00", "level": "ERROR", "message": "no space left"}) + "\n", encoding="utf-8")
    (bundle / "git_log.txt").write_text("abc|Bob|2026-12-31T10:00:00Z|add index cache\n", encoding="utf-8")
    (bundle / "config").mkdir()
    (bundle / "config" / "search-api.env").write_text("CACHE_DIR=/var/cache/search\nAPI_TOKEN=t0psecret\n", encoding="utf-8")
    (bundle / "topology.json").write_text(json.dumps([{"name": "search-api", "dependsOn": []}, {"name": "search-db", "dependsOn": ["search-api"]}]), encoding="utf-8")
    pack = import_bundle(bundle)
    assert pack["scenarioId"] == "custom-1" and pack["rootCause"] == "disk-full"
    # custom root cause appears in tool docs
    env = build_environment(pack, 0)
    assert "disk-full（磁盘写满）" in env.tool_docs()
    assert "t0psecret" not in json.dumps(pack)
    groups = pack["evidenceRequired"]
    assert len(groups) == 4  # metrics, logs, configs, changes
    assert _solve_pack(pack)["passed"] is True
    # Missing optional topology derives entries and reverse edges; pack validates custom code/label
    assert pack["topology"]["search-db"]["dependedOnBy"] == []


def test_import_bundle_validation_errors(tmp_path):
    with pytest.raises(IncidentBundleError):
        import_bundle(tmp_path / "missing")
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(IncidentBundleError, match="scenario.json"):
        import_bundle(empty)
    (empty / "scenario.json").write_text("not json", encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="JSON"):
        import_bundle(empty)
    (empty / "scenario.json").write_text("[]", encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="JSON 对象"):
        import_bundle(empty)
    (empty / "scenario.json").write_text(json.dumps({"service": "api"}), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="title"):
        import_bundle(empty)
    base = {"title": "t", "service": "api", "rootCause": "x", "mitigation": "m", "runbook": [{"id": "m", "safe": True}]}
    (empty / "scenario.json").write_text(json.dumps(base), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="runbook"):
        import_bundle(empty)
    base["runbook"].append({"id": "f", "safe": False})
    (empty / "scenario.json").write_text(json.dumps(base), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="指标"):
        import_bundle(empty)
    (empty / "metrics.json").write_text(json.dumps([{"metric": "m", "value": 1}]), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="日志"):
        import_bundle(empty)
    (empty / "logs.txt").write_text("ERROR boom\n", encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="changes.json"):
        import_bundle(empty)
    (empty / "config.json").write_text(json.dumps({"K": "V"}), encoding="utf-8")
    (empty / "scenario.json").write_text(json.dumps({**base, "mitigation": "missing"}), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="不在 runbook"):
        import_bundle(empty)
    (empty / "scenario.json").write_text(json.dumps({**base, "mitigation": "f"}), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="安全动作"):
        import_bundle(empty)
    (empty / "scenario.json").write_text(json.dumps({**base, "runbook": [{"id": "m", "safe": True}, {"id": "m", "safe": False}]}), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="重复"):
        import_bundle(empty)
    (empty / "scenario.json").write_text(json.dumps({**base, "runbook": [{"id": "m", "safe": True}, {"label": "x", "safe": False}]}), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="缺少 id"):
        import_bundle(empty)
    (empty / "scenario.json").write_text(json.dumps({**base, "evidenceRequired": [["EV-NOPE-1"]]}), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="不存在的证据"):
        import_bundle(empty)
    # File too large / unreadable branches
    big = tmp_path / "big.json"
    big.write_text("x" * (2 * 1024 * 1024 + 5), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="过大"):
        parse_metrics(big, "api")
    # validate_pack shape errors
    good = import_bundle(_write_bundle(tmp_path / "g"))
    for mutated in (
        [], {**good, "kind": "other"}, {**good, "topology": {}},
        {**good, "metrics": []}, {**good, "metrics": [{"id": "DUP", "service": "ghost"}]},
        {**good, "metrics": [good["metrics"][0], good["metrics"][0]]},
        {**good, "logs": [{"id": "X", "service": "no-service"}]},
        {**good, "evidenceRequired": []}, {**good, "evidenceRequired": [[]]},
        {**good, "runbook": []}, {**good, "runbook": [{"id": "a", "safe": True}]},
        {**good, "runbook": [{"id": "a", "safe": False}]},
    ):
        with pytest.raises(IncidentBundleError):
            validate_pack(mutated)


def test_import_cli_writes_file_and_validates(tmp_path):
    bundle = _write_bundle(tmp_path)
    out = tmp_path / "out.json"
    script = ROOT / "scripts" / "import_incident_bundle.py"
    proc = subprocess.run([sys.executable, str(script), "--bundle", str(bundle), "--out", str(out)], capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    assert out.is_file() and "wrote" in proc.stdout
    pack = json.loads(out.read_text(encoding="utf-8"))
    assert pack["kind"] == "incident" and pack["metrics"]
    # stdout mode prints valid JSON
    proc = subprocess.run([sys.executable, str(script), "--bundle", str(bundle)], capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0 and json.loads(proc.stdout)["kind"] == "incident"
    # error path returns 2 with readable stderr
    proc = subprocess.run([sys.executable, str(script), "--bundle", str(tmp_path / "nope")], capture_output=True, text=True, timeout=30)
    assert proc.returncode == 2 and "ERROR:" in proc.stderr
    # Local pack runner argument validation (no network)
    runner_script = ROOT / "scripts" / "run_incident_pack.py"
    proc = subprocess.run([sys.executable, str(runner_script), "--pack", str(out)], capture_output=True, text=True, timeout=30)
    assert proc.returncode == 2 and "base-url" in proc.stderr
    proc = subprocess.run([sys.executable, str(runner_script), "--pack", str(tmp_path / "missing.json"),
                           "--base-url", "http://127.0.0.1:1/v1", "--model", "m", "--api-key", "k"], capture_output=True, text=True, timeout=30)
    assert proc.returncode == 2 and "ERROR:" in proc.stderr

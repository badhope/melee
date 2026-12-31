"""v2.23.0 收口回归：建房失败补偿、赛季退配额、3D 会诊演播静态契约、真实遥测采集器。"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from services.match import api as api_module
from services.match import workqueue
from services.match.evaluation.incident_ingest import (
    IncidentBundleError,
    collect_bundle,
    import_bundle,
    task_from_pack,
)

from .support import make_client

ROOT = Path(__file__).resolve().parents[3]


# ---------- 聊天/任务队列：只清理未领取的 pending 任务 ----------


def test_discard_pending_only_removes_unclaimed_jobs(tmp_path):
    db = tmp_path / "jobs.db"
    pending_id = workqueue.enqueue(db, "audit", {"n": 1}, job_id="job-pending")
    claimed_id = workqueue.enqueue(db, "audit-claimed", {"n": 2}, job_id="job-claimed")
    claimed = workqueue.claim(db, "worker-a", ["audit-claimed"], lease_s=60)
    assert claimed is not None and claimed.job_id == claimed_id
    assert workqueue.discard_pending(db, pending_id) is True
    assert workqueue.get(db, pending_id) is None
    # 已领取（attempts>0 / running）的任务不能删，否则会把合法比赛从队列里抹掉。
    assert workqueue.discard_pending(db, claimed_id) is False
    assert workqueue.get(db, claimed_id) is not None
    assert workqueue.discard_pending(db, pending_id) is False


def _quota_used(client) -> int:
    return int(client.get("/quota").json()["matches"])


def _table_count(match_id: str, table: str) -> int:
    db = api_module.DB_PATH
    if not db.exists():
        return 0
    conn = sqlite3.connect(db)
    try:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
        if not exists:
            return 0
        row = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE match_id = ?", (match_id,)).fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def test_create_match_enqueue_failure_refunds_quota_and_cleans_half_match(client, monkeypatch):
    from services.match.routes import matches as matches_routes

    before = _quota_used(client)
    before_list = {item["id"] for item in client.get("/matches").json()["matches"]}
    captured: dict[str, str] = {}
    real_uuid = matches_routes.uuid.uuid4

    class _FixedUuid:
        hex = "abc123def4567890"

    monkeypatch.setattr(matches_routes.uuid, "uuid4", lambda: _FixedUuid())
    monkeypatch.setattr(matches_routes, "enqueue_match", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("queue offline")))
    try:
        response = client.post("/matches", json={
            "game": "twenty-questions", "seed": 7,
            "players": [{"id": "A"}, {"id": "B"}], "inlineWorker": False,
        })
    finally:
        monkeypatch.setattr(matches_routes.uuid, "uuid4", real_uuid)
    assert response.status_code == 503, response.text
    assert "入队失败" in response.text
    assert _quota_used(client) == before
    after_list = {item["id"] for item in client.get("/matches").json()["matches"]}
    assert after_list == before_list
    match_id = "m_abc123def456"
    captured["match_id"] = match_id
    assert _table_count(match_id, "matches") == 0
    assert _table_count(match_id, "events") == 0
    assert _table_count(match_id, "match_lineups") == 0
    assert workqueue.get(api_module.DB_PATH, f"job-{match_id}") is None


def test_create_match_lineup_link_failure_rolls_back_and_returns_503(client, monkeypatch):
    from services.match import lineups
    from services.match.routes import matches as matches_routes

    lineup_resp = client.post("/lineups", json={
        "name": "audit lineup", "game": "twenty-questions",
        "specs": [{"id": "A"}, {"id": "B"}],
    })
    assert lineup_resp.status_code == 201, lineup_resp.text
    lineup_id = lineup_resp.json()["lineupId"]
    before = _quota_used(client)

    class _FixedUuid:
        hex = "feedfacecafe0001"

    monkeypatch.setattr(matches_routes.uuid, "uuid4", lambda: _FixedUuid())
    monkeypatch.setattr(lineups, "link_match_lineup", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("lineup store locked")))
    response = client.post("/matches", json={
        "game": "twenty-questions", "seed": 8, "lineupId": lineup_id, "inlineWorker": False,
    })
    assert response.status_code == 503, response.text
    assert _quota_used(client) == before
    match_id = "m_feedfacecafe"
    assert _table_count(match_id, "matches") == 0
    assert _table_count(match_id, "events") == 0
    assert _table_count(match_id, "match_lineups") == 0
    assert workqueue.get(api_module.DB_PATH, f"job-{match_id}") is None


def test_create_match_commits_before_inline_worker_start(tmp_path, monkeypatch):
    """入队成功即提交：inline worker 启动失败只记日志，不回滚已入队比赛。"""
    from services.match.routes import matches as matches_routes

    client = make_client(tmp_path, monkeypatch, worker=False)
    try:
        before = _quota_used(client)
        monkeypatch.setattr(matches_routes, "ensure_inline_worker", lambda db_path: (_ for _ in ()).throw(RuntimeError("worker boot failed")))
        response = client.post("/matches", json={
            "game": "twenty-questions", "seed": 9,
            "players": [{"id": "A"}, {"id": "B"}], "inlineWorker": True,
        })
        assert response.status_code == 201, response.text
        body = response.json()
        assert _quota_used(client) == before + 1
        assert _table_count(body["matchId"], "matches") == 1
        job = workqueue.get(api_module.DB_PATH, body["jobId"])
        assert job is not None and job.status == "pending"
    finally:
        from services.match.worker import stop_inline_worker
        stop_inline_worker()


def test_season_run_generic_failure_refunds_precharged_quota(client, monkeypatch):
    from services.match.routes import season_routes

    created = client.post("/seasons", json={
        "seasonId": "s-audit", "name": "Audit season",
        "players": [{"id": "A"}, {"id": "B"}],
    })
    assert created.status_code == 201, created.text
    before = _quota_used(client)
    monkeypatch.setattr(season_routes, "run_season", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("runner crashed")))
    with pytest.raises(RuntimeError, match="runner crashed"):
        client.post("/seasons/s-audit/run")
    assert _quota_used(client) == before


# ---------- 真实遥测采集器 ----------


class _FakePrometheus(BaseHTTPRequestHandler):
    requests: list[dict] = []

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        return

    def do_GET(self):  # noqa: N802 - stdlib signature
        parsed = urlsplit(self.path)
        query = parse_qs(parsed.query).get("query", [""])[0]
        type(self).requests.append({
            "path": parsed.path, "query": query,
            "auth": self.headers.get("Authorization", ""),
        })
        if parsed.path != "/api/v1/query":
            self.send_response(404)
            self.end_headers()
            return
        if query == "http_error":
            self.send_response(503)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"error","error":"overloaded"}')
            return
        if query == "bad_json":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b"not-json")
            return
        if query == "failed_query":
            payload = {"status": "error", "error": "parse error password=hunter2"}
        elif query == "up":
            payload = {"status": "success", "data": {"resultType": "vector", "result": [
                {"metric": {"__name__": "up", "job": "checkout-api"}, "value": [1790000000, "1"]},
                {"metric": {"__name__": "up", "job": "checkout-db"}, "value": [1790000000, "1"]},
            ]}}
        elif query == "http_requests_total":
            payload = {"status": "success", "data": {"resultType": "matrix", "result": [
                {"metric": {"__name__": "http_requests_total", "service": "checkout-api"}, "values": [[1790000000, "10"], [1790000060, "12"]]},
            ]}}
        elif query == "scalar_metric":
            payload = {"status": "success", "data": {"resultType": "scalar", "result": [1790000060, "42"]}}
        elif query == "string_metric":
            payload = {"status": "success", "data": {"resultType": "string", "result": [1790000060, "healthy"]}}
        elif query == "unsupported":
            payload = {"status": "success", "data": {"resultType": "streams", "result": []}}
        else:
            payload = {"status": "success", "data": {"resultType": "vector", "result": []}}
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@pytest.fixture()
def fake_prometheus():
    _FakePrometheus.requests = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakePrometheus)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    try:
        yield f"http://{host}:{port}", _FakePrometheus.requests
    finally:
        server.shutdown()
        server.server_close()


def _write_sources(tmp: Path) -> dict[str, Path]:
    src = tmp / "src"
    src.mkdir()
    files: dict[str, Path] = {}
    files["log"] = src / "checkout.log"
    files["log"].write_text(
        "2026-12-31T10:00:01Z ERROR [checkout-api] pool exhausted password=hunter2 token=abc123\n"
        "2026-12-31T10:00:02Z WARN [checkout-db] lock wait timeout Authorization: Bearer eyJsecretTOKEN\n",
        encoding="utf-8",
    )
    files["config_env"] = src / "checkout.env"
    files["config_env"].write_text("DB_PASSWORD=hunter2\nAPI_KEY=sk-secret-123456\nTIMEOUT_MS=50\n", encoding="utf-8")
    files["config_json"] = src / "extra.json"
    files["config_json"].write_text(json.dumps({
        "checkout-api": {"SECRET_TOKEN": "tok-secret-99", "RETRIES": 3},
    }), encoding="utf-8")
    files["metrics"] = src / "metrics.json"
    files["metrics"].write_text(json.dumps([
        {"service": "checkout-db", "metric": "lock_waiters", "value": 48},
    ]), encoding="utf-8")
    files["changes"] = src / "changes.json"
    files["changes"].write_text(json.dumps([
        {"service": "checkout-api", "kind": "deploy", "ts": "2026-12-31T09:50:00Z", "ref": "rel-42",
         "summary": "deploy api_key=sk-live-123456 password=hunter2"},
    ]), encoding="utf-8")
    files["topology"] = src / "topology.json"
    files["topology"].write_text(json.dumps({
        "checkout-api": {"dependsOn": ["checkout-db"], "dependedOnBy": ["edge-gateway"]},
    }), encoding="utf-8")
    files["compose"] = src / "docker-compose.yml"
    files["compose"].write_text(
        "services:\n"
        "  checkout-api:\n"
        "    image: ghcr.io/example/checkout:rel-42\n"
        "    depends_on:\n"
        "      - checkout-db\n"
        "    environment:\n"
        "      DB_PASSWORD: hunter2\n"
        "      TIMEOUT_MS: '50'\n"
        "  checkout-db:\n"
        "    image: postgres:16\n",
        encoding="utf-8",
    )
    files["inspect"] = src / "inspect.json"
    files["inspect"].write_text(json.dumps([{
        "Name": "/checkout-api-1",
        "Config": {
            "Image": "ghcr.io/example/checkout:rel-42",
            "Env": ["DB_PASSWORD=hunter2", "TIMEOUT_MS=50", "API_KEY=sk-live-inspect"],
            "Labels": {
                "com.docker.compose.service": "checkout-api",
                "com.docker.compose.depends_on": "checkout-db",
            },
        },
        "NetworkSettings": {"Networks": {"melee_net": {}}},
    }]), encoding="utf-8")
    return files


def _init_git_repo(tmp: Path) -> Path:
    repo = tmp / "repo"
    repo.mkdir()
    env = {"GIT_AUTHOR_NAME": "Audit", "GIT_AUTHOR_EMAIL": "audit@example.com",
           "GIT_COMMITTER_NAME": "Audit", "GIT_COMMITTER_EMAIL": "audit@example.com"}
    import os
    full_env = {**os.environ, **env}
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, env=full_env)
    (repo / "app.txt").write_text("v1\n", encoding="utf-8")
    subprocess.run(["git", "add", "app.txt"], cwd=repo, check=True, env=full_env)
    subprocess.run(["git", "commit", "-q", "-m", "deploy checkout-api rel-42 password=hunter2"], cwd=repo, check=True, env=full_env)
    return repo


def test_collect_bundle_end_to_end_redacts_and_validates(tmp_path, fake_prometheus):
    base_url, requests_log = fake_prometheus
    files = _write_sources(tmp_path)
    repo = _init_git_repo(tmp_path) if shutil.which("git") else None
    out = tmp_path / "bundle"

    result = collect_bundle(
        out,
        title="checkout-api 500 after deploy",
        service="checkout-api",
        root_cause="db-long-transaction-lock",
        root_cause_label="长事务锁等待",
        mitigation="cancel-batch-job",
        rollback="rel-42",
        prometheus_url=base_url + "/?token=query-secret",
        prometheus_queries=("up", "http_requests_total", "scalar_metric", "string_metric"),
        prometheus_token="test-token-123",
        metrics_files=[files["metrics"]],
        log_files=[files["log"]],
        config_files=[files["config_env"], files["config_json"]],
        changes_files=[files["changes"]],
        git_repo=repo,
        compose_file=files["compose"],
        topology_file=files["topology"],
        inspect_files=[files["inspect"]],
    )

    assert result["outDir"] == str(out)
    assert result["taskId"]
    assert result["metrics"] > 0 and result["logs"] >= 1
    assert result["runbook"] >= 2

    # Prometheus 请求带了 Bearer，且每条 query 都真的打了。
    assert len(requests_log) == 4
    assert all(item["path"] == "/api/v1/query" for item in requests_log)
    assert all(item["auth"] == "Bearer test-token-123" for item in requests_log)
    assert {item["query"] for item in requests_log} == {"up", "http_requests_total", "scalar_metric", "string_metric"}

    metrics = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    metric_names = {item["metric"] for item in metrics}
    assert {"up", "http_requests_total", "scalar_metric", "string_metric", "lock_waiters"} <= metric_names
    assert any(item["service"] == "checkout-db" and item["metric"] == "up" for item in metrics)

    logs = (out / "logs.txt").read_text(encoding="utf-8")
    for secret in ("hunter2", "abc123", "eyJsecretTOKEN"):
        assert secret not in logs

    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    flat = json.dumps(config, ensure_ascii=False)
    for secret in ("hunter2", "sk-secret-123456", "tok-secret-99", "sk-live-inspect", "query-secret", "test-token-123"):
        assert secret not in flat
        assert secret not in (out / "collection.json").read_text(encoding="utf-8")
    assert any(item["service"] == "checkout-api" and item["key"] == "image" for item in config)
    assert any(item["service"] == "checkout-api" and item["key"] == "DB_PASSWORD" for item in config)

    topology = json.loads((out / "topology.json").read_text(encoding="utf-8"))
    assert "checkout-api" in topology and "checkout-db" in topology
    assert "checkout-db" in topology["checkout-api"]["dependsOn"]

    changes = json.loads((out / "changes.json").read_text(encoding="utf-8"))
    assert changes and all("hunter2" not in json.dumps(item) and "sk-live" not in json.dumps(item) for item in changes)
    if repo is not None:
        assert any("deploy checkout-api rel-42" in item.get("summary", "") or "rel-42" in item.get("ref", "") for item in changes)

    collection = json.loads((out / "collection.json").read_text(encoding="utf-8"))
    assert collection["collectedAt"]
    assert {source["type"] for source in collection["sources"]} >= {
        "prometheus", "metrics-file", "log", "config", "changes", "topology", "compose", "inspect-file",
    }
    endpoint = next(source["endpoint"] for source in collection["sources"] if source["type"] == "prometheus")
    assert endpoint == base_url + "/"

    # 输出包能过官方导入器与题目适配器，且环境可执行。
    pack = import_bundle(out)
    task = task_from_pack(pack)
    assert task.id == result["taskId"]
    assert pack["service"] == "checkout-api"
    assert pack["mitigation"] == "cancel-batch-job"

    # 输出目录非空必须拒绝，且不碰已有文件。
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    with pytest.raises(IncidentBundleError, match="为空"):
        collect_bundle(
            out, title="t", service="checkout-api", root_cause="c", mitigation="cancel-batch-job",
            metrics_files=[files["metrics"]], log_files=[files["log"]],
        )
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before


def test_collect_bundle_failure_cleans_staging_and_rejects_bad_inputs(tmp_path, fake_prometheus):
    files = _write_sources(tmp_path)
    base_url, _ = fake_prometheus
    out = tmp_path / "bundle-fail"
    parent = tmp_path

    with pytest.raises(IncidentBundleError):
        collect_bundle(
            out, title="t", service="checkout-api", root_cause="c", mitigation="cancel-batch-job",
            prometheus_url=base_url, prometheus_queries=("http_error",), log_files=[files["log"]],
        )
    assert not out.exists()
    assert not list(parent.glob(".melee-collect-*"))

    with pytest.raises(IncidentBundleError, match="JSON"):
        collect_bundle(
            out, title="t", service="checkout-api", root_cause="c", mitigation="cancel-batch-job",
            prometheus_url=base_url, prometheus_queries=("bad_json",), log_files=[files["log"]],
        )
    assert not out.exists()

    with pytest.raises(IncidentBundleError):
        collect_bundle(
            out, title="t", service="checkout-api", root_cause="c", mitigation="cancel-batch-job",
            prometheus_url=base_url, prometheus_queries=("failed_query",), log_files=[files["log"]],
        )
    assert not out.exists()

    with pytest.raises(IncidentBundleError):
        collect_bundle(
            out, title="t", service="checkout-api", root_cause="c", mitigation="cancel-batch-job",
            prometheus_url=base_url, prometheus_queries=("unsupported",), log_files=[files["log"]],
        )
    assert not out.exists()

    with pytest.raises(IncidentBundleError, match="http/https"):
        collect_bundle(
            out, title="t", service="checkout-api", root_cause="c", mitigation="cancel-batch-job",
            prometheus_url="file:///etc/passwd", log_files=[files["log"]],
        )

    with pytest.raises(IncidentBundleError, match="日志"):
        collect_bundle(
            out, title="t", service="checkout-api", root_cause="c", mitigation="cancel-batch-job",
            metrics_files=[files["metrics"]],
        )

    with pytest.raises(IncidentBundleError, match="指标"):
        collect_bundle(
            out, title="t", service="checkout-api", root_cause="c", mitigation="cancel-batch-job",
            prometheus_url=base_url, prometheus_queries=("empty_query",), log_files=[files["log"]],
        )
    assert not list(parent.glob(".melee-collect-*"))


def test_collect_bundle_rejects_empty_prometheus_results_and_bad_scenario(tmp_path, fake_prometheus):
    files = _write_sources(tmp_path)
    base_url, _ = fake_prometheus
    bad_scenario = tmp_path / "scenario.json"
    bad_scenario.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
    with pytest.raises(IncidentBundleError, match="JSON 对象"):
        collect_bundle(
            tmp_path / "out-bad", scenario_file=bad_scenario,
            metrics_files=[files["metrics"]], log_files=[files["log"]],
        )
    good_scenario = tmp_path / "scenario-good.json"
    good_scenario.write_text(json.dumps({
        "title": "custom", "service": "checkout-api", "rootCause": "lock", "mitigation": "cancel-batch-job",
        "runbook": [
            {"id": "cancel-batch-job", "label": "cancel", "safe": True},
            {"id": "do-nothing", "label": "observe only", "safe": False},
        ],
    }), encoding="utf-8")
    out = tmp_path / "out-scenario"
    result = collect_bundle(
        out, scenario_file=good_scenario,
        prometheus_url=base_url, prometheus_queries=("up",), log_files=[files["log"]],
        config_files=[files["config_env"]],
    )
    assert result["taskId"]
    assert (out / "scenario.json").exists()


def test_collect_bundle_cli_json_and_error_exit(tmp_path):
    files = _write_sources(tmp_path)
    out = tmp_path / "cli-out"
    cmd = [
        sys.executable, str(ROOT / "scripts/collect_incident_bundle.py"),
        "--out", str(out), "--title", "CLI incident", "--service", "checkout-api",
        "--root-cause", "db-lock", "--mitigation", "cancel-batch-job",
        "--metrics-file", str(files["metrics"]), "--log", str(files["log"]),
        "--changes", str(files["changes"]), "--json",
    ]
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["outDir"] == str(out)
    assert payload["taskId"]
    assert (out / "collection.json").exists()

    failed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert failed.returncode == 2
    assert "ERROR" in (failed.stdout + failed.stderr)


# ---------- 3D 联合会诊演播：静态契约 ----------


def _web(path: str) -> str:
    return (ROOT / "apps/web" / path).read_text(encoding="utf-8")


def test_consult3d_page_contract_and_assets():
    html = _web("consult3d.html")
    js = _web("src/consult3d.js")
    css = _web("src/consult3d.css")

    for required_id in (
        "c3Stage", "c3Task", "c3Conn", "c3Lang", "c3Refresh", "c3Back", "c3Quality", "c3Auto",
        "c3WebglNote", "c3Status", "c3ProgressText", "c3ProgressBar", "c3ProgressFill",
        "c3Winner", "c3WinnerName", "c3ModelCount", "c3Models", "c3DetailEmpty", "c3DetailBody",
        "c3DetailName", "c3DetailState", "c3DetailPct", "c3DetailChecks", "c3DetailTime",
        "c3DetailError", "c3DetailChips", "c3DetailTrace", "c3Feed", "c3Loading", "c3Error",
        "c3ErrorTitle", "c3ErrorText", "c3ErrorLogin", "c3ErrorBack", "c3ErrorRetry",
    ):
        assert f'id="{required_id}"' in html, required_id
    for camera in ("broadcast", "top", "side", "focus", "free"):
        assert f'data-camera="{camera}"' in html
    assert './src/consult3d.css' in html
    assert './src/consult3d.js' in html
    importmap = '<script type="importmap">{"imports":{"three":"./vendor/three/three.module.js","three/addons/":"./vendor/three/addons/"}}</script>'
    assert importmap in html
    assert "<script>" not in html and "onclick=" not in html
    assert "innerHTML" not in js and "outerHTML" not in js and "insertAdjacentHTML" not in js
    assert "from './arena3d-quality.js'" in js
    assert "import * as THREE from 'three'" in js
    assert "EffectComposer" in js and "UnrealBloomPass" in js and "OrbitControls" in js
    assert "installFatalHandlers" in js and "window.__consult3dDebug" in js
    assert "/eval/consultations/" in js and "consultation" in js
    # 静态 HTML 不能内联样式，且 CSS 必须有亮/暗两套 --c3- 令牌与移动端布局。
    assert "<style" not in html
    assert 'html[data-theme="dark"]' in css
    assert "--c3-space" in css and "--c3-panel-solid" in css
    for token in ("--c3-team-1", "--c3-team-6", "--c3-gold", "--c3-cyan", "--c3-green", "--c3-red"):
        assert token in css
    assert "@media" in css and "max-width: 720px" in css


def test_consult3d_i18n_keys_are_symmetric_and_linked_from_consult_page():
    i18n = _web("src/i18n.js")
    # en/zh 两套字典里每个 consult3d.* 键都成对出现。
    import re
    keys = re.findall(r"'(consult3d\.[^']+)':", i18n)
    counts: dict[str, int] = {}
    for key in keys:
        counts[key] = counts.get(key, 0) + 1
    assert counts and all(count == 2 for count in counts.values()), {k: v for k, v in counts.items() if v != 2}
    for required in (
        "consult3d.title", "consult3d.quality.auto", "consult3d.quality.ultra", "consult3d.noWebgl",
        "consult3d.winnerBadge", "consult3d.checksSummary", "consult3d.selectedAria",
    ):
        assert counts.get(required) == 2, required
    assert i18n.count("'eval.consult3d':") == 2
    assert i18n.count("'eval.consult3dAria':") == 2
    consult_js = _web("src/eval-consult.js")
    assert "consult3d.html?consultation=" in consult_js
    assert "eval.consult3d" in consult_js
    assert "evConsult3d" in consult_js
    assert ".evConsultMeta .evConsult3d" in _web("eval.css")


def test_consult3d_asset_is_syntax_valid_module():
    completed = subprocess.run(
        ["node", "--check", str(ROOT / "apps/web/src/consult3d.js")],
        capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr

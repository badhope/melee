"""v2.14.0 Inspect-AI-style evaluation manifest, EvalLog and manifest-isolated board."""
from __future__ import annotations

import copy
import json
import sqlite3
from pathlib import Path

import pytest

from services.match import api as api_module
from services.match.evaluation import store
from services.match.evaluation.catalog import build_all_tasks
from services.match.evaluation.evallog import EVAL_LOG_VERSION, build_eval_log
from services.match.evaluation.manifest import (
    MANIFEST_ID,
    build_manifest,
    current_manifest,
    current_manifest_hash,
    manifest_summary,
)
from services.match.evaluation.models import VERIFIER_VERSION
from services.match.settings import reset_settings
from services.match.tests.support import make_client

SECRET = "sk-eval-manifest-secret-123456"


def _model(db: Path, *, owner: str = "local") -> dict:
    return store.create_model(
        db,
        owner=owner,
        name="Manifest Model",
        base_url="http://127.0.0.1:9/v1",
        model="manifest-1",
        protocol="openai",
        api_key_enc="enc:v1:dummy",
        key_fingerprint="fp-dummy",
    )


def _finish_run(db: Path, *, model: dict, tasks: list, owner: str = "local", public: bool = True, manifest_snapshot: dict | None = None) -> str:
    run = store.create_run(
        db,
        owner=owner,
        model=store.get_model_internal(db, model["modelId"]),
        tasks=[task.snapshot() for task in tasks],
        tracks=list(dict.fromkeys(task.track for task in tasks)),
        profile="quick",
        seed=7,
        public=public,
        manifest_snapshot=manifest_snapshot,
    )
    for task in tasks:
        store.save_result(
            db,
            run["runId"],
            task.id,
            status="done",
            score=1.0,
            passed=True,
            elapsed_ms=120,
            output="answer",
            check={"detail": "ok", "checks": [{"name": "flag", "ok": True, "detail": "ok"}]},
            input_tokens=11,
            output_tokens=7,
            cost_usd=0.0002,
        )
    store.finish_run(db, run["runId"])
    return run["runId"]


def test_manifest_is_deterministic_frozen_and_declares_inspect_contract():
    first = current_manifest()
    second = build_manifest()
    assert first == second
    assert first["id"] == MANIFEST_ID == "melee-eval-v2-2026-12-30"
    assert first["manifestVersion"] == 1
    assert first["suiteVersion"] == "eval-v2"
    assert first["taskCount"] == 35 and first["trackCount"] == 9 and len(first["tracks"]) == 9
    assert len(first["tasks"]) == 35
    assert [item["id"] for item in first["tasks"]] == sorted(item["id"] for item in first["tasks"])
    assert first["scorerVersion"] == VERIFIER_VERSION and first["solverVersion"] == "solver-v1"
    policy = first["sandboxPolicy"]
    assert policy["network"] is False and policy["hostFilesystem"] is False and policy["readOnlyHost"] is True
    for item in first["tasks"]:
        assert len(item["taskHash"]) == 64
        for field in ("dataset", "solver", "scorer", "sandbox"):
            assert isinstance(item[field], dict) and item[field]
        assert item["dataset"]["sampleId"] == item["id"] and item["dataset"]["version"] == "eval-v2"
        assert item["solver"]["version"] == "solver-v1"
        assert item["scorer"]["version"] == VERIFIER_VERSION and item["scorer"]["deterministic"] is True
        assert item["sandbox"]["network"] is False and item["sandbox"]["readOnlyHost"] is True
        assert "verifier" not in item and "env_spec" not in item and "snapshot" not in item

    # Every public task exposes its explicit declaration.
    public = build_all_tasks(0)[0].public()
    for field in ("dataset", "solver", "scorer", "sandbox"):
        assert field in public
    assert "verifier" not in public and "env_spec" not in public
    summary = manifest_summary(first)
    assert summary["manifestHash"] == first["manifestHash"] and summary["taskCount"] == 35

    # Mutating any task definition changes the task hash and the manifest hash.
    tasks = build_all_tasks(0)
    mutated = [copy.deepcopy(task) for task in tasks]
    mutated[0].prompt += "\n(extra constraint)"
    other = build_manifest(mutated)
    assert other["manifestHash"] != first["manifestHash"]
    mutated_id = tasks[0].id
    other_hashes = {item["id"]: item["taskHash"] for item in other["tasks"]}
    first_hashes = {item["id"]: item["taskHash"] for item in first["tasks"]}
    assert other_hashes[mutated_id] != first_hashes[mutated_id]
    assert build_manifest(tasks)["manifestHash"] == first["manifestHash"] == current_manifest_hash()


def test_legacy_eval_tables_are_dropped_once_and_models_survive(tmp_path):
    db = tmp_path / "legacy.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        """
        CREATE TABLE eval_models (
          model_id TEXT PRIMARY KEY, owner TEXT, name TEXT, base_url TEXT, provider TEXT, model TEXT,
          protocol TEXT, api_key_enc TEXT, key_fingerprint TEXT, temperature REAL, max_tokens INTEGER,
          price_input_per_mtok REAL, price_output_per_mtok REAL, archived INTEGER, created_at TEXT, updated_at TEXT
        );
        INSERT INTO eval_models VALUES ('em_old','alice','Old','http://127.0.0.1/v1','127.0.0.1','m','openai','enc','fp',0.2,1024,NULL,NULL,0,'2026-01-01','2026-01-01');
        CREATE TABLE eval_runs (run_id TEXT PRIMARY KEY, suite_version TEXT);
        INSERT INTO eval_runs VALUES ('er_legacy','eval-v1');
        CREATE TABLE eval_results (run_id TEXT, task_id TEXT);
        INSERT INTO eval_results VALUES ('er_legacy','math-urn-optimal-stop');
        """
    )
    conn.commit()
    conn.close()

    migrated = store.connect_eval(db)
    try:
        run_cols = {row[1] for row in migrated.execute("PRAGMA table_info(eval_runs)").fetchall()}
        result_cols = {row[1] for row in migrated.execute("PRAGMA table_info(eval_results)").fetchall()}
        for column in ("manifest_id", "manifest_hash", "manifest_snapshot", "verifier_version", "solver_version"):
            assert column in run_cols
        assert "verifier_version" in result_cols
        assert migrated.execute("SELECT COUNT(*) FROM eval_runs").fetchone()[0] == 0
        assert migrated.execute("SELECT COUNT(*) FROM eval_results").fetchone()[0] == 0
        row = migrated.execute("SELECT model_id, name FROM eval_models WHERE model_id = 'em_old'").fetchone()
        assert row is not None and row[0] == "em_old" and row[1] == "Old"
    finally:
        migrated.close()
    # A second connect must not drop new manifest runs.
    model = _model(db)
    run_id = _finish_run(db, model=model, tasks=build_all_tasks(7)[:1], public=False)
    store.get_run_detail(db, run_id)
    assert store.get_run_detail(db, run_id)["runId"] == run_id


def test_create_run_records_manifest_and_evallog_contract(tmp_path):
    db = tmp_path / "log.db"
    model = _model(db)
    tasks = [task for task in build_all_tasks(7) if task.id in {"math-constrained-strings", "cyber-reverse-vm"}]
    manifest = current_manifest()
    run_id = _finish_run(db, model=model, tasks=tasks)
    detail = store.get_run_detail(db, run_id)
    assert detail is not None
    assert detail["manifestId"] == manifest["id"]
    assert detail["manifestHash"] == manifest["manifestHash"]
    assert detail["verifierVersion"] == VERIFIER_VERSION and detail["solverVersion"] == "solver-v1"
    assert all(item["verifierVersion"] == VERIFIER_VERSION for item in detail["results"])
    assert store.get_run_manifest(db, run_id)["manifestHash"] == manifest["manifestHash"]

    log = build_eval_log(detail, store.get_run_manifest(db, run_id))
    assert log["version"] == EVAL_LOG_VERSION == 2
    assert log["status"] == "success" and log["error"] is None
    assert log["eval"]["eval_id"] == run_id and log["eval"]["model"] == "manifest-1"
    assert log["eval"]["metadata"]["manifestHash"] == manifest["manifestHash"]
    assert log["eval"]["metadata"]["scorerVersion"] == VERIFIER_VERSION
    steps = log["plan"]["steps"]
    assert steps and steps[0]["solver"] == "solver-v1" and steps[0]["scorer"] == VERIFIER_VERSION
    assert steps[0]["sandbox"]["network"] is False
    assert set(steps[0]["scorers"]) == {"integer", "flag"}
    assert log["results"]["total_samples"] == 2 and log["results"]["completed_samples"] == 2
    assert log["results"]["passed_samples"] == 2 and log["results"]["percent"] == 100.0
    model_key = detail["modelKey"]
    usage = log["stats"]["model_usage"][model_key]
    assert usage["input_tokens"] == 22 and usage["output_tokens"] == 14 and usage["total_tokens"] == 36
    assert log["stats"]["completed_at"] and log["stats"]["elapsed_ms"] is not None
    assert len(log["samples"]) == 2
    manifest_tasks = {item["id"]: item for item in manifest["tasks"]}
    for sample in log["samples"]:
        assert sample["id"] in manifest_tasks
        assert sample["scores"]["score"]["value"] == 1.0
        assert sample["scores"]["score"]["metadata"]["passed"] is True
        assert sample["metadata"]["verifierVersion"] == VERIFIER_VERSION
        assert sample["metadata"]["taskHash"] == manifest_tasks[sample["id"]]["taskHash"]
        assert sample["usage"]["total_tokens"] == 18
        assert sample["metadata"]["sandbox"]["network"] is False
    assert log["sandbox"]["network"] is False and log["sandbox"]["hostFilesystem"] is False
    assert log["sandbox"]["readOnlyHost"] is True and "without network" in log["sandbox"]["statement"]
    serialized = json.dumps(log, ensure_ascii=False)
    assert SECRET not in serialized and "expected" not in serialized and "api_key" not in serialized

    # queued and failed status mapping.
    queued = store.create_run(
        db, owner="local", model=store.get_model_internal(db, model["modelId"]),
        tasks=[tasks[0].snapshot()], tracks=[tasks[0].track], profile="quick", seed=7, public=False,
    )
    queued_detail = store.get_run_detail(db, queued["runId"])
    queued_log = build_eval_log(queued_detail, store.get_run_manifest(db, queued["runId"]))
    assert queued_log["status"] == "started" and queued_log["samples"][0]["status"] == "pending"
    store.fail_run(db, queued["runId"], "boom")
    failed_detail = store.get_run_detail(db, queued["runId"])
    failed_log = build_eval_log(failed_detail, store.get_run_manifest(db, queued["runId"]))
    assert failed_log["status"] == "error" and failed_log["error"] == {"message": "boom"}


def test_api_manifest_evallog_and_manifest_isolated_board(tmp_path, monkeypatch):
    monkeypatch.setenv("MELEE_SECRET_KEY", "x" * 44)
    monkeypatch.setenv("MELEE_ALLOW_PRIVATE_ENDPOINTS", "1")
    monkeypatch.setenv("MELEE_RATELIMIT", "off")
    reset_settings()
    client = make_client(tmp_path, monkeypatch, worker=False)
    try:
        manifest = client.get("/eval/manifest").json()
        assert manifest["manifestHash"] == current_manifest_hash() and manifest["taskCount"] == 35
        tracks = client.get("/eval/tracks").json()
        assert tracks["manifestHash"] == manifest["manifestHash"] and tracks["manifestId"] == manifest["id"]
        assert tracks["manifest"]["taskCount"] == 35
        tasks_res = client.get("/eval/tasks").json()
        assert tasks_res["manifestHash"] == manifest["manifestHash"]
        assert all({"dataset", "solver", "scorer", "sandbox"} <= set(item) for item in tasks_res["tasks"])
        assert "\"verifier\"" not in json.dumps(tasks_res)

        db_path = api_module.DB_PATH
        model = _model(db_path, owner="local")
        tasks = [task for task in build_all_tasks(7) if task.id == "math-constrained-strings"]
        # Queue a run through the API to verify manifest fields in the HTTP response.
        created = client.post("/eval/runs", json={"modelId": model["modelId"], "taskIds": [tasks[0].id], "seed": 11})
        assert created.status_code == 201, created.text
        api_run = created.json()
        assert api_run["manifestId"] == manifest["id"] and api_run["manifestHash"] == manifest["manifestHash"]
        assert api_run["verifierVersion"] == VERIFIER_VERSION
        pending_log = client.get(f"/eval/runs/{api_run['runId']}/log")
        assert pending_log.status_code == 200
        assert pending_log.json()["status"] == "started" and pending_log.json()["samples"][0]["status"] == "pending"

        # Current-manifest public completed run and an older-manifest public run.
        current_run = _finish_run(db_path, model=model, tasks=tasks, owner="local", public=True)
        old_manifest = {"id": "melee-eval-v2-old", "manifestHash": "old-manifest-hash-api", "tasks": [], "sandboxPolicy": {"network": False}}
        old_run = _finish_run(db_path, model=model, tasks=tasks, owner="local", public=True, manifest_snapshot=old_manifest)
        old_private = _finish_run(db_path, model=model, tasks=tasks, owner="local", public=False, manifest_snapshot=old_manifest)

        board = client.get("/eval/leaderboard").json()
        assert board["manifestHash"] == manifest["manifestHash"] and board["manifestCurrent"] is True
        assert board["totalModels"] == 1
        assert board["entries"][0]["tracks"]["math"]["runId"] == current_run
        old_board = client.get(f"/eval/leaderboard?manifest={old_manifest['manifestHash']}").json()
        assert old_board["manifestHash"] == old_manifest["manifestHash"] and old_board["manifestCurrent"] is False
        assert old_board["entries"][0]["tracks"]["math"]["runId"] == old_run
        assert client.get("/eval/leaderboard?manifest=nope").json()["entries"] == []

        log_resp = client.get(f"/eval/runs/{current_run}/log")
        assert log_resp.status_code == 200
        log = log_resp.json()
        assert log["status"] == "success" and log["eval"]["eval_id"] == current_run
        assert log["eval"]["metadata"]["manifestHash"] == manifest["manifestHash"]
        assert log["samples"][0]["scores"]["score"]["value"] == 1.0
        assert log["samples"][0]["metadata"]["verifierVersion"] == VERIFIER_VERSION
        # Old-manifest private run cannot be published; public log is readable, private log is not.
        published_old = client.post(f"/eval/runs/{old_private}/publish")
        assert published_old.status_code == 400 and "旧题集清单" in published_old.text
        assert client.get(f"/eval/runs/{old_run}/log").status_code == 200
        # Pending API run is visible to its owner; unknown run log returns 404.
        assert client.get(f"/eval/runs/{api_run['runId']}/log").status_code == 200
        assert client.get("/eval/runs/missing/log").status_code == 404
    finally:
        reset_settings()

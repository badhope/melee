"""Persistence for the evaluation platform (BYOK models, runs, results, board)."""

from __future__ import annotations

import json
import math
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..db import connect as db_connect
from ..db import ensure_schema
from ..secrets import fingerprint
from .catalog import SUITE_VERSION, TRACK_BY_ID, TRACK_ORDER
from .manifest import canonical_json, current_manifest, current_manifest_hash, sha256_text
from .models import SOLVER_VERSION, VERIFIER_VERSION

SCHEMA = """
CREATE TABLE IF NOT EXISTS eval_models (
  model_id       TEXT PRIMARY KEY,
  owner          TEXT NOT NULL,
  name           TEXT NOT NULL,
  base_url       TEXT NOT NULL,
  provider       TEXT NOT NULL,
  model          TEXT NOT NULL,
  protocol       TEXT NOT NULL DEFAULT 'openai',
  api_key_enc    TEXT NOT NULL,
  key_fingerprint TEXT NOT NULL DEFAULT '',
  temperature    REAL NOT NULL DEFAULT 0.2,
  max_tokens     INTEGER NOT NULL DEFAULT 4096,
  price_input_per_mtok  REAL,
  price_output_per_mtok REAL,
  archived       INTEGER NOT NULL DEFAULT 0,
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_eval_models_owner ON eval_models (owner, archived);

CREATE TABLE IF NOT EXISTS eval_runs (
  run_id         TEXT PRIMARY KEY,
  owner          TEXT NOT NULL,
  model_id       TEXT NOT NULL,
  model_key      TEXT NOT NULL,
  model_name     TEXT NOT NULL,
  provider       TEXT NOT NULL,
  provider_model TEXT NOT NULL,
  tracks         TEXT NOT NULL,
  profile        TEXT NOT NULL,
  seed           INTEGER NOT NULL,
  suite_version  TEXT NOT NULL,
  manifest_id    TEXT NOT NULL,
  manifest_hash  TEXT NOT NULL,
  manifest_snapshot TEXT NOT NULL,
  verifier_version TEXT NOT NULL DEFAULT '',
  solver_version TEXT NOT NULL DEFAULT '',
  status         TEXT NOT NULL DEFAULT 'queued',
  total_tasks    INTEGER NOT NULL DEFAULT 0,
  completed_tasks INTEGER NOT NULL DEFAULT 0,
  passed_tasks   INTEGER NOT NULL DEFAULT 0,
  score          REAL NOT NULL DEFAULT 0,
  max_score      REAL NOT NULL DEFAULT 0,
  percent        REAL NOT NULL DEFAULT 0,
  elapsed_ms     INTEGER,
  input_tokens   INTEGER NOT NULL DEFAULT 0,
  output_tokens  INTEGER NOT NULL DEFAULT 0,
  cost_usd       REAL,
  public         INTEGER NOT NULL DEFAULT 0,
  published_at   TEXT,
  error          TEXT,
  snapshot       TEXT NOT NULL,
  created_at     TEXT NOT NULL,
  started_at     TEXT,
  finished_at    TEXT
);
CREATE INDEX IF NOT EXISTS idx_eval_runs_owner ON eval_runs (owner, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_eval_runs_public ON eval_runs (public, status);
CREATE INDEX IF NOT EXISTS idx_eval_runs_manifest ON eval_runs (manifest_hash, public, status);

CREATE TABLE IF NOT EXISTS eval_results (
  run_id         TEXT NOT NULL,
  task_id        TEXT NOT NULL,
  track          TEXT NOT NULL,
  title          TEXT NOT NULL,
  status         TEXT NOT NULL DEFAULT 'pending',
  score          REAL NOT NULL DEFAULT 0,
  max_score      REAL NOT NULL DEFAULT 1,
  passed         INTEGER NOT NULL DEFAULT 0,
  elapsed_ms     INTEGER,
  prompt         TEXT NOT NULL DEFAULT '',
  output         TEXT NOT NULL DEFAULT '',
  check_json     TEXT NOT NULL DEFAULT '{}',
  input_tokens   INTEGER,
  output_tokens  INTEGER,
  cost_usd       REAL,
  error          TEXT,
  verifier_version TEXT NOT NULL DEFAULT '',
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL,
  PRIMARY KEY (run_id, task_id)
);
CREATE INDEX IF NOT EXISTS idx_eval_results_run_track ON eval_results (run_id, track);

CREATE TABLE IF NOT EXISTS eval_consultations (
  consultation_id TEXT PRIMARY KEY,
  owner          TEXT NOT NULL,
  task_id        TEXT NOT NULL,
  task_title     TEXT NOT NULL,
  task_json      TEXT NOT NULL,
  seed           INTEGER NOT NULL,
  models_json    TEXT NOT NULL,
  run_ids_json   TEXT NOT NULL,
  created_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_eval_consultations_owner ON eval_consultations (owner, created_at DESC);
"""


class EvaluationStoreError(ValueError):
    """Invalid evaluation state transition or lookup."""


def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _eid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _provider_of(base_url: str) -> str:
    try:
        host = (urlsplit(base_url).hostname or "").lower()
    except ValueError:
        host = ""
    if host in {"localhost", "127.0.0.1", "::1"}:
        return "local-endpoint"
    return host or "custom-endpoint"


def connect_eval(db_path: str | Path) -> sqlite3.Connection:
    conn = db_connect(str(db_path), timeout=15.0, rows=True)
    # No legacy compatibility: pre-manifest eval tables are dropped once
    # (eval_models is preserved, so BYOK model registrations survive).
    legacy = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'eval_runs'"
    ).fetchone()
    if legacy is not None:
        columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(eval_runs)").fetchall()}
        if "manifest_hash" not in columns:
            conn.executescript("DROP TABLE IF EXISTS eval_results; DROP TABLE IF EXISTS eval_runs;")
            conn.commit()
    ensure_schema(conn, db_path, SCHEMA, "eval_v2_manifest")
    return conn


# ---------- models ----------


def create_model(
    db_path: str | Path,
    *,
    owner: str,
    name: str,
    base_url: str,
    model: str,
    protocol: str,
    api_key_enc: str,
    key_fingerprint: str,
    temperature: float = 0.2,
    max_tokens: int = 4096,
    price_input_per_mtok: float | None = None,
    price_output_per_mtok: float | None = None,
) -> dict[str, Any]:
    model_id = _eid("em")
    now = utcnow()
    provider = _provider_of(base_url)
    conn = connect_eval(db_path)
    try:
        conn.execute(
            "INSERT INTO eval_models (model_id, owner, name, base_url, provider, model, protocol, api_key_enc, "
            "key_fingerprint, temperature, max_tokens, price_input_per_mtok, price_output_per_mtok, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                model_id,
                owner,
                name.strip(),
                base_url.strip(),
                provider,
                model.strip(),
                protocol,
                api_key_enc,
                key_fingerprint,
                float(temperature),
                int(max_tokens),
                price_input_per_mtok,
                price_output_per_mtok,
                now,
                now,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    record = get_model_internal(db_path, model_id)
    assert record is not None
    return public_model(record)


def model_key_for(base_url: str, model: str) -> str:
    return f"{_provider_of(base_url)}|{model.strip()}"


def public_model(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "modelId": row["model_id"],
        "name": row["name"],
        "baseUrl": row["base_url"],
        "provider": row["provider"],
        "model": row["model"],
        "protocol": row["protocol"],
        "temperature": row["temperature"],
        "maxTokens": row["max_tokens"],
        "priceInputPerMTok": row["price_input_per_mtok"],
        "priceOutputPerMTok": row["price_output_per_mtok"],
        "keyFingerprint": row["key_fingerprint"] or fingerprint(""),
        "hasKey": True,
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def get_model_internal(db_path: str | Path, model_id: str) -> dict[str, Any] | None:
    conn = connect_eval(db_path)
    try:
        row = conn.execute("SELECT * FROM eval_models WHERE model_id = ?", (model_id,)).fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def list_models(db_path: str | Path, owner: str) -> list[dict[str, Any]]:
    conn = connect_eval(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM eval_models WHERE owner = ? AND archived = 0 ORDER BY created_at DESC",
            (owner,),
        ).fetchall()
        return [public_model(dict(row)) for row in rows]
    finally:
        conn.close()


def archive_model(db_path: str | Path, model_id: str, owner: str) -> bool:
    conn = connect_eval(db_path)
    try:
        cursor = conn.execute(
            "UPDATE eval_models SET archived = 1, updated_at = ? WHERE model_id = ? AND owner = ? AND archived = 0",
            (utcnow(), model_id, owner),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


# ---------- runs ----------


def create_run(
    db_path: str | Path,
    *,
    owner: str,
    model: dict[str, Any],
    tasks: list[dict[str, Any]],
    tracks: list[str],
    profile: str,
    seed: int,
    suite_version: str = SUITE_VERSION,
    public: bool = False,
    manifest_snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not tasks:
        raise EvaluationStoreError("没有可执行的任务")
    if suite_version != SUITE_VERSION:
        raise EvaluationStoreError(f"旧题集（{suite_version}）已停用，只支持当前 {SUITE_VERSION} manifest")
    if manifest_snapshot is not None:
        manifest = dict(manifest_snapshot)
        if not manifest.get("manifestHash"):
            manifest["manifestHash"] = sha256_text(canonical_json(manifest))
    else:
        manifest = current_manifest()
    manifest_id = str(manifest.get("id") or "custom-manifest")
    manifest_hash = str(manifest["manifestHash"])
    manifest_verifier = str(manifest.get("scorerVersion") or VERIFIER_VERSION)
    manifest_solver = str(manifest.get("solverVersion") or SOLVER_VERSION)
    run_id = _eid("er")
    now = utcnow()
    max_score = sum(float(task.get("points", 1.0)) for task in tasks)
    model_key = model_key_for(model["base_url"], model["model"])
    conn = connect_eval(db_path)
    try:
        conn.execute(
            "INSERT INTO eval_runs (run_id, owner, model_id, model_key, model_name, provider, provider_model, tracks, "
            "profile, seed, suite_version, manifest_id, manifest_hash, manifest_snapshot, verifier_version, solver_version, "
            "status, total_tasks, max_score, public, snapshot, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                run_id,
                owner,
                model["model_id"],
                model_key,
                model["name"],
                model["provider"],
                model["model"],
                json.dumps(tracks, ensure_ascii=False),
                profile,
                int(seed),
                suite_version,
                manifest_id,
                manifest_hash,
                json.dumps(manifest, ensure_ascii=False),
                manifest_verifier,
                manifest_solver,
                "queued",
                len(tasks),
                max_score,
                1 if public else 0,
                json.dumps(tasks, ensure_ascii=False),
                now,
            ),
        )
        for task in tasks:
            conn.execute(
                "INSERT INTO eval_results (run_id, task_id, track, title, status, max_score, prompt, verifier_version, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    task["id"],
                    task["track"],
                    task.get("title", task["id"]),
                    "pending",
                    float(task.get("points", 1.0)),
                    str(task.get("prompt", ""))[:20_000],
                    manifest_verifier,
                    now,
                    now,
                ),
            )
        conn.commit()
    finally:
        conn.close()
    return get_run_detail(db_path, run_id)


def _run_public(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    total = int(data["total_tasks"]) or 0
    completed = int(data["completed_tasks"]) or 0
    try:
        tracks = json.loads(data["tracks"] or "[]")
    except json.JSONDecodeError:
        tracks = []
    return {
        "runId": data["run_id"],
        "modelId": data["model_id"],
        "modelKey": data["model_key"],
        "modelName": data["model_name"],
        "provider": data["provider"],
        "model": data["provider_model"],
        "tracks": tracks,
        "profile": data["profile"],
        "seed": data["seed"],
        "suiteVersion": data["suite_version"],
        "manifestId": data.get("manifest_id") or "",
        "manifestHash": data.get("manifest_hash") or "",
        "verifierVersion": data.get("verifier_version") or "",
        "solverVersion": data.get("solver_version") or "",
        "status": data["status"],
        "totalTasks": total,
        "completedTasks": completed,
        "passedTasks": int(data["passed_tasks"] or 0),
        "score": round(float(data["score"] or 0), 4),
        "maxScore": round(float(data["max_score"] or 0), 4),
        "percent": round(float(data["percent"] or 0), 2),
        "progress": round(completed / total, 4) if total else 0.0,
        "elapsedMs": data["elapsed_ms"],
        "inputTokens": int(data["input_tokens"] or 0),
        "outputTokens": int(data["output_tokens"] or 0),
        "costUsd": data["cost_usd"],
        "public": bool(data["public"]),
        "publishedAt": data["published_at"],
        "error": data["error"],
        "createdAt": data["created_at"],
        "startedAt": data["started_at"],
        "finishedAt": data["finished_at"],
    }


def _result_public(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    try:
        check = json.loads(data.get("check_json") or "{}")
    except json.JSONDecodeError:
        check = {}
    return {
        "taskId": data["task_id"],
        "track": data["track"],
        "title": data["title"],
        "status": data["status"],
        "score": round(float(data["score"] or 0), 4),
        "maxScore": round(float(data["max_score"] or 0), 4),
        "passed": bool(data["passed"]),
        "elapsedMs": data["elapsed_ms"],
        "prompt": data["prompt"],
        "output": data["output"],
        "checks": (check.get("checks") if isinstance(check, dict) else None) or [],
        "detail": (check.get("detail") if isinstance(check, dict) else None) or "",
        "inputTokens": data.get("input_tokens"),
        "outputTokens": data.get("output_tokens"),
        "costUsd": data.get("cost_usd"),
        "error": data["error"],
        "verifierVersion": data.get("verifier_version") or "",
        "updatedAt": data["updated_at"],
    }


def _tracks_summary(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    bucket: dict[str, dict[str, Any]] = {}
    for item in results:
        track = item["track"]
        entry = bucket.setdefault(
            track,
            {"track": track, "total": 0, "completed": 0, "passed": 0, "score": 0.0, "maxScore": 0.0},
        )
        entry["total"] += 1
        if item["status"] in {"done", "error"}:
            entry["completed"] += 1
        if item["passed"]:
            entry["passed"] += 1
        entry["score"] += float(item["score"] or 0)
        entry["maxScore"] += float(item["maxScore"] or 0)
    out: list[dict[str, Any]] = []
    for track in TRACK_ORDER:
        if track not in bucket:
            continue
        entry = bucket[track]
        entry["score"] = round(entry["score"], 4)
        entry["maxScore"] = round(entry["maxScore"], 4)
        entry["percent"] = round(entry["score"] / entry["maxScore"] * 100, 2) if entry["maxScore"] else 0.0
        entry["name"] = TRACK_BY_ID[track]["name"]
        entry["nameEn"] = TRACK_BY_ID[track]["nameEn"]
        out.append(entry)
    return out


def get_run_internal(db_path: str | Path, run_id: str) -> dict[str, Any] | None:
    conn = connect_eval(db_path)
    try:
        row = conn.execute("SELECT * FROM eval_runs WHERE run_id = ?", (run_id,)).fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def get_run_snapshot(db_path: str | Path, run_id: str) -> list[dict[str, Any]]:
    row = get_run_internal(db_path, run_id)
    if row is None:
        return []
    try:
        data = json.loads(row.get("snapshot") or "[]")
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def get_run_manifest(db_path: str | Path, run_id: str) -> dict[str, Any]:
    row = get_run_internal(db_path, run_id)
    if row is None:
        return {}
    try:
        data = json.loads(row.get("manifest_snapshot") or "{}")
    except (TypeError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def get_run_detail(db_path: str | Path, run_id: str) -> dict[str, Any] | None:
    conn = connect_eval(db_path)
    try:
        row = conn.execute("SELECT * FROM eval_runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        run = _run_public(row)
        results = [
            _result_public(item)
            for item in conn.execute(
                "SELECT * FROM eval_results WHERE run_id = ? ORDER BY rowid ASC", (run_id,)
            ).fetchall()
        ]
    finally:
        conn.close()
    run["results"] = results
    run["tracksSummary"] = _tracks_summary(results)
    return run


def list_runs(db_path: str | Path, owner: str | None = None, *, limit: int = 50) -> list[dict[str, Any]]:
    conn = connect_eval(db_path)
    try:
        if owner is None:
            rows = conn.execute(
                "SELECT * FROM eval_runs ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM eval_runs WHERE owner = ? ORDER BY created_at DESC, rowid DESC LIMIT ?",
                (owner, limit),
            ).fetchall()
        return [_run_public(row) for row in rows]
    finally:
        conn.close()


def mark_run_running(db_path: str | Path, run_id: str) -> None:
    conn = connect_eval(db_path)
    try:
        conn.execute(
            "UPDATE eval_runs SET status = 'running', started_at = COALESCE(started_at, ?), error = NULL WHERE run_id = ?",
            (utcnow(), run_id),
        )
        conn.commit()
    finally:
        conn.close()


def save_result(
    db_path: str | Path,
    run_id: str,
    task_id: str,
    *,
    status: str,
    score: float = 0.0,
    passed: bool = False,
    elapsed_ms: int | None = None,
    output: str = "",
    check: dict[str, Any] | None = None,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    cost_usd: float | None = None,
    error: str | None = None,
    verifier_version: str | None = None,
) -> None:
    """Persist one task outcome and atomically refresh run aggregates."""
    conn = connect_eval(db_path)
    try:
        now = utcnow()
        conn.execute(
            "UPDATE eval_results SET status = ?, score = ?, passed = ?, elapsed_ms = ?, output = ?, check_json = ?, "
            "input_tokens = ?, output_tokens = ?, cost_usd = ?, error = ?, verifier_version = ?, updated_at = ? "
            "WHERE run_id = ? AND task_id = ?",
            (
                status,
                round(float(score), 4),
                1 if passed else 0,
                elapsed_ms,
                (output or "")[:30_000],
                json.dumps(check or {}, ensure_ascii=False),
                input_tokens,
                output_tokens,
                cost_usd,
                error,
                verifier_version or VERIFIER_VERSION,
                now,
                run_id,
                task_id,
            ),
        )
        agg = conn.execute(
            "SELECT COUNT(*) AS total, "
            "SUM(CASE WHEN status IN ('done','error') THEN 1 ELSE 0 END) AS completed, "
            "SUM(CASE WHEN passed = 1 THEN 1 ELSE 0 END) AS passed, "
            "COALESCE(SUM(score), 0) AS score, "
            "COALESCE(SUM(input_tokens), 0) AS input_tokens, "
            "COALESCE(SUM(output_tokens), 0) AS output_tokens, "
            "CASE WHEN COUNT(cost_usd) > 0 THEN SUM(cost_usd) ELSE NULL END AS cost_usd, "
            "SUM(elapsed_ms) AS elapsed_ms "
            "FROM eval_results WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        max_row = conn.execute("SELECT max_score FROM eval_runs WHERE run_id = ?", (run_id,)).fetchone()
        max_score = float(max_row["max_score"] or 0) if max_row is not None else 0.0
        score_value = float(agg["score"] or 0)
        conn.execute(
            "UPDATE eval_runs SET completed_tasks = ?, passed_tasks = ?, score = ?, percent = ?, "
            "input_tokens = ?, output_tokens = ?, cost_usd = ?, elapsed_ms = ? WHERE run_id = ?",
            (
                int(agg["completed"] or 0),
                int(agg["passed"] or 0),
                score_value,
                round(score_value / max_score * 100, 2) if max_score else 0.0,
                int(agg["input_tokens"] or 0),
                int(agg["output_tokens"] or 0),
                agg["cost_usd"],
                int(agg["elapsed_ms"] or 0),
                run_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def finish_run(db_path: str | Path, run_id: str, *, error: str | None = None) -> None:
    conn = connect_eval(db_path)
    try:
        row = conn.execute("SELECT started_at, elapsed_ms FROM eval_runs WHERE run_id = ?", (run_id,)).fetchone()
        now = utcnow()
        total_elapsed = None
        if row is not None and row["started_at"]:
            try:
                started = datetime.strptime(row["started_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                total_elapsed = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)
            except ValueError:
                total_elapsed = row["elapsed_ms"]
        conn.execute(
            "UPDATE eval_runs SET status = ?, error = ?, finished_at = ?, elapsed_ms = COALESCE(?, elapsed_ms) WHERE run_id = ?",
            ("failed" if error else "completed", error[:2000] if error else None, now, total_elapsed, run_id),
        )
        conn.commit()
    finally:
        conn.close()


def fail_run(db_path: str | Path, run_id: str, error: str) -> None:
    finish_run(db_path, run_id, error=error[:2000] or "评测失败")


def publish_run(db_path: str | Path, run_id: str, owner: str) -> dict[str, Any]:
    conn = connect_eval(db_path)
    try:
        row = conn.execute("SELECT * FROM eval_runs WHERE run_id = ? AND owner = ?", (run_id, owner)).fetchone()
        if row is None:
            raise EvaluationStoreError("评测记录不存在")
        if row["status"] != "completed":
            raise EvaluationStoreError("只有已完成的评测才能发布到榜单")
        if row["manifest_hash"] != current_manifest_hash():
            raise EvaluationStoreError(
                f"旧题集清单（{row['manifest_id']} · {str(row['manifest_hash'])[:12]}）评测不能发布到当前榜单，请重新评测"
            )
        conn.execute(
            "UPDATE eval_runs SET public = 1, published_at = COALESCE(published_at, ?) WHERE run_id = ?",
            (utcnow(), run_id),
        )
        conn.commit()
    finally:
        conn.close()
    detail = get_run_detail(db_path, run_id)
    assert detail is not None
    return detail


# ---------- leaderboard ----------


LEADERBOARD_SORTS = ("overall", "coverage", "cost", "latency", "name", "mean")

# Two-sided 95% Student-t critical values indexed by degrees of freedom (n - 1).
# Repeated runs are usually few (2–5), so normal 1.96 would understate uncertainty.
_T_CRIT_975 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
    8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145,
    15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086,
    21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056,
    27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042,
}


def leaderboard(
    db_path: str | Path,
    *,
    track: str | None = None,
    limit: int = 50,
    manifest_hash: str | None = None,
    sort: str = "overall",
) -> dict[str, Any]:
    """Aggregate public completed runs of one suite: best score + repeat statistics.

    The headline score stays the best per-track result (the historical ranking
    basis), while every public completed run for the same model/track also
    contributes to ``meanScore``, ``stddev``, a two-sided 95% t-interval and
    ``passRate``. ``sort="mean"`` ranks by the mean-based overall score so
    lucky single runs can be compared against stable repeated runs.
    """
    limit = max(1, min(int(limit), 200))
    sort = str(sort or "overall").strip().lower()
    if sort not in LEADERBOARD_SORTS:
        raise ValueError("unknown leaderboard sort: " + sort)
    suite = SUITE_VERSION
    selected_manifest = str(manifest_hash or current_manifest_hash())
    conn = connect_eval(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM eval_runs WHERE public = 1 AND status = 'completed' AND manifest_hash = ? "
            "ORDER BY finished_at ASC, rowid ASC",
            (selected_manifest,),
        ).fetchall()
        runs: dict[str, dict[str, Any]] = {}
        for row in rows:
            data = dict(row)
            runs[data["run_id"]] = data
        track_rows = conn.execute(
            "SELECT run_id, track, COUNT(*) AS total, "
            "SUM(CASE WHEN passed = 1 THEN 1 ELSE 0 END) AS passed, "
            "COALESCE(SUM(score), 0) AS score, COALESCE(SUM(max_score), 0) AS max_score, "
            "SUM(elapsed_ms) AS elapsed_ms, "
            "CASE WHEN COUNT(cost_usd) > 0 THEN SUM(cost_usd) ELSE NULL END AS cost_usd "
            "FROM eval_results GROUP BY run_id, track"
        ).fetchall()
    finally:
        conn.close()

    # modelKey -> track -> all public completed attempts (one per run/track)
    attempts: dict[str, dict[str, list[dict[str, Any]]]] = {}
    models: dict[str, dict[str, Any]] = {}
    for item in track_rows:
        data = dict(item)
        run = runs.get(data["run_id"])
        if run is None:
            continue
        track_id = data["track"]
        if track_id not in TRACK_BY_ID:
            continue
        max_score = float(data["max_score"] or 0)
        percent = round(float(data["score"] or 0) / max_score * 100, 2) if max_score else 0.0
        model_key = run["model_key"]
        finished_at = run["finished_at"] or ""
        prev_meta = models.get(model_key)
        if prev_meta is None or finished_at >= (prev_meta.get("lastRunAt") or ""):
            models[model_key] = {
                "modelKey": model_key,
                "name": run["model_name"],
                "provider": run["provider"],
                "model": run["provider_model"],
                "lastRunAt": run["finished_at"],
            }
        attempt = {
            "score": percent,
            "passed": int(data["passed"] or 0),
            "total": int(data["total"] or 0),
            "elapsedMs": int(data["elapsed_ms"] or 0),
            "costUsd": data["cost_usd"],
            "finishedAt": run["finished_at"],
            "runId": run["run_id"],
        }
        attempts.setdefault(model_key, {}).setdefault(track_id, []).append(attempt)

    series: dict[str, dict[str, dict[str, Any]]] = {}
    for model_key in models:
        track_series = attempts.get(model_key, {})
        series[model_key] = {}
        for track_id, attempt_list in track_series.items():
            scores = [float(item["score"]) for item in attempt_list]
            n = len(scores)
            # Best attempt wins; ties keep the latest run (runs are time-ordered).
            best_attempt = attempt_list[0]
            for candidate in attempt_list[1:]:
                if candidate["score"] >= best_attempt["score"]:
                    best_attempt = candidate
            entry = dict(best_attempt)
            mean = sum(scores) / n
            if n >= 2:
                variance = sum((value - mean) ** 2 for value in scores) / (n - 1)
                stddev = math.sqrt(max(0.0, variance))
                margin = _T_CRIT_975.get(n - 1, 1.96) * stddev / math.sqrt(n)
                ci_low = max(0.0, mean - margin)
                ci_high = min(100.0, mean + margin)
            else:
                stddev = None
                ci_low = None
                ci_high = None
            total_tasks = sum(int(item["total"]) for item in attempt_list)
            total_passed = sum(int(item["passed"]) for item in attempt_list)
            entry.update({
                "attempts": n,
                "bestScore": round(max(scores), 2),
                "meanScore": round(mean, 2),
                "stddev": round(stddev, 2) if stddev is not None else None,
                "ci95Low": round(ci_low, 2) if ci_low is not None else None,
                "ci95High": round(ci_high, 2) if ci_high is not None else None,
                "passRate": round(total_passed / total_tasks * 100, 2) if total_tasks else 0.0,
            })
            series[model_key][track_id] = entry

    entries: list[dict[str, Any]] = []
    for model_key, meta in models.items():
        track_map = series.get(model_key, {})
        if track is not None and track not in track_map:
            continue
        overall = round(sum(float(track_map.get(tid, {}).get("score", 0.0)) for tid in TRACK_ORDER) / len(TRACK_ORDER), 2)
        mean_overall = round(sum(float(track_map.get(tid, {}).get("meanScore", 0.0)) for tid in TRACK_ORDER) / len(TRACK_ORDER), 2)
        best_times = [int(value["elapsedMs"]) for value in track_map.values() if value.get("elapsedMs") is not None]
        costs = [float(value["costUsd"]) for value in track_map.values() if value.get("costUsd") is not None]
        repeated = [value for value in track_map.values() if int(value.get("attempts", 1)) >= 2]
        repeated_stds = [float(value["stddev"]) for value in repeated if value.get("stddev") is not None]
        all_run_ids = {item["runId"] for attempt_list in attempts.get(model_key, {}).values() for item in attempt_list}
        entry = {
            "rank": 0,
            "modelKey": model_key,
            "name": meta["name"],
            "provider": meta["provider"],
            "model": meta["model"],
            "overallScore": overall,
            "meanOverallScore": mean_overall,
            "tracksCovered": len(track_map),
            "trackCount": len(TRACK_ORDER),
            "score": float(track_map.get(track, {}).get("score", 0.0)) if track else overall,
            "meanScore": float(track_map.get(track, {}).get("meanScore", 0.0)) if track else mean_overall,
            "runs": len(all_run_ids),
            "totalAttempts": sum(int(value.get("attempts", 1)) for value in track_map.values()),
            "repeatedTracks": len(repeated),
            "avgTrackStddev": round(sum(repeated_stds) / len(repeated_stds), 2) if repeated_stds else None,
            "bestElapsedMs": min(best_times) if best_times else None,
            "bestCostUsd": min(costs) if costs else None,
            "lastRunAt": meta["lastRunAt"],
            "tracks": track_map,
        }
        entries.append(entry)

    def cost_value(item: dict[str, Any]) -> float:
        return float(item["bestCostUsd"]) if item.get("bestCostUsd") is not None else float("inf")

    def elapsed_value(item: dict[str, Any]) -> float:
        return float(item["bestElapsedMs"]) if item.get("bestElapsedMs") is not None else float("inf")

    def sort_key(item: dict[str, Any]) -> tuple:
        score = -float(item["score"])
        mean_score = -float(item["meanScore"])
        coverage = -int(item["tracksCovered"])
        cost = cost_value(item)
        elapsed = elapsed_value(item)
        name = str(item["name"]).casefold()
        if sort == "coverage":
            return (coverage, score, cost, elapsed, name)
        if sort == "cost":
            return (cost, score, coverage, elapsed, name)
        if sort == "latency":
            return (elapsed, score, coverage, cost, name)
        if sort == "name":
            return (name, score, coverage, cost, elapsed)
        if sort == "mean":
            return (mean_score, score, coverage, cost, elapsed, name)
        return (score, coverage, cost, elapsed, name)

    entries.sort(key=sort_key)
    entries = entries[:limit]
    for index, entry in enumerate(entries, start=1):
        entry["rank"] = index
    manifest_id = next((row["manifest_id"] for row in runs.values() if row.get("manifest_id")), "")
    if not manifest_id and selected_manifest == current_manifest_hash():
        manifest_id = str(current_manifest().get("id") or "")
    return {
        "track": track or "all",
        "suiteVersion": suite,
        "manifestId": manifest_id,
        "manifestHash": selected_manifest,
        "manifestCurrent": selected_manifest == current_manifest_hash(),
        "sort": sort,
        "trackCount": len(TRACK_ORDER),
        "entries": entries,
        "totalModels": len(entries),
        "generatedAt": utcnow(),
    }

def published_run_for(db_path: str | Path, run_id: str) -> dict[str, Any] | None:
    row = get_run_internal(db_path, run_id)
    if row is None:
        return None
    return row

# ---------- multi-model incident consultations ----------


def _consultation_public(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    try:
        models = json.loads(data.get("models_json") or "[]")
    except json.JSONDecodeError:
        models = []
    try:
        run_ids = json.loads(data.get("run_ids_json") or "[]")
    except json.JSONDecodeError:
        run_ids = []
    try:
        task = json.loads(data.get("task_json") or "{}")
    except json.JSONDecodeError:
        task = {}
    return {
        "consultationId": data["consultation_id"],
        "owner": data["owner"],
        "taskId": data["task_id"],
        "taskTitle": data["task_title"],
        "task": task,
        "seed": int(data["seed"]),
        "models": models,
        "runIds": run_ids,
        "createdAt": data["created_at"],
    }


def _consultation_columns(db_path: str | Path, models: list[dict[str, Any]], run_ids: list[str],
                          *, include_result: bool) -> list[dict[str, Any]]:
    columns: list[dict[str, Any]] = []
    for index, model in enumerate(models):
        run_id = run_ids[index] if index < len(run_ids) else ""
        detail = get_run_detail(db_path, run_id) if run_id else None
        if detail is None:
            columns.append({
                "modelId": model.get("modelId", ""), "modelName": model.get("name", ""),
                "provider": model.get("provider", ""), "model": model.get("model", ""),
                "runId": run_id, "status": "missing", "percent": 0.0, "score": 0.0,
                "maxScore": 0.0, "passed": False, "passedTasks": 0, "totalTasks": 0,
                "error": "评测运行不存在", "elapsedMs": None, "inputTokens": 0, "outputTokens": 0,
                "result": None,
            })
            continue
        results = detail.get("results") or []
        result = results[0] if results else None
        column = {
            "modelId": model.get("modelId", ""), "modelName": model.get("name", ""),
            "provider": model.get("provider", ""), "model": model.get("model", ""),
            "runId": run_id, "status": detail["status"], "percent": detail["percent"],
            "score": detail["score"], "maxScore": detail["maxScore"],
            "passed": bool(result and result.get("passed")),
            "passedTasks": detail["passedTasks"], "totalTasks": detail["totalTasks"],
            "error": detail.get("error"), "elapsedMs": detail.get("elapsedMs"),
            "inputTokens": detail.get("inputTokens", 0), "outputTokens": detail.get("outputTokens", 0),
        }
        if include_result:
            column["result"] = result
        else:
            column["result"] = {
                "taskId": result.get("taskId") if result else "", "status": result.get("status") if result else "pending",
                "score": result.get("score", 0.0) if result else 0.0,
                "passed": bool(result.get("passed")) if result else False,
                "error": result.get("error") if result else None,
            } if result or detail["status"] == "completed" else None
        columns.append(column)
    return columns


def create_consultation(
    db_path: str | Path,
    *,
    owner: str,
    task: dict[str, Any],
    models: list[dict[str, Any]],
    run_ids: list[str],
    seed: int,
) -> dict[str, Any]:
    consultation_id = _eid("con")
    now = utcnow()
    conn = connect_eval(db_path)
    try:
        conn.execute(
            "INSERT INTO eval_consultations (consultation_id, owner, task_id, task_title, task_json, seed, "
            "models_json, run_ids_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                consultation_id, owner, str(task.get("taskId") or ""), str(task.get("title") or ""),
                json.dumps(task, ensure_ascii=False, sort_keys=True), int(seed),
                json.dumps(models, ensure_ascii=False), json.dumps(run_ids), now,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "consultationId": consultation_id, "owner": owner,
        "taskId": str(task.get("taskId") or ""), "taskTitle": str(task.get("title") or ""),
        "task": task, "seed": int(seed), "models": models, "runIds": run_ids, "createdAt": now,
    }


def get_consultation(db_path: str | Path, consultation_id: str, *, include_result: bool = True) -> dict[str, Any] | None:
    conn = connect_eval(db_path)
    try:
        row = conn.execute("SELECT * FROM eval_consultations WHERE consultation_id = ?", (consultation_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    item = _consultation_public(row)
    columns = _consultation_columns(db_path, item["models"], item["runIds"], include_result=include_result)
    item["columns"] = columns
    statuses = {str(column.get("status") or "") for column in columns}
    if not statuses or statuses <= {"completed"}:
        status = "completed"
    elif "failed" in statuses and statuses <= {"failed", "completed"}:
        status = "failed"
    elif "running" in statuses:
        status = "running"
    else:
        status = "queued"
    # A single failed model does not cancel the others; status stays completed-with-errors unless every model failed.
    if status == "failed" and any(column.get("status") == "completed" for column in columns):
        status = "completed"
    item["status"] = status
    item["completedModels"] = sum(1 for column in columns if column.get("status") == "completed")
    item["totalModels"] = len(columns)
    return item


def list_consultations(db_path: str | Path, owner: str | None = None, *, limit: int = 30) -> list[dict[str, Any]]:
    conn = connect_eval(db_path)
    try:
        if owner is None:
            rows = conn.execute(
                "SELECT * FROM eval_consultations ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM eval_consultations WHERE owner = ? ORDER BY created_at DESC, rowid DESC LIMIT ?",
                (owner, limit),
            ).fetchall()
    finally:
        conn.close()
    items: list[dict[str, Any]] = []
    for row in rows:
        item = _consultation_public(row)
        columns = _consultation_columns(db_path, item["models"], item["runIds"], include_result=False)
        item["columns"] = columns
        item["completedModels"] = sum(1 for column in columns if column.get("status") == "completed")
        item["totalModels"] = len(columns)
        if columns and all(column.get("status") == "completed" for column in columns):
            item["status"] = "completed"
        elif columns and any(column.get("status") == "running" for column in columns):
            item["status"] = "running"
        elif columns and all(column.get("status") in {"failed", "completed"} for column in columns):
            item["status"] = "failed" if any(column.get("status") == "completed" for column in columns) is False else "completed"
        else:
            item["status"] = "queued"
        items.append(item)
    return items

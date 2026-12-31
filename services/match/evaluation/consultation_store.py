"""Persistence for multi-model incident consultations (each column is an eval run)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .store import _eid, connect_eval, get_run_detail, get_run_summary, utcnow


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
        if include_result:
            detail = get_run_detail(db_path, run_id) if run_id else None
            result = ((detail.get("results") or [None])[0]) if detail else None
        else:
            detail = get_run_summary(db_path, run_id) if run_id else None
            first = detail.get("firstResult") if detail else None
            result = {
                "taskId": first.get("task_id", "") if first else "",
                "status": first.get("status", "pending") if first else "pending",
                "score": round(float(first.get("score") or 0.0), 4) if first else 0.0,
                "passed": bool(first.get("passed")) if first else False,
                "error": first.get("error") if first else None,
            } if first or (detail and detail["status"] == "completed") else None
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
        column["result"] = result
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

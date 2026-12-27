"""Run one evaluation job from the durable work queue.

The worker loads the server-side task snapshot, decrypts the model key just
before the first request, executes tasks sequentially, verifies each answer
deterministically and updates the run row after every task so the web UI can
poll live progress. Result rows are idempotent: a retried job skips finished
tasks instead of paying for them twice.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from ..secrets import cipher_from_env
from . import store
from .catalog import EvaluationTask
from .client import EvalModelConfig, EvalModelError, complete
from .verifiers import verify

logger = logging.getLogger("melee.eval")

SYSTEM_PROMPT = (
    "你是 melee 模型评测平台的参赛模型。请独立、准确地完成题目，"
    "严格遵守题目要求的输出格式，不要调用外部工具，不要编造事实。"
)


def _task_from_snapshot(data: dict[str, Any]) -> EvaluationTask:
    keys = {field: data[field] for field in EvaluationTask.__dataclass_fields__ if field in data}
    return EvaluationTask(**keys)


def _task_cost(model_row: dict[str, Any], input_tokens: int | None, output_tokens: int | None) -> float | None:
    price_in = model_row.get("price_input_per_mtok")
    price_out = model_row.get("price_output_per_mtok")
    if price_in is None and price_out is None:
        return None
    if input_tokens is None and output_tokens is None:
        return None
    return round(
        (int(input_tokens or 0) / 1_000_000.0) * float(price_in or 0)
        + (int(output_tokens or 0) / 1_000_000.0) * float(price_out or 0),
        8,
    )


def run_eval_job(db_path: str | Path, payload: dict[str, Any]) -> None:
    run_id = str(payload.get("runId") or "")
    if not run_id:
        return
    run = store.get_run_internal(db_path, run_id)
    if run is None or run["status"] in {"completed", "failed"}:
        return
    store.mark_run_running(db_path, run_id)

    tasks_data = store.get_run_snapshot(db_path, run_id)
    detail = store.get_run_detail(db_path, run_id) or {}
    existing = {item["taskId"]: item for item in detail.get("results") or []}
    model_row = store.get_model_internal(db_path, run["model_id"])
    if model_row is None or model_row.get("archived"):
        store.fail_run(db_path, run_id, "模型配置不存在或已归档")
        return
    cipher = cipher_from_env()
    if not cipher.enabled:
        store.fail_run(db_path, run_id, "MELEE_SECRET_KEY 未配置或格式无效，无法解密模型 API Key")
        return
    try:
        api_key = cipher.open(model_row["api_key_enc"])
    except Exception:  # noqa: BLE001 - 不把密钥或密文写进错误
        store.fail_run(db_path, run_id, "模型 API Key 解密失败，请重新登记模型")
        return

    config = EvalModelConfig(
        base_url=str(model_row["base_url"]),
        api_key=api_key,
        model=str(model_row["model"]),
        protocol=str(model_row["protocol"]),
        temperature=float(model_row["temperature"]),
        max_tokens=int(model_row["max_tokens"]),
        timeout_s=90.0,
        max_retries=1,
    )

    for raw_task in tasks_data:
        try:
            task = _task_from_snapshot(raw_task)
        except Exception as exc:  # noqa: BLE001 - 坏快照记一项错误，不崩 worker
            task_id = str(raw_task.get("id") or "unknown")
            store.save_result(
                db_path,
                run_id,
                task_id,
                status="error",
                error=f"任务快照无效：{type(exc).__name__}",
                check={"detail": "任务配置错误", "checks": []},
            )
            continue
        previous = existing.get(task.id)
        if previous is not None and previous.get("status") in {"done", "error"}:
            continue

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": task.prompt},
        ]
        max_tokens = int(model_row["max_tokens"])
        if task.max_output_tokens:
            max_tokens = min(max_tokens, int(task.max_output_tokens))
        try:
            completion = complete(config, messages, max_tokens=max_tokens)
        except EvalModelError as exc:
            store.save_result(
                db_path,
                run_id,
                task.id,
                status="error",
                error=exc.message[:1000],
                check={"detail": exc.message[:500], "checks": [{"name": "model_call", "ok": False, "detail": exc.message[:200]}]},
            )
            if exc.fatal:
                store.fail_run(db_path, run_id, exc.message)
                return
            continue

        verification = verify(task, completion.text)
        cost = _task_cost(model_row, completion.input_tokens, completion.output_tokens)
        store.save_result(
            db_path,
            run_id,
            task.id,
            status="done",
            score=verification.score,
            passed=verification.passed,
            elapsed_ms=completion.elapsed_ms,
            output=completion.text,
            check=verification.as_dict(),
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            cost_usd=cost,
        )

    store.finish_run(db_path, run_id)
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
from .environments import build_environment
from .models import VERIFIER_VERSION
from .verifiers import Verification, extract_json, verify

logger = logging.getLogger("melee.eval")

SYSTEM_PROMPT = (
    "你是 melee 模型评测平台的参赛模型。请独立、准确地完成题目，"
    "严格遵守题目要求的输出格式。如果题目明确提供了受控工具，只按题目给出的 JSON 协议使用这些工具；"
    "否则不要调用外部工具，不要编造事实。"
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


def _parse_action(text: str) -> dict[str, Any] | None:
    try:
        value = extract_json(text)
    except Exception:  # noqa: BLE001 - 模型输出格式任意，解析失败按无效动作处理
        return None
    if isinstance(value, dict) and isinstance(value.get("tool"), str) and value["tool"].strip():
        return value
    return None


def _verification_from_env(result: dict[str, Any]) -> Verification:
    checks = result.get("checks") if isinstance(result.get("checks"), list) else []
    return Verification(
        float(result.get("score") or 0.0),
        bool(result.get("passed")),
        str(result.get("detail") or ""),
        checks,
    )


def _safe_env_evaluate(env: Any, answer: str) -> Verification:
    try:
        return _verification_from_env(env.evaluate(answer))
    except Exception as exc:  # noqa: BLE001 - 单个环境验证异常不能拖垮整轮评测
        return Verification(
            0.0,
            False,
            f"环境验证异常：{type(exc).__name__}",
            [{"name": "environment", "ok": False, "detail": type(exc).__name__}],
        )


def _run_interactive(
    config: EvalModelConfig,
    task: EvaluationTask,
    max_tokens: int,
) -> dict[str, Any]:
    """Drive one deterministic tool environment for up to ``task.max_turns`` rounds."""
    try:
        env = build_environment(task.env_spec, 0)
    except Exception as exc:  # noqa: BLE001 - 环境配置错误记任务错误
        return {"status": "error", "error": f"交互环境配置错误：{type(exc).__name__}", "fatal": False,
                "verification": None, "output": "", "input_tokens": 0, "output_tokens": 0, "elapsed_ms": 0}

    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task.prompt},
    ]
    max_turns = max(1, min(int(task.max_turns or 1), 24))
    transcript: list[str] = []
    total_in = 0
    total_out = 0
    saw_usage = False
    elapsed_ms = 0
    verification: Verification | None = None

    for turn in range(1, max_turns + 1):
        try:
            completion = complete(config, messages, max_tokens=max_tokens)
        except EvalModelError as exc:
            return {"status": "error", "error": exc.message[:1000], "fatal": bool(exc.fatal),
                    "verification": None, "output": "\n".join(transcript)[:12000],
                    "input_tokens": total_in if saw_usage else None,
                    "output_tokens": total_out if saw_usage else None,
                    "elapsed_ms": elapsed_ms}
        if completion.input_tokens is not None or completion.output_tokens is not None:
            saw_usage = True
        total_in += int(completion.input_tokens or 0)
        total_out += int(completion.output_tokens or 0)
        elapsed_ms += int(completion.elapsed_ms or 0)
        messages.append({"role": "assistant", "content": completion.text})
        action = _parse_action(completion.text)
        if action is None:
            observation = (
                "ERROR: 无法解析工具调用。每轮只能输出一个 JSON 对象，"
                '例如 {"tool":"final","arguments":{"answer":"..."}}。'
            )
            transcript.append(f"[turn {turn}] {completion.text.strip()[:1200]}\n-> {observation}")
            messages.append({"role": "user", "content": observation})
            continue
        try:
            step = env.step(action)
            observation = step.observation
            done = bool(step.done)
            final_answer = step.final_answer
        except Exception as exc:  # noqa: BLE001 - 单个动作异常转成观察反馈，不崩 worker
            observation = f"ERROR: 工具执行失败：{type(exc).__name__}"
            done = False
            final_answer = ""
        transcript.append(
            f"[turn {turn}] {completion.text.strip()[:1200]}\n"
            f"-> {observation[:1200]}"
        )
        messages.append({"role": "user", "content": observation[:4000]})
        if done:
            verification = _safe_env_evaluate(env, final_answer)
            break

    if verification is None:
        verification = _safe_env_evaluate(env, "")
        verification.detail = f"达到最大轮数 {max_turns} 仍未调用 final；{verification.detail}" if verification.detail else (
            f"达到最大轮数 {max_turns} 仍未调用 final"
        )
    return {
        "status": "done",
        "error": None,
        "fatal": False,
        "verification": verification,
        "output": "\n".join(transcript)[:12000],
        "input_tokens": total_in if saw_usage else None,
        "output_tokens": total_out if saw_usage else None,
        "elapsed_ms": elapsed_ms,
    }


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
                verifier_version=str(run.get("verifier_version") or VERIFIER_VERSION),
            )
            continue
        previous = existing.get(task.id)
        if previous is not None and previous.get("status") in {"done", "error"}:
            continue

        verifier_version = str((task.scorer or {}).get("version") or run.get("verifier_version") or VERIFIER_VERSION)
        max_tokens = int(model_row["max_tokens"])
        if task.max_output_tokens:
            max_tokens = min(max_tokens, int(task.max_output_tokens))
        if task.mode == "interactive":
            try:
                outcome = _run_interactive(config, task, max_tokens)
            except Exception as exc:  # noqa: BLE001 - 交互执行意外异常记为任务错误，不中断整轮
                message = f"评测执行异常：{type(exc).__name__}"
                store.save_result(
                    db_path, run_id, task.id, status="error", error=message,
                    check={"detail": message, "checks": [{"name": "runner", "ok": False, "detail": type(exc).__name__}]},
                    verifier_version=verifier_version,
                )
                logger.warning("evaluation interactive task crashed: %s", type(exc).__name__)
                continue
            if outcome.get("error"):
                message = str(outcome["error"])[:1000]
                store.save_result(
                    db_path,
                    run_id,
                    task.id,
                    status="error",
                    error=message,
                    check={"detail": message[:500], "checks": [{"name": "model_call", "ok": False, "detail": message[:200]}]},
                    output=outcome.get("output") or "",
                    elapsed_ms=int(outcome.get("elapsed_ms") or 0),
                    input_tokens=outcome.get("input_tokens"),
                    output_tokens=outcome.get("output_tokens"),
                    cost_usd=_task_cost(model_row, outcome.get("input_tokens"), outcome.get("output_tokens")),
                    verifier_version=verifier_version,
                )
                if outcome.get("fatal"):
                    store.fail_run(db_path, run_id, message)
                    return
                continue
            verification = outcome["verification"]
            store.save_result(
                db_path,
                run_id,
                task.id,
                status="done",
                score=verification.score,
                passed=verification.passed,
                elapsed_ms=int(outcome.get("elapsed_ms") or 0),
                output=outcome.get("output") or "",
                check=verification.as_dict(),
                input_tokens=outcome.get("input_tokens"),
                output_tokens=outcome.get("output_tokens"),
                cost_usd=_task_cost(model_row, outcome.get("input_tokens"), outcome.get("output_tokens")),
                verifier_version=verifier_version,
            )
            continue

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": task.prompt},
        ]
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
                verifier_version=verifier_version,
            )
            if exc.fatal:
                store.fail_run(db_path, run_id, exc.message)
                return
            continue
        except Exception as exc:  # noqa: BLE001 - 意外异常隔离到本题，run 继续完成剩余题目
            message = f"评测执行异常：{type(exc).__name__}"
            store.save_result(
                db_path, run_id, task.id, status="error", error=message,
                check={"detail": message, "checks": [{"name": "runner", "ok": False, "detail": type(exc).__name__}]},
                verifier_version=verifier_version,
            )
            logger.warning("evaluation task crashed: %s", type(exc).__name__)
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
            verifier_version=verifier_version,
        )

    store.finish_run(db_path, run_id)
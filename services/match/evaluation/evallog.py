"""Inspect-AI-style EvalLog building for one deterministic evaluation run.

Output shape follows the useful subset of Inspect's ``EvalLog``: ``version``,
``status``, ``eval`` spec, ``plan`` (solver / scorer / sandbox), ``results``,
``stats`` (timing + model token usage), ``samples`` and sandbox isolation
metadata. It is intentionally public-safe: model API keys, hidden verifier
specs and environment seeds are never included.
"""

from __future__ import annotations

from typing import Any

from .manifest import MANIFEST_VERSION, manifest_summary
from .models import SUITE_VERSION, VERIFIER_VERSION

EVAL_LOG_VERSION = 2


def _status_of(run: dict[str, Any]) -> str:
    status = str(run.get("status") or "")
    if status == "completed":
        return "success"
    if status == "failed":
        return "error"
    return "started"


def _sample_of(run: dict[str, Any], result: dict[str, Any], task_meta: dict[str, Any]) -> dict[str, Any]:
    usage = {
        "input_tokens": result.get("inputTokens"),
        "output_tokens": result.get("outputTokens"),
        "total_tokens": (int(result.get("inputTokens") or 0) + int(result.get("outputTokens") or 0))
        if (result.get("inputTokens") is not None or result.get("outputTokens") is not None) else None,
        "cost_usd": result.get("costUsd"),
    }
    verifier_version = result.get("verifierVersion") or VERIFIER_VERSION
    metadata = {
        "track": result.get("track") or task_meta.get("track") or "",
        "title": result.get("title") or task_meta.get("title") or result.get("taskId") or "",
        "taskHash": task_meta.get("taskHash") or "",
        "verifierVersion": verifier_version,
        "scorer": task_meta.get("scorer") or {},
        "solver": task_meta.get("solver") or {},
        "sandbox": task_meta.get("sandbox") or {},
        "completedAt": result.get("updatedAt"),
    }
    return {
        "id": result.get("taskId") or "",
        "epoch": 1,
        "input": result.get("prompt") or "",
        "output": {
            "model": run.get("model") or "",
            "completion": result.get("output") or "",
        },
        "scores": {
            "score": {
                "value": float(result.get("score") or 0.0),
                "explanation": result.get("detail") or "",
                "metadata": {
                    "passed": bool(result.get("passed")),
                    "checks": result.get("checks") or [],
                    "verifierVersion": verifier_version,
                },
            }
        },
        "metadata": metadata,
        "status": result.get("status") or "pending",
        "error": result.get("error"),
        "elapsed_ms": result.get("elapsedMs"),
        "usage": usage,
    }


def build_eval_log(run: dict[str, Any], manifest: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a public-safe EvalLog for a run detail payload."""
    manifest_data = manifest or {}
    summary = manifest_summary(manifest_data) if manifest_data else {
        "id": run.get("manifestId") or "",
        "manifestHash": run.get("manifestHash") or "",
        "manifestVersion": MANIFEST_VERSION,
        "suiteVersion": run.get("suiteVersion") or SUITE_VERSION,
        "scorerVersion": run.get("verifierVersion") or VERIFIER_VERSION,
        "solverVersion": run.get("solverVersion") or "",
        "taskCount": int(run.get("totalTasks") or 0),
        "trackCount": 0,
        "tracks": list(run.get("tracks") or []),
    }
    tasks_by_id = {
        str(item.get("id")): item
        for item in (manifest_data.get("tasks") or [])
        if isinstance(item, dict) and item.get("id")
    }
    results = [item for item in (run.get("results") or []) if isinstance(item, dict)]
    samples = [_sample_of(run, item, tasks_by_id.get(str(item.get("taskId")), {})) for item in results]
    sandbox_policy = manifest_data.get("sandboxPolicy") or {
        "network": False,
        "hostFilesystem": False,
        "readOnlyHost": True,
        "submittedCodeExecution": "none",
    }
    model_key = str(run.get("modelKey") or run.get("model") or "model")
    input_tokens = int(run.get("inputTokens") or 0)
    output_tokens = int(run.get("outputTokens") or 0)
    total_tokens = input_tokens + output_tokens
    usage = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "cost_usd": run.get("costUsd"),
    }
    run_task_ids = {str(item.get("taskId") or "") for item in results}
    run_tasks = [item for task_id, item in tasks_by_id.items() if task_id in run_task_ids] if run_task_ids else list(tasks_by_id.values())
    steps = [
        {
            "solver": manifest_data.get("solverVersion") or run.get("solverVersion") or "solver-v1",
            "scorer": manifest_data.get("scorerVersion") or run.get("verifierVersion") or VERIFIER_VERSION,
            "scorers": sorted({str((item.get("scorer") or {}).get("name") or "") for item in run_tasks} - {""}),
            "sandbox": sandbox_policy,
        }
    ]
    return {
        "version": EVAL_LOG_VERSION,
        "status": _status_of(run),
        "eval": {
            "eval_id": run.get("runId") or "",
            "created": run.get("createdAt") or "",
            "task": str(summary["id"]),
            "model": run.get("model") or "",
            "model_provider": run.get("provider") or "",
            "config": {
                "profile": run.get("profile") or "",
                "seed": run.get("seed"),
                "tracks": list(run.get("tracks") or []),
                "manifestId": summary["id"],
                "manifestHash": summary["manifestHash"],
                "suiteVersion": summary["suiteVersion"],
            },
            "metadata": {
                "manifestId": summary["id"],
                "manifestHash": summary["manifestHash"],
                "manifestVersion": summary["manifestVersion"],
                "suiteVersion": summary["suiteVersion"],
                "scorerVersion": summary["scorerVersion"],
                "solverVersion": summary["solverVersion"],
                "sandbox": sandbox_policy,
                "melee": {"runId": run.get("runId") or "", "public": bool(run.get("public"))},
            },
        },
        "plan": {
            "name": "melee-eval-runner",
            "steps": steps,
        },
        "results": {
            "score": {"name": "overall", "value": float(run.get("score") or 0.0), "max_score": float(run.get("maxScore") or 0.0)},
            "percent": float(run.get("percent") or 0.0),
            "total_samples": int(run.get("totalTasks") or len(results)),
            "completed_samples": int(run.get("completedTasks") or 0),
            "passed_samples": int(run.get("passedTasks") or 0),
            "scores": [
                {
                    "name": "overall",
                    "scorer": "deterministic-mean",
                    "metrics": {
                        "accuracy": float(run.get("percent") or 0.0),
                        "passed": int(run.get("passedTasks") or 0),
                        "completed": int(run.get("completedTasks") or 0),
                    },
                }
            ],
        },
        "stats": {
            "started_at": run.get("startedAt") or "",
            "completed_at": run.get("finishedAt") or "",
            "elapsed_ms": run.get("elapsedMs"),
            "model_usage": {model_key: usage},
            "role_usage": {"solver": {"input_tokens": input_tokens, "output_tokens": output_tokens, "total_tokens": total_tokens}},
        },
        "error": ({"message": run.get("error")} if run.get("error") else None),
        "sandbox": {
            "version": sandbox_policy.get("version") or "",
            "network": bool(sandbox_policy.get("network", False)),
            "hostFilesystem": bool(sandbox_policy.get("hostFilesystem", False)),
            "readOnlyHost": bool(sandbox_policy.get("readOnlyHost", True)),
            "policy": sandbox_policy,
            "statement": "All evaluation tasks run server-side without network or host filesystem access; submitted code is never executed except read-only SQLite queries through an authorizer, and Web Coding HTML is scored statically.",
        },
        "samples": samples,
        "metadata": {
            "manifestId": summary["id"],
            "manifestHash": summary["manifestHash"],
            "taskCount": summary["taskCount"],
            "trackCount": summary["trackCount"],
            "tracks": summary["tracks"],
            "frozenAt": summary.get("frozenAt") or "",
            "verifierVersion": run.get("verifierVersion") or VERIFIER_VERSION,
            "solverVersion": run.get("solverVersion") or "",
        },
    }

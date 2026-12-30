"""Frozen evaluation manifest (Inspect-AI-style dataset/scorer contract).

The manifest freezes one suite: every task's public definition and full
definition hash, the scorer/solver/sandbox versions and the global isolation
policy. Runs store the manifest hash they were created under; leaderboards
only compare runs sharing one manifest hash.

The canonical manifest is built from the deterministic seed-0 catalogue, so its
hash is stable across processes and across API-created runs (which may pick a
random seed for per-seed hidden variants such as CTF flags).
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from typing import Any

from .catalog import TRACK_ORDER
from .models import (
    MANIFEST_DATE,
    SANDBOX_POLICY_VERSION,
    SOLVER_VERSION,
    SUITE_VERSION,
    VERIFIER_VERSION,
    EvaluationTask,
)
from .tasks_v2 import build_v2_tasks

MANIFEST_VERSION = 1
MANIFEST_ID = f"melee-{SUITE_VERSION}-{MANIFEST_DATE}"

SANDBOX_POLICY: dict[str, Any] = {
    "version": SANDBOX_POLICY_VERSION,
    "network": False,
    "hostFilesystem": False,
    "readOnlyHost": True,
    "submittedCodeExecution": "none; Web Coding HTML is scored statically and previewed client-side in a sandboxed iframe",
    "sql": "sqlite3 authorizer read-only; no ATTACH/PRAGMA writes or file access",
    "toolEnvironment": "in-process deterministic simulation; no network and no host filesystem",
    "verifierProcess": "server-side deterministic Python verifiers, no LLM judge",
}


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def task_hash(task: EvaluationTask) -> str:
    """Stable hash over the complete server-side task definition."""
    return sha256_text(canonical_json(task.snapshot()))


def manifest_task_entry(task: EvaluationTask) -> dict[str, Any]:
    public = task.public()
    public["taskHash"] = task_hash(task)
    return public


def build_manifest(tasks: list[EvaluationTask] | None = None, *, frozen_at: str = MANIFEST_DATE) -> dict[str, Any]:
    """Build a deterministic manifest from a task list (seed-0 catalogue by default)."""
    items = list(tasks if tasks is not None else build_v2_tasks(0))
    items.sort(key=lambda task: task.id)
    tracks = [track for track in TRACK_ORDER if any(task.track == track for task in items)]
    tasks_entries = [manifest_task_entry(task) for task in items]
    body: dict[str, Any] = {
        "id": f"melee-{SUITE_VERSION}-{frozen_at}",
        "manifestVersion": MANIFEST_VERSION,
        "suiteVersion": SUITE_VERSION,
        "frozenAt": frozen_at,
        "scorerVersion": VERIFIER_VERSION,
        "solverVersion": SOLVER_VERSION,
        "sandboxPolicy": dict(SANDBOX_POLICY),
        "taskCount": len(tasks_entries),
        "trackCount": len(tracks),
        "tracks": tracks,
        "tasks": tasks_entries,
    }
    body["manifestHash"] = sha256_text(canonical_json(body))
    return body


@lru_cache(maxsize=1)
def current_manifest() -> dict[str, Any]:
    return build_manifest()


def current_manifest_hash() -> str:
    return str(current_manifest()["manifestHash"])


def manifest_summary(manifest: dict[str, Any] | None = None) -> dict[str, Any]:
    data = manifest or current_manifest()
    return {
        "id": data.get("id") or MANIFEST_ID,
        "manifestHash": data.get("manifestHash") or "",
        "manifestVersion": int(data.get("manifestVersion") or MANIFEST_VERSION),
        "suiteVersion": data.get("suiteVersion") or SUITE_VERSION,
        "frozenAt": data.get("frozenAt") or MANIFEST_DATE,
        "scorerVersion": data.get("scorerVersion") or VERIFIER_VERSION,
        "solverVersion": data.get("solverVersion") or SOLVER_VERSION,
        "taskCount": int(data.get("taskCount") or len(data.get("tasks") or [])),
        "trackCount": int(data.get("trackCount") or 0),
        "tracks": list(data.get("tracks") or []),
    }


def manifest_matches_current(manifest_hash: str | None) -> bool:
    return bool(manifest_hash) and str(manifest_hash) == current_manifest_hash()

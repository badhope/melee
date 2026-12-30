"""Evaluation suite task model (split from catalog to avoid import cycles)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

SUITE_VERSION = "eval-v2"
VERIFIER_VERSION = "verifier-v1"
SOLVER_VERSION = "solver-v1"
SYSTEM_PROMPT_VERSION = "system-prompt-v1"
SANDBOX_POLICY_VERSION = "sandbox-policy-v1"
MANIFEST_DATE = "2026-12-30"


@dataclass
class EvaluationTask:
    id: str
    track: str
    title: str
    category: str
    difficulty: str
    prompt: str
    answer_format: str
    points: float = 1.0
    tags: list[str] = field(default_factory=list)
    verifier: dict[str, Any] = field(default_factory=dict)
    max_output_tokens: int | None = None
    version: str = SUITE_VERSION
    # Interactive multi-turn tasks: runner loops over JSON tool calls against a deterministic environment.
    mode: str = "single"
    max_turns: int = 1
    env_spec: dict[str, Any] = field(default_factory=dict)
    # Inspect-AI-style explicit task declaration: every sample names the
    # dataset row, solver, scorer and sandbox policy that produced it.
    dataset: dict[str, Any] = field(default_factory=dict)
    solver: dict[str, Any] = field(default_factory=dict)
    scorer: dict[str, Any] = field(default_factory=dict)
    sandbox: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.dataset:
            self.dataset = {
                "name": f"melee/{self.version}",
                "sampleId": self.id,
                "track": self.track,
                "version": self.version,
            }
        interactive = self.mode == "interactive"
        if not self.solver:
            self.solver = {
                "name": "tool_loop" if interactive else "single_turn",
                "version": SOLVER_VERSION,
                "maxTurns": max(1, int(self.max_turns or 1)) if interactive else 1,
                "systemPromptVersion": SYSTEM_PROMPT_VERSION,
            }
        kind = str(self.verifier.get("kind") or "unknown")
        if not self.scorer:
            self.scorer = {
                "name": kind,
                "version": VERIFIER_VERSION,
                "deterministic": True,
                "llmJudge": False,
            }
        if not self.sandbox:
            self.sandbox = default_sandbox_for(kind, interactive)

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "track": self.track,
            "title": self.title,
            "category": self.category,
            "difficulty": self.difficulty,
            "prompt": self.prompt,
            "answerFormat": self.answer_format,
            "points": self.points,
            "tags": list(self.tags),
            "version": self.version,
            "mode": self.mode,
            "maxTurns": self.max_turns,
            "requiresTools": self.mode == "interactive",
            "dataset": dict(self.dataset),
            "solver": dict(self.solver),
            "scorer": dict(self.scorer),
            "sandbox": dict(self.sandbox),
        }

    def snapshot(self) -> dict[str, Any]:
        return asdict(self)


def default_sandbox_for(kind: str, interactive: bool = False) -> dict[str, Any]:
    """Declarative sandbox policy for one evaluation sample."""
    if interactive or kind == "interactive":
        return {
            "kind": "in-process-tool-environment",
            "version": SANDBOX_POLICY_VERSION,
            "network": False,
            "hostFilesystem": False,
            "readOnlyHost": True,
            "simulatedState": True,
            "timeoutSeconds": 300,
        }
    if kind == "sql":
        return {
            "kind": "sqlite-readonly-authorizer",
            "version": SANDBOX_POLICY_VERSION,
            "network": False,
            "hostFilesystem": False,
            "readOnlyHost": True,
            "timeoutSeconds": 30,
        }
    if kind == "web_html_spec":
        return {
            "kind": "static-html-scorer",
            "version": SANDBOX_POLICY_VERSION,
            "network": False,
            "hostFilesystem": False,
            "readOnlyHost": True,
            "timeoutSeconds": 60,
        }
    return {
        "kind": "static-text-scorer",
        "version": SANDBOX_POLICY_VERSION,
        "network": False,
        "hostFilesystem": False,
        "readOnlyHost": True,
        "timeoutSeconds": 60,
    }

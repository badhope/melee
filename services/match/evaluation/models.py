"""Evaluation suite task model (split from catalog to avoid import cycles)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

SUITE_VERSION = "eval-v2"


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
        }

    def snapshot(self) -> dict[str, Any]:
        return asdict(self)

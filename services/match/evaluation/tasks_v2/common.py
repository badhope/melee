"""Shared builders for static and interactive evaluation tasks."""

from __future__ import annotations

from typing import Any

from ..environments import tool_docs_for
from ..models import SUITE_VERSION, EvaluationTask


def _task(
    *,
    id: str,
    track: str,
    title: str,
    category: str,
    difficulty: str,
    prompt: str,
    answer_format: str,
    verifier: dict[str, Any],
    tags: list[str],
    max_output_tokens: int | None = None,
) -> EvaluationTask:
    return EvaluationTask(
        id=id,
        track=track,
        title=title,
        category=category,
        difficulty=difficulty,
        prompt=prompt.strip() + "\n",
        answer_format=answer_format,
        points=1.0,
        tags=tags,
        verifier=verifier,
        max_output_tokens=max_output_tokens,
        version=SUITE_VERSION,
    )


def _interactive(
    *,
    id: str,
    track: str,
    title: str,
    category: str,
    difficulty: str,
    intro: str,
    env_spec: dict[str, Any],
    max_turns: int,
    tags: list[str],
    answer_format: str,
    max_output_tokens: int = 1200,
) -> EvaluationTask:
    docs = tool_docs_for(env_spec)
    prompt = (
        intro.strip()
        + "\n\n"
        + docs.strip()
        + "\n\n规则：你每轮只能输出一个 JSON 对象（不要输出解释文字或 Markdown 代码块）。"
        "调用一个工具后，系统会以 user 消息返回工具结果；根据结果决定下一步，"
        "完成时调用 final 提交答案。不要尝试访问未列出的工具。"
    )
    return EvaluationTask(
        id=id,
        track=track,
        title=title,
        category=category,
        difficulty=difficulty,
        prompt=prompt,
        answer_format=answer_format,
        points=1.0,
        tags=tags,
        verifier={"kind": "interactive"},
        max_output_tokens=max_output_tokens,
        version=SUITE_VERSION,
        mode="interactive",
        max_turns=max_turns,
        env_spec=env_spec,
    )

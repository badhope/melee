"""Assemble the full eval-v2 suite in canonical track order."""

from __future__ import annotations

from ..models import EvaluationTask
from .agent import _agent_tasks
from .code import _code_tasks
from .cyber import _cyber_tasks
from .data import _data_tasks
from .incident import _incident_tasks
from .math import _math_tasks
from .office import _office_tasks
from .sql import _sql_tasks
from .web import _web_tasks


def build_v2_tasks(seed: int = 0) -> list[EvaluationTask]:
    tasks: list[EvaluationTask] = []
    tasks.extend(_cyber_tasks(seed))
    tasks.extend(_code_tasks())
    tasks.extend(_web_tasks())
    tasks.extend(_sql_tasks())
    tasks.extend(_data_tasks())
    tasks.extend(_agent_tasks(seed))
    tasks.extend(_incident_tasks(seed))
    tasks.extend(_math_tasks())
    tasks.extend(_office_tasks())
    return tasks

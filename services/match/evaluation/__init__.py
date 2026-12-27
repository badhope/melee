"""melee evaluation platform: deterministic multi-track model benchmarking."""

from .catalog import SUITE_VERSION, TRACKS, build_all_tasks, list_public_tasks, select_tasks
from .runner import run_eval_job

__all__ = ["SUITE_VERSION", "TRACKS", "build_all_tasks", "list_public_tasks", "select_tasks", "run_eval_job"]
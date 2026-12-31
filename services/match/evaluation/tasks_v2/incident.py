"""Production-incident response track (incident specs -> interactive drills)."""

from __future__ import annotations

from ..incidents import incident_specs
from ..models import EvaluationTask
from .common import _interactive


def _incident_tasks(seed: int) -> list[EvaluationTask]:
    """真实生产事故会诊演练：查指标/日志/变更/配置/拓扑/runbook → 执行安全缓解 → 提交根因结论。"""
    tasks: list[EvaluationTask] = []
    for spec in incident_specs(seed):
        intro = (
            "你是大型互联网平台的值班 SRE。现在发生一起 P1 生产事故，需要你独立完成会诊："
            "先收集证据、定位根因，再在 runbook 中选择并执行安全的缓解动作，最后提交结构化结论。\n\n"
            f"事故标题：{spec['title']}\n"
            f"核心服务：{spec['service']}\n"
            f"告警：{spec['alert']}\n"
            f"约束：{spec['context']}\n\n"
            "要求：\n"
            "1. 必须调用工具查看证据，证据 id（EV-...）只能引用实际在工具输出中看到的条目；\n"
            "2. 根因必须使用下方「标准根因代码」中的精确代码；\n"
            "3. 缓解动作必须来自 get_runbook，且必须先调用 apply_mitigation 执行；禁止动作不要尝试；\n"
            "4. final 的 answer 必须是 JSON 对象：root_cause / evidence（EV id 数组）/ mitigation（动作 id）/"
            "rollback（需要回滚的发布或配置对象 id，无需回滚填 none）/ summary（一句话说明根因与恢复动作）。"
        )
        tasks.append(
            _interactive(
                id=spec["scenarioId"],
                track="incident",
                title=spec["title"],
                category="incident-response",
                difficulty="hard",
                intro=intro,
                env_spec=spec,
                max_turns=12,
                tags=["工程", "运维", "事故会诊", "工具调用", "变更安全"],
                answer_format="JSON 对象（root_cause / evidence / mitigation / rollback / summary）",
                max_output_tokens=1200,
            )
        )
    return tasks

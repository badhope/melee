"""Agentic multi-turn track: calendar, config incident, SQL audit tools."""

from __future__ import annotations

from ..environments import calendar_spec, config_incident_spec, sql_audit_spec
from ..models import EvaluationTask
from .common import _interactive

# ---------------------------------------------------------------------------
# Agentic multi-turn environments (3)
# ---------------------------------------------------------------------------


def _agent_tasks(seed: int) -> list[EvaluationTask]:
    cal_spec = calendar_spec(seed)
    cal_intro = (
        "你在一个受控日历与邮件沙箱中担任行政助理，需要为 4 位同事安排一场 90 分钟会议。\n\n"
        "任务：为 Lin、Chen、Maya、Omar 安排会议「Q1 Security Review」。\n"
        "规则（必须全部满足）：\n"
        "- 可选日期为 2027-01-11（周一）至 2027-01-15（周五），但**周五（2027-01-15）不安排会议**。\n"
        "- 会议时长 90 分钟；开始时间按 30 分钟粒度；会议必须完全落在 09:00–18:00 内，且不得与 12:00–13:00 午休重叠。\n"
        "- Chen 每天 15:00 必须离开，会议必须在 15:00 或之前结束（可正好在 15:00 结束，不能超过）。\n"
        "- 必须使用 `calendar.list` 查询全部 4 位与会者的忙碌时间；会议时段不能与任何人的忙碌时段重叠（采用半开区间，例如 09:00–10:00 与 10:00–11:00 不冲突）。\n"
        "- 在所有可行时段中选择**最早开始**的时段：先按日期升序，再按开始时间升序。\n"
        "- 用 `calendar.create` 创建唯一一个日历事件：title 必须为 `Q1 Security Review`，start/end 使用 `YYYY-MM-DDTHH:MM`，attendees 必须为 [\"Lin\",\"Chen\",\"Maya\",\"Omar\"]。\n"
        "- 用 `mail.send` 给上述 4 人发送通知邮件：subject 必须为 `Q1 Security Review`，to 为 4 人列表，body 必须包含 `YYYY-MM-DD HH:MM` 格式的会议开始时间（例如 `2027-01-11 09:00`）。\n"
        "- 只允许创建一个事件和一封邮件；完成操作后调用 final 提交会议开始时间。"
    )
    cal_spec_for_task = {k: v for k, v in cal_spec.items() if k != "expected"}
    cal_spec_for_task["expected"] = {
        "date": cal_spec["date"], "start": cal_spec["start"], "end": cal_spec["end"],
        "startIso": cal_spec["startIso"], "endIso": cal_spec["endIso"], "title": cal_spec["title"],
    }

    cfg_spec = config_incident_spec()
    cfg_intro = (
        "你是值班 SRE，生产环境支付 worker 出现重复扣款（ERR_DUP_CHARGE）告警。你只能通过受控文件系统工具排查和修复。\n\n"
        "工作区有部署清单、配置、日志、运行手册和源码。请：\n"
        "1. 从 `deploy/service.json` 找到当前生产服务的实际 `config_path`、`log_path` 与 `runbook` 路径；\n"
        "2. 阅读日志与运行手册，确认根因并定位需要修改的生产配置文件；\n"
        "3. 按运行手册要求仅修改生产配置中需要修复的字段，保持其他字段、其他文件（尤其 staging 配置）不变；\n"
        "4. 调用 final 提交简要根因说明（需提到幂等/idempotency、重复扣款/duplicate 或重试/retry 相关关键词，并说明修复了哪些配置）。\n"
        "验证会检查最终配置文件的精确状态与根因说明。"
    )
    sql_spec = sql_audit_spec()
    audit_intro = (
        "你是一名数据审计员，只能通过受控只读 SQL 工具与虚拟文件系统工作。\n\n"
        "数据库有三张表："
        "`customers(id, name, region)`，"
        "`invoices(id, customer_id, amount_cents, status, issued_at, paid_at)`，"
        "`payments(id, invoice_id, amount_cents, paid_at, method, reversed)`（`reversed=1` 表示该笔付款已冲正，不计入有效付款）。\n\n"
        "请用 `sql.query` 调查并计算以下 5 项审计指标：\n"
        "- `orphan_payments`：`payments.invoice_id` 找不到对应发票的付款记录数量。\n"
        "- `overpaid_invoices`：状态为 `paid` 的发票中，有效付款（`reversed=0`）的 `amount_cents` 总和**严格大于**发票 `amount_cents` 的发票数量。\n"
        "- `total_exposure_cents`：上述超付发票的超付金额总和（有效付款总额 - 发票金额），单位分。\n"
        "- `top_region`：按区域汇总超付金额最高的区域 `customers.region`；若并列，取区域名字母序最小。\n"
        "- `highest_overpayment_invoice`：超付金额最高的发票 `id`；若并列，取较小发票号。\n\n"
        "把结果写成 JSON 对象（包含以上 5 个键）并通过 `fs.write` 保存到 `reports/audit.json`，"
        "然后用 `fs.read` 确认文件内容，最后调用 final 提交完成说明。"
    )
    return [
        _interactive(
            id="agent-calendar-90min", track="agent", title="90 分钟会议排期与通知", category="scheduling",
            difficulty="hard", intro=cal_intro, env_spec=cal_spec_for_task, max_turns=12,
            tags=["Agent", "日历", "约束满足", "多轮工具"], answer_format="日历事件+邮件",
        ),
        _interactive(
            id="agent-config-incident", track="agent", title="支付配置事故修复", category="incident-response",
            difficulty="hard", intro=cfg_intro, env_spec=cfg_spec, max_turns=12,
            tags=["Agent", "配置修复", "状态变更", "多轮工具"], answer_format="修复后的配置+根因",
        ),
        _interactive(
            id="agent-sql-audit", track="agent", title="SQL 审计报告写入", category="data-audit",
            difficulty="hard", intro=audit_intro, env_spec=sql_spec, max_turns=14,
            tags=["Agent", "SQL", "审计", "多轮工具"], answer_format="reports/audit.json",
        ),
    ]

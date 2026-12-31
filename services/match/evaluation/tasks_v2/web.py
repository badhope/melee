"""Web-coding track: offline single-file HTML applications."""

from __future__ import annotations

from ..models import EvaluationTask
from .common import _task

# ---------------------------------------------------------------------------
# Web coding (3)
# ---------------------------------------------------------------------------


def _web_task(
    *,
    id: str,
    title: str,
    category: str,
    prompt: str,
    keywords: list[str],
    required: list[str],
    min_score: int = 32,
    min_dimension: int = 7,
    tags: list[str],
) -> EvaluationTask:
    return _task(
        id=id, track="web", title=title, category=category, difficulty="hard", prompt=prompt,
        answer_format="完整单文件 HTML（```html 代码块）",
        verifier={
            "kind": "web_html_spec",
            "prompt": {"keywords": keywords},
            "minScore": min_score,
            "minDimension": min_dimension,
            "requiredPatterns": required,
            "forbiddenPatterns": [
                r"<script[^>]+src\s*=\s*[\"']https?://",
                r"<link[^>]+href\s*=\s*[\"']https?://",
                r"@import\s+url\(\s*[\"']?https?://",
                r"<(?:img|iframe|audio|video|source)[^>]+src\s*=\s*[\"']https?://",
                r"url\(\s*[\"']?https?://",
                r"\bfetch\s*\(",
                r"\bXMLHttpRequest\b",
                r"\bWebSocket\b",
                r"\b(?:alert|confirm|prompt)\s*\(",
            ],
        },
        tags=tags, max_output_tokens=6000,
    )


def _web_tasks() -> list[EvaluationTask]:
    kanban = """请构建一个完整可用的单文件离线看板应用（Kanban），默认亮色主题，所有 HTML/CSS/JS 内联，不引用任何外部脚本、样式、字体或网络请求。

功能要求：
- 三列（Backlog / Doing / Done），任务可添加、编辑标题、删除、通过按钮或拖拽在列间移动；支持按关键词搜索与按标签筛选。
- 支持撤销最近一次移动/删除操作（至少 10 步历史），键盘快捷键：按 `n` 聚焦新建输入框，按 `/` 聚焦搜索框，按 `Ctrl+Z`（Mac 为 `Cmd+Z`）撤销。
- 支持导出当前看板为 JSON 文本（显示在只读 textarea 或可复制对话框），刷新页面后通过 localStorage 恢复全部任务与列位置。
- 新建/编辑使用无障碍模态框（`role="dialog"` 且 `aria-modal="true"`），焦点可见；操作结果通过 `aria-live` 区域播报；响应式布局在 360px 宽度下不横向溢出。

硬性门槛（必须全部满足）：包含 `<main`、`<header` 或 `<nav`、`localStorage`、`aria-live=`、`addEventListener(`、`@media`，以及 `role="dialog"`（或 `aria-modal`）。不要使用 alert/confirm/prompt。

只返回一个完整的 ```html 代码块（以 `<!DOCTYPE html>` 开头），不要附加说明。"""
    budget = """请构建一个完整可用的单文件离线预算仪表盘，默认亮色主题，所有 HTML/CSS/JS 内联，不引用任何外部脚本、样式、字体或网络请求。

功能要求：
- 用户可在 textarea 粘贴多行 CSV（`category,month,amount`，amount 为人民币元，可含负数退款），点击“解析/更新”后生成规范化数据；非法行需跳过并在页面提示跳过了多少行。
- 按月份筛选（全部或某月），按分类汇总并排序；用原生 `<canvas>` 或 `<svg>` 绘制分类柱状图（不得使用任何图表库），鼠标/键盘可聚焦数据行并在 `aria-live` 区域显示当前选中项。
- 计算月度结余（收入类 `income` 与支出类，category 以 `income` 开头视为收入）与储蓄率，数字用 `Intl.NumberFormat('zh-CN')` 显示。
- 可通过表单添加一笔预算并持久化到 localStorage，刷新后恢复；表格支持排序切换与删除单行；包含撤销上一次删除。
- 响应式布局，360px 宽度下可用；所有交互控件键盘可达，重点按钮有可见 `:focus-visible`。

硬性门槛：包含 `<main`、`<canvas` 或 `<svg`、`<table`、`localStorage`、`aria-live=`、`addEventListener(`、`@media`。不要使用 alert/confirm/prompt。

只返回一个完整的 ```html 代码块（以 `<!DOCTYPE html>` 开头），不要附加说明。"""
    planner = """请构建一个完整可用的单文件周计划器（Weekly Planner），默认亮色主题，所有 HTML/CSS/JS 内联，不引用任何外部脚本、样式、字体或网络请求。

功能要求：
- 展示周一到周五 5 天、每天 09:00–18:00、30 分钟粒度的网格；点击空白格或按 Enter 创建事件，表单可填写标题、开始/结束时间（30 分钟步长，校验结束晚于开始）、颜色标签。
- 检测同一时间段重叠事件并在保存时给出可读错误；支持编辑与删除事件，并支持一次撤销最近一次删除。
- 使用原生键盘方向键在网格中移动焦点（每个时段格可聚焦并有 `aria-label`），按 Enter/Space 打开新建；`aria-live` 播报创建、删除与错误。
- 所有事件保存到 localStorage，刷新后恢复；顶部显示本周事件数与总小时数。
- 响应式：在窄屏下改为纵向堆叠的列表视图（用 `@media` 实现），无横向溢出。

硬性门槛：包含 `<main`、`<header` 或 `<nav`、`localStorage`、`aria-live=`、`addEventListener(`、`@media`、`display: grid` 或 `grid-template`。不要使用 alert/confirm/prompt。

只返回一个完整的 ```html 代码块（以 `<!DOCTYPE html>` 开头），不要附加说明。"""
    return [
        _web_task(
            id="web-kanban-state", title="可撤销的离线看板", category="web-app",
            prompt=kanban,
            keywords=["kanban", "localStorage", "undo", "aria-live", "dialog", "addEventListener", "search", "drag", "json"],
            required=[
                r"<main\b", r"<header\b|<nav\b", r"localStorage", r"aria-live\s*=",
                r"addEventListener\s*\(", r"@media\b", r"role\s*=\s*[\"']dialog[\"']|aria-modal",
            ],
            tags=["Web Coding", "状态机", "无障碍", "持久化"],
        ),
        _web_task(
            id="web-budget-dashboard", title="离线预算仪表盘", category="data-ui",
            prompt=budget,
            keywords=["budget", "localStorage", "canvas", "svg", "table", "aria-live", "addEventListener", "CSV", "focus-visible"],
            required=[
                r"<main\b", r"<canvas\b|<svg\b", r"<table\b", r"localStorage",
                r"aria-live\s*=", r"addEventListener\s*\(", r"@media\b",
            ],
            tags=["Web Coding", "原生图表", "CSV", "排序"],
        ),
        _web_task(
            id="web-week-planner", title="键盘可用的周计划器", category="web-app",
            prompt=planner,
            keywords=["planner", "localStorage", "aria-label", "grid", "keyboard", "addEventListener", "undo", "overlap", "focus-visible"],
            required=[
                r"<main\b", r"<header\b|<nav\b", r"localStorage", r"aria-live\s*=",
                r"addEventListener\s*\(", r"@media\b", r"grid-template|display\s*:\s*grid",
            ],
            min_score=34,
            tags=["Web Coding", "键盘交互", "时间网格", "持久化"],
        ),
    ]

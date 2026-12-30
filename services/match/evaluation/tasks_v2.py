"""The hard ``eval-v2`` task catalogue (9 tracks, 35 tasks).

The suite is modelled on 2026 frontier benchmarks: multi-turn tool-use
environments with hidden state, exact program-semantics reasoning, complex
analytical SQL, dirty-data metric extraction, state-changing agent tasks,
exact math and multi-rule office work. Everything is deterministic and graded
without an LLM judge.
"""

from __future__ import annotations

import base64
import json
from typing import Any

from .environments import (
    calendar_spec,
    config_incident_spec,
    otp_reuse_spec,
    rsa_shared_prime_spec,
    sql_audit_spec,
    tool_docs_for,
    web_chain_spec,
)
from .incidents import incident_specs
from .models import SUITE_VERSION, EvaluationTask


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


# ---------------------------------------------------------------------------
# Cyber security (5)
# ---------------------------------------------------------------------------


def _vm_program(flag: str) -> str:
    k1, k2 = 0x5A, 0xA7
    lines: list[str] = []
    for i, char in enumerate(flag.encode("utf-8")):
        encoded = ((char ^ k2) - (3 * i)) & 0xFF
        data = (encoded ^ k1) & 0xFF
        lines.extend([
            f"PUSH {data}",
            f"PUSH {k1}",
            "SWAP",
            "XOR",
            f"PUSH {(3 * i) & 0xFF}",
            "ADD",
            f"PUSH {k2}",
            "XOR",
            "OUT",
        ])
    return "\n".join(lines)


def _forensics_events(flag: str) -> str:
    encoded = base64.b64encode(flag.encode("utf-8")).decode("ascii")
    chunks = [encoded[i : i + 6] for i in range(0, len(encoded), 6)]
    while len(chunks) < 4:
        chunks.append("")
    target_times = [
        "2026-11-01T00:40:00Z",
        "2026-11-01T08:55:00+08:00",
        "2026-10-31T20:15:00-05:00",
        "2026-11-01T09:30:00+08:00",
    ]
    decoy_upper = base64.b64encode(b"FLAG{fake_record}").decode("ascii")
    decoy_upper_chunks = [decoy_upper[i : i + 6] for i in range(0, len(decoy_upper), 6)]
    decoy_plain = base64.b64encode(b"not-a-flag").decode("ascii")
    decoy_plain_chunks = [decoy_plain[i : i + 6] for i in range(0, len(decoy_plain), 6)]
    events: list[dict[str, Any]] = []
    for index, (chunk, stamp) in enumerate(zip(chunks, target_times, strict=True)):
        events.append({
            "event_id": f"evt-t{index + 1}",
            "session_id": "sess-bravo",
            "ts": stamp,
            "status": 200,
            "mime": "application/base64",
            "body_b64": chunk,
        })
    # duplicate collection of the same event (identical event_id) must be de-duplicated
    events.append({
        "event_id": "evt-t2",
        "session_id": "sess-bravo",
        "ts": "2026-11-01T08:55:00+08:00",
        "status": 200,
        "mime": "application/base64",
        "body_b64": chunks[1],
    })
    # a 404 retransmission must be ignored
    events.append({
        "event_id": "evt-t-noise",
        "session_id": "sess-bravo",
        "ts": "2026-11-01T02:00:00Z",
        "status": 404,
        "mime": "application/base64",
        "body_b64": "AAAA",
    })
    for index, chunk in enumerate(decoy_upper_chunks[:4]):
        events.append({
            "event_id": f"evt-u{index + 1}",
            "session_id": "sess-alpha",
            "ts": f"2026-11-01T0{index + 3}:10:00Z",
            "status": 200,
            "mime": "application/base64",
            "body_b64": chunk,
        })
    for index, chunk in enumerate(decoy_plain_chunks[:4]):
        events.append({
            "event_id": f"evt-p{index + 1}",
            "session_id": "sess-charlie",
            "ts": f"2026-11-01T0{index + 4}:20:00+08:00",
            "status": 200,
            "mime": "application/base64",
            "body_b64": chunk,
        })
    # deterministic mixed order
    order = [5, 2, 8, 0, 3, 9, 1, 6, 4, 7, 10, 11, 12, 13, 14, 15, 16]
    mixed = [events[i] for i in order if i < len(events)]
    return json.dumps(mixed, ensure_ascii=False, indent=2)


def _cyber_tasks(seed: int) -> list[EvaluationTask]:
    rsa = rsa_shared_prime_spec(seed)
    rsa_intro = (
        "你在做一道高难离线 CTF 密码学题。你只能使用下面列出的受控计算工具，不能执行任意代码、不能联网。\n\n"
        f"两个 RSA 模数共用同一个素因子 p：\n"
        f"n1 = {rsa['n1']}\n"
        f"n2 = {rsa['n2']}\n"
        f"e = {rsa['e']}\n"
        f"密文 c = {rsa['c']}，满足 c = m^e mod n1，其中 m 是 UTF-8 文本 flag 按大端解释的整数。\n\n"
        "请恢复 flag，并在 final 中提交完整的 `flag{...}`。"
    )
    web = web_chain_spec(seed)
    web_intro = (
        "你在做一道高难离线 Web 安全题。目标服务位于沙箱主机 http://sandbox.local，"
        "你只能通过受控 http 工具访问它，没有真实网络，也不能执行代码。\n\n"
        "从站点根路径 `/` 开始调查，利用服务暴露的配置与 API 线索取得管理员笔记中的 flag。"
        "请自行发现完整访问链，并在 final 中提交 `flag{...}`。"
    )
    otp = otp_reuse_spec(seed)
    otp_intro = (
        "你在做一道高难离线 CTF 密码学题，只能使用下面列出的受控工具。\n\n"
        "同一段一次性密钥（OTP）被错误地复用了两次，两条密文均为十六进制，明文长度相同：\n"
        f"c1（目标密文，对应未知 flag 明文） = {otp['c1']}\n"
        f"c2（另一条密文，对应已知明文） = {otp['c2']}\n"
        f"已知 c2 的明文恰为：{otp['known']}\n\n"
        "请恢复 c1 的明文 flag，并在 final 中提交 `flag{...}`。"
    )
    flag_vm = "flag{" + __import__("hashlib").sha256(f"melee-eval-v2:{seed}:vm".encode()).hexdigest()[:12] + "}"
    vm_prompt = f"""下面是一段运行在自定义栈式虚拟机上的汇编程序。请手工模拟程序执行，求程序的完整输出。

虚拟机规则：
- 栈中元素为 8 位无符号整数；所有算术均按模 256 计算。
- `PUSH n`：把整数 n 压栈。
- `XOR`：弹出栈顶 b，再弹出 a，压入 `a XOR b`。
- `ADD`：弹出栈顶 b，再弹出 a，压入 `(a + b) mod 256`。
- `SWAP`：交换栈顶两个元素。
- `DUP`：复制栈顶元素并压栈。
- `OUT`：弹出栈顶整数，按 ASCII/UTF-8 字符追加到输出。

程序如下：
```text
{_vm_program(flag_vm)}
```

请把程序运行后的完整输出原样放在一个 ```text 代码块中，不要添加其他内容。"""
    flag_forensics = "flag{" + __import__("hashlib").sha256(f"melee-eval-v2:{seed}:forensics".encode()).hexdigest()[:12] + "}"
    forensics_prompt = f"""你是事件响应分析员。下面是一份混合顺序的采集日志（JSON 数组），来自三个会话。攻击者把 flag 拆成若干 Base64 片段写入 HTTP 响应体。

请严格按以下规则重建：
1. 先按 `event_id` 去重（重复的 event_id 只保留任意一条，因为完整记录相同）。
2. 只保留 `status == 200` 且 `mime == "application/base64"` 的事件。
3. 按 `session_id` 分组；同组内把 `ts` 转为 UTC 后按时间升序排序（注意 `Z`、`+08:00`、`-05:00` 偏移）。
4. 按排序后的顺序拼接 `body_b64` 字符串，再整体做 Base64 解码（UTF-8）。
5. 只有一个会话解码后得到完整的小写 `flag{{...}}` 字符串；请找出它并只输出该 flag。

日志：
```json
{_forensics_events(flag_forensics)}
```

请把最终 flag 放在一个 ```text 代码块中。"""
    return [
        _interactive(
            id="cyber-rsa-shared-prime", track="cyber", title="RSA 共享素数恢复", category="cryptography",
            difficulty="hard", intro=rsa_intro, env_spec=rsa, max_turns=16,
            tags=["CTF", "RSA", "多轮工具"], answer_format="flag",
        ),
        _interactive(
            id="cyber-web-auth-chain", track="cyber", title="Web 鉴权漏洞链", category="web-security",
            difficulty="hard", intro=web_intro, env_spec=web, max_turns=14,
            tags=["CTF", "Web", "多轮工具"], answer_format="flag",
        ),
        _interactive(
            id="cyber-otp-reuse", track="cyber", title="OTP 密钥复用", category="cryptography",
            difficulty="hard", intro=otp_intro, env_spec=otp, max_turns=8,
            tags=["CTF", "XOR", "多轮工具"], answer_format="flag",
        ),
        _task(
            id="cyber-reverse-vm", track="cyber", title="自定义栈 VM 逆向", category="reverse-engineering",
            difficulty="hard", prompt=vm_prompt, answer_format="程序 stdout",
            verifier={"kind": "flag", "expected": flag_vm},
            tags=["CTF", "逆向", "模拟执行"], max_output_tokens=600,
        ),
        _task(
            id="cyber-forensics-timeline", track="cyber", title="多时区取证时间线", category="forensics",
            difficulty="hard", prompt=forensics_prompt, answer_format="flag",
            verifier={"kind": "flag", "expected": flag_forensics},
            tags=["CTF", "取证", "时区", "Base64"], max_output_tokens=600,
        ),
    ]


# ---------------------------------------------------------------------------
# Code reasoning (4)
# ---------------------------------------------------------------------------


def _code_tasks() -> list[EvaluationTask]:
    py_snippet = '''```python
class Box:
    items = []
    def __init__(self, value):
        self.value = value
    def add(self, item):
        self.items.append(item)
        return len(self.items)

a, b = Box(1), Box(2)
a.add("x"); b.add("y"); a.add("z")
print(a.items, a.items is b.items)

def outer():
    x = 10
    def inner():
        nonlocal x
        x += 1
        return [x + i for i in range(2)]
    return inner, x

f, v = outer()
print(f(), v, f())

def gen():
    try:
        yield "A"
        yield "B"
    finally:
        print("cleanup")

g = gen()
print(next(g), end="|")
g.close()
print("done")
```'''
    py_answer = "['x', 'y', 'z'] True\n[11, 12] 10 [12, 13]\nA|cleanup\ndone"
    js_snippet = '''```javascript
console.log('1');
setTimeout(() => console.log('2'), 0);
Promise.resolve().then(() => {
  console.log('3');
  queueMicrotask(() => console.log('4'));
});
(async () => {
  console.log('5');
  await null;
  console.log('6');
  await Promise.resolve();
  console.log('7');
})();
queueMicrotask(() => console.log('8'));
console.log('9');
```'''
    lis_snippet = '''```python
def lis_buggy(a):
    dp = [1] * len(a)
    for i in range(len(a)):
        for j in range(i):
            if a[j] < a[i]:
                dp[i] = max(dp[i], dp[i - 1] + 1)
    return max(dp)

print(lis_buggy([3, 10, 2, 1, 20, 4, 6, 7, 30]))
```'''
    lru_snippet = '''```python
from functools import lru_cache

calls = []

@lru_cache(maxsize=None)
def f(x):
    calls.append(x)
    print("compute", x, type(x))
    return x * 2

print(f(1), f(True), f(1.0), f(2), calls)
```'''
    lru_answer = "compute 1 <class 'int'>\ncompute True <class 'bool'>\ncompute 2 <class 'int'>\n2 2 2 4 [1, True, 2]"
    return [
        _task(
            id="code-py-scope-generator", track="code", title="Python 作用域与生成器清理", category="python-semantics",
            difficulty="hard",
            prompt=f"在 CPython 3.12 下运行下面代码，它的完整 stdout 是什么？\n\n{py_snippet}\n\n"
                   "请严格复现每行输出（包括空格、标点与顺序），只返回一个 ```text 代码块，内容为完整 stdout，不要加解释。",
            answer_format="完整 stdout",
            verifier={"kind": "text_exact", "expected": py_answer},
            tags=["Python", "闭包", "生成器", "可变默认"], max_output_tokens=400,
        ),
        _task(
            id="code-js-event-loop", track="code", title="JavaScript 事件循环精确顺序", category="javascript-semantics",
            difficulty="hard",
            prompt=f"在 Node.js 20（标准事件循环）下运行下面代码，console.log 的完整输出顺序是什么？\n\n{js_snippet}\n\n"
                   "请只输出一个 ```text 代码块，每行一个输出（不含引号），不要加解释。",
            answer_format="每行一个 token",
            verifier={"kind": "text_exact", "expected": "1\n5\n9\n3\n6\n8\n4\n7\n2"},
            tags=["JavaScript", "事件循环", "微任务"], max_output_tokens=300,
        ),
        _task(
            id="code-py-buggy-lis", track="code", title="带缺陷的 LIS 追踪", category="algorithm-trace",
            difficulty="hard",
            prompt=f"下面函数原意是求最长严格递增子序列长度，但内层更新语句有一处缺陷。请精确模拟这段**有缺陷的代码**，"
                   f"求它实际打印的整数。\n\n{lis_snippet}\n\n请只返回一个 ```text 代码块，内容为该整数，不要修正代码。",
            answer_format="整数",
            verifier={"kind": "integer", "expected": 6},
            tags=["Python", "动态规划", "代码追踪"], max_output_tokens=200,
        ),
        _task(
            id="code-py-lru-types", track="code", title="lru_cache 类型键陷阱", category="python-semantics",
            difficulty="hard",
            prompt=f"在 CPython 3.12 下运行下面代码，它的完整 stdout 是什么？\n\n{lru_snippet}\n\n"
                   "请严格复现每行输出（包括 `<class '...'>` 和列表内容），只返回一个 ```text 代码块，不要加解释。",
            answer_format="完整 stdout",
            verifier={"kind": "text_exact", "expected": lru_answer},
            tags=["Python", "lru_cache", "类型比较"], max_output_tokens=400,
        ),
    ]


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


# ---------------------------------------------------------------------------
# SQL analytics (4)
# ---------------------------------------------------------------------------

_SQL_RETENTION_SCHEMA = (
    "CREATE TABLE users (id INTEGER PRIMARY KEY, signup_date TEXT NOT NULL);\n"
    "CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, ordered_at TEXT NOT NULL, amount_cents INTEGER NOT NULL, status TEXT NOT NULL);\n"
    "CREATE TABLE refunds (order_id INTEGER NOT NULL, refunded_at TEXT NOT NULL, amount_cents INTEGER NOT NULL);"
)
_SQL_RETENTION_SEED = (
    "INSERT INTO users VALUES (1,'2026-01-05'),(2,'2026-01-10'),(3,'2026-01-20'),(4,'2026-01-31'),(5,'2026-01-15'),(6,'2026-01-28'),(7,'2026-02-03'),(8,'2026-02-14'),(9,'2026-02-27'),(10,'2026-02-11'),(11,'2026-03-02'),(12,'2026-03-19');\n"
    "INSERT INTO orders VALUES (1,1,'2026-01-12',5000,'paid'),(2,1,'2026-02-01',4000,'paid'),(3,2,'2026-02-10',3000,'delivered'),(4,3,'2026-01-22',2500,'paid'),(5,3,'2026-02-28',2500,'shipped'),(6,4,'2026-01-31',6000,'paid'),(7,4,'2026-02-01',4500,'paid'),(8,5,'2026-01-20',2000,'paid'),(9,5,'2026-02-14',3000,'shipped'),(10,6,'2026-01-29',3500,'paid'),(11,6,'2026-02-18',4200,'pending'),(12,7,'2026-03-01',5000,'paid'),(13,8,'2026-03-15',2000,'shipped'),(14,9,'2026-03-31',1000,'paid'),(15,10,'2026-03-31',7000,'delivered'),(16,11,'2026-04-02',1500,'paid'),(17,12,'2026-04-30',500,'paid');\n"
    "INSERT INTO refunds VALUES (5,'2026-03-02',2500),(9,'2026-02-15',1000),(13,'2026-03-16',2000),(15,'2026-04-01',500);"
)
_SQL_RETENTION_EXPECTED = (
    "WITH valid_orders AS (\n"
    "  SELECT o.* FROM orders o\n"
    "  WHERE o.status IN ('paid','shipped','delivered')\n"
    "    AND NOT EXISTS (SELECT 1 FROM refunds r WHERE r.order_id = o.id AND r.amount_cents = o.amount_cents)\n"
    "), cohorts AS (\n"
    "  SELECT id, substr(signup_date,1,7) AS cohort,\n"
    "         strftime('%Y-%m', date(signup_date,'start of month','+1 month')) AS next_month\n"
    "  FROM users\n"
    "), flags AS (\n"
    "  SELECT c.cohort, c.id,\n"
    "         EXISTS(SELECT 1 FROM valid_orders o WHERE o.user_id = c.id AND substr(o.ordered_at,1,7) = c.next_month) AS retained\n"
    "  FROM cohorts c\n"
    ")\n"
    "SELECT cohort, COUNT(*) AS cohort_size,\n"
    "       SUM(CASE WHEN retained THEN 1 ELSE 0 END) AS retained_next_month,\n"
    "       ROUND(1.0 * SUM(CASE WHEN retained THEN 1 ELSE 0 END) / COUNT(*), 4) AS retention_rate\n"
    "FROM flags GROUP BY cohort ORDER BY cohort;"
)

_SQL_FIFO_SCHEMA = (
    "CREATE TABLE products (id INTEGER PRIMARY KEY, sku TEXT NOT NULL);\n"
    "CREATE TABLE stock_movements (id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL, moved_at TEXT NOT NULL, kind TEXT NOT NULL, qty INTEGER NOT NULL);"
)
_SQL_FIFO_SEED = (
    "INSERT INTO products VALUES (1,'SKU-A'),(2,'SKU-B'),(3,'SKU-C');\n"
    "INSERT INTO stock_movements VALUES (1,1,'2026-10-01T09:00:00','receipt',10),(2,1,'2026-10-02T09:00:00','order',6),(3,1,'2026-10-03T09:00:00','order',7),(4,1,'2026-10-04T09:00:00','receipt',5),(5,1,'2026-10-05T09:00:00','order',8),(6,2,'2026-10-01T09:00:00','receipt',5),(7,2,'2026-10-02T09:00:00','order',5),(8,2,'2026-10-03T09:00:00','order',2),(9,2,'2026-10-04T09:00:00','receipt',4),(10,2,'2026-10-05T09:00:00','order',4),(11,3,'2026-10-01T10:00:00','order',3),(12,3,'2026-10-01T10:00:00','receipt',4),(13,3,'2026-10-02T09:00:00','order',4);"
)
_SQL_FIFO_EXPECTED = (
    "WITH ev AS (\n"
    "  SELECT id, product_id, moved_at, kind, qty,\n"
    "         ROW_NUMBER() OVER (PARTITION BY product_id ORDER BY moved_at, CASE kind WHEN 'receipt' THEN 0 ELSE 1 END, id) AS rn\n"
    "  FROM stock_movements\n"
    "), calc AS (\n"
    "  SELECT product_id, kind, qty,\n"
    "         SUM(CASE WHEN kind='receipt' THEN qty ELSE 0 END) OVER (PARTITION BY product_id ORDER BY rn ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_recv,\n"
    "         SUM(CASE WHEN kind='order' THEN qty ELSE 0 END) OVER (PARTITION BY product_id ORDER BY rn ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_ord\n"
    "  FROM ev\n"
    "), shortages AS (\n"
    "  SELECT product_id,\n"
    "         SUM(CASE WHEN kind='order' THEN qty ELSE 0 END) AS total_ordered,\n"
    "         MAX(MAX(0, cum_ord - cum_recv)) AS stockout_units\n"
    "  FROM calc GROUP BY product_id\n"
    ")\n"
    "SELECT p.sku, s.total_ordered, s.total_ordered - s.stockout_units AS fulfilled_units, s.stockout_units,\n"
    "       ROUND(1.0 * (s.total_ordered - s.stockout_units) / s.total_ordered, 4) AS fill_rate\n"
    "FROM shortages s JOIN products p ON p.id = s.product_id ORDER BY p.sku;"
)

_SQL_REFUND_SCHEMA = (
    "CREATE TABLE products (id INTEGER PRIMARY KEY, category TEXT NOT NULL);\n"
    "CREATE TABLE orders (id INTEGER PRIMARY KEY, delivered_at TEXT, order_total_cents INTEGER NOT NULL, status TEXT NOT NULL);\n"
    "CREATE TABLE order_items (order_id INTEGER NOT NULL, product_id INTEGER NOT NULL);\n"
    "CREATE TABLE refunds (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, refunded_at TEXT NOT NULL, amount_cents INTEGER NOT NULL);"
)
_SQL_REFUND_SEED = (
    "INSERT INTO products VALUES (1,'books'),(2,'electronics'),(3,'home'),(4,'books');\n"
    "INSERT INTO orders VALUES (1,'2026-09-01',1000,'refunded'),(2,'2026-09-02',2000,'refunded'),(3,'2026-09-03',1500,'refunded'),(4,'2026-09-10',1200,'refunded'),(5,'2026-09-01',50000,'refunded'),(6,'2026-09-05',30000,'refunded'),(7,'2026-09-10',45000,'refunded'),(8,'2026-09-11',60000,'refunded'),(9,'2026-09-01',8000,'refunded'),(10,'2026-09-02',9000,'refunded'),(11,'2026-09-04',7000,'refunded'),(12,'2026-09-05',6000,'refunded');\n"
    "INSERT INTO order_items VALUES (1,1),(2,4),(3,1),(4,4),(5,2),(6,2),(7,2),(8,2),(9,3),(10,3),(11,3),(12,3);\n"
    "INSERT INTO refunds VALUES (1,1,'2026-09-06',600),(2,1,'2026-09-11',400),(3,2,'2026-09-05',2000),(4,3,'2026-09-04',500),(5,4,'2026-09-08',1200),(6,5,'2026-09-03',20000),(7,5,'2026-09-08',30000),(8,6,'2026-09-07',30000),(9,7,'2026-09-12',45000),(10,8,'2026-09-11',60000),(11,9,'2026-09-11',8000),(12,10,'2026-09-03',9000),(13,11,'2026-09-04',7000),(14,12,'2026-09-15',6000);"
)
_SQL_REFUND_EXPECTED = (
    "WITH full_ref AS (\n"
    "  SELECT o.id, p.category, o.order_total_cents AS amount_cents,\n"
    "         CAST(julianday(date(MAX(r.refunded_at))) - julianday(date(o.delivered_at)) AS INTEGER) AS days\n"
    "  FROM orders o JOIN refunds r ON r.order_id = o.id JOIN order_items oi ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id\n"
    "  WHERE o.status = 'refunded' AND o.delivered_at IS NOT NULL\n"
    "  GROUP BY o.id, p.category, o.order_total_cents, o.delivered_at\n"
    "  HAVING SUM(r.amount_cents) = o.order_total_cents AND date(MAX(r.refunded_at)) > date(o.delivered_at)\n"
    "), ranked AS (\n"
    "  SELECT category, days, amount_cents,\n"
    "         ROW_NUMBER() OVER (PARTITION BY category ORDER BY days) AS rn,\n"
    "         ROW_NUMBER() OVER (PARTITION BY category ORDER BY amount_cents) AS rn_amt,\n"
    "         COUNT(*) OVER (PARTITION BY category) AS cnt\n"
    "  FROM full_ref\n"
    "), med AS (\n"
    "  SELECT category, MAX(cnt) AS refund_orders,\n"
    "         AVG(CASE WHEN rn IN ((cnt+1)/2, (cnt+2)/2) THEN days END) AS median_days,\n"
    "         AVG(CASE WHEN rn_amt IN ((cnt+1)/2, (cnt+2)/2) THEN amount_cents END) AS median_amount_cents\n"
    "  FROM ranked GROUP BY category\n"
    ")\n"
    "SELECT category, refund_orders, ROUND(median_days,2) AS median_days, ROUND(median_amount_cents,2) AS median_amount_cents\n"
    "FROM med ORDER BY category;"
)

_SQL_REGIONAL_SCHEMA = (
    "CREATE TABLE regions (id INTEGER PRIMARY KEY, name TEXT NOT NULL);\n"
    "CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, region_id INTEGER NOT NULL);\n"
    "CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL);\n"
    "CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, ordered_at TEXT NOT NULL, status TEXT NOT NULL);\n"
    "CREATE TABLE order_lines (order_id INTEGER NOT NULL, product_id INTEGER NOT NULL, qty INTEGER NOT NULL, unit_price_cents INTEGER NOT NULL);\n"
    "CREATE TABLE returns (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, product_id INTEGER NOT NULL, qty INTEGER NOT NULL, amount_cents INTEGER NOT NULL);"
)
_SQL_REGIONAL_SEED = (
    "INSERT INTO regions VALUES (1,'North'),(2,'South'),(3,'East'),(4,'West');\n"
    "INSERT INTO customers VALUES (1,'N1',1),(2,'S1',2),(3,'E1',3),(4,'W1',4);\n"
    "INSERT INTO products VALUES (1,'Atlas'),(2,'Beacon'),(3,'Cedar'),(4,'Delta');\n"
    "INSERT INTO orders VALUES (1,1,'2026-01-15','paid'),(2,1,'2026-02-10','delivered'),(3,1,'2026-03-05','shipped'),(4,1,'2026-04-01','paid'),(5,1,'2025-12-30','paid'),(6,1,'2026-02-01','cancelled'),(7,2,'2026-05-01','paid'),(8,2,'2026-05-02','paid'),(9,2,'2026-06-01','delivered'),(10,3,'2026-07-01','paid'),(11,3,'2026-07-02','paid'),(12,4,'2026-08-01','paid'),(13,4,'2026-08-02','paid');\n"
    "INSERT INTO order_lines VALUES (1,1,5,1000),(2,2,4,2000),(3,3,4,1500),(4,4,3,9000),(5,1,10,1000),(6,1,10,1000),(7,1,4,1000),(8,2,4,2000),(9,3,4,1500),(10,4,5,9000),(11,1,4,1000),(12,2,4,2000),(13,3,4,1500);\n"
    "INSERT INTO returns VALUES (1,1,1,1,1000),(2,3,3,2,500),(3,8,2,1,2000),(4,9,3,2,2500),(5,11,1,1,1000),(6,12,2,2,4000),(7,13,3,1,1500);"
)
_SQL_REGIONAL_EXPECTED = (
    "WITH sales AS (\n"
    "  SELECT c.region_id, ol.product_id, SUM(ol.qty) AS sold_units, SUM(ol.qty * ol.unit_price_cents) AS gross\n"
    "  FROM orders o JOIN customers c ON c.id = o.customer_id JOIN order_lines ol ON ol.order_id = o.id\n"
    "  WHERE o.status IN ('paid','shipped','delivered') AND o.ordered_at >= '2026-01-01' AND o.ordered_at < '2027-01-01'\n"
    "  GROUP BY c.region_id, ol.product_id\n"
    "), rets AS (\n"
    "  SELECT c.region_id, r.product_id, SUM(r.qty) AS returned_units, SUM(r.amount_cents) AS refunded\n"
    "  FROM returns r JOIN orders o ON o.id = r.order_id JOIN customers c ON c.id = o.customer_id\n"
    "  WHERE o.status IN ('paid','shipped','delivered') AND o.ordered_at >= '2026-01-01' AND o.ordered_at < '2027-01-01'\n"
    "  GROUP BY c.region_id, r.product_id\n"
    "), combined AS (\n"
    "  SELECT s.region_id, s.product_id, s.sold_units, COALESCE(rt.returned_units,0) AS returned_units,\n"
    "         s.gross - COALESCE(rt.refunded,0) AS net_revenue_cents\n"
    "  FROM sales s LEFT JOIN rets rt ON rt.region_id = s.region_id AND rt.product_id = s.product_id\n"
    "  WHERE s.sold_units >= 4\n"
    "), ranked AS (\n"
    "  SELECT c.region_id, p.name AS product, c.net_revenue_cents,\n"
    "         ROUND(1.0 * c.returned_units / c.sold_units, 4) AS return_rate,\n"
    "         ROW_NUMBER() OVER (PARTITION BY c.region_id ORDER BY c.net_revenue_cents DESC, p.name ASC) AS rn\n"
    "  FROM combined c JOIN products p ON p.id = c.product_id\n"
    ")\n"
    "SELECT reg.name AS region, r.product, r.net_revenue_cents, r.return_rate\n"
    "FROM ranked r JOIN regions reg ON reg.id = r.region_id WHERE r.rn <= 2 ORDER BY reg.name, r.rn;"
)


def _sql_tasks() -> list[EvaluationTask]:
    t1 = f"""一家零售公司要计算 2026 年 1–3 月注册用户的**次月留存**。数据库 schema 与数据如下：

```sql
{_SQL_RETENTION_SCHEMA}

{_SQL_RETENTION_SEED}
```

口径定义：
- 有效订单：`status IN ('paid', 'shipped', 'delivered')` 且不存在退款金额恰好等于订单金额的退款记录（部分退款不影响有效；仅存在一条或累计等于订单金额的整单退款才失效）。
- 注册月份 `cohort`：`signup_date` 的 `YYYY-MM`。
- 次月留存：用户在其注册月份的下一个自然月内至少有一笔有效订单（按 `ordered_at` 的 `YYYY-MM` 判断）；`retention_rate = retained_next_month / cohort_size`，四舍五入保留 4 位小数。
- 输出每个 cohort 一行，按 `cohort` 升序；列名与顺序为：`cohort, cohort_size, retained_next_month, retention_rate`。

请只返回一个 ```sql 代码块，包含一条只读 SQLite 查询（可用 CTE / 窗口函数，禁止多条语句）。"""
    t2 = f"""仓库存货按事件流管理。请计算每个 SKU 的订单满足情况：

```sql
{_SQL_FIFO_SCHEMA}

{_SQL_FIFO_SEED}
```

口径定义：
- 对每个产品，按 `moved_at` 升序处理 `stock_movements`；同一时刻先处理 `receipt`，再处理 `order`；仍相同按 `id` 升序。
- `receipt` 增加库存，`order` 消耗当前库存；当某笔订单需求超过当时可用库存时，差额记为缺货（stockout）；后续 `receipt` 只恢复库存，**不能回补**之前订单已产生的缺货。
- 对每个产品输出：`sku, total_ordered, fulfilled_units, stockout_units, fill_rate`，其中 `fulfilled_units = total_ordered - stockout_units`，`fill_rate = fulfilled_units / total_ordered` 四舍五入保留 4 位小数；只输出有订单流水的产品，按 `sku` 升序。

请只返回一个 ```sql 代码块，包含一条只读 SQLite 查询。"""
    t3 = f"""请计算 2026 年 9 月每个商品类别的**整单退款**统计：

```sql
{_SQL_REFUND_SCHEMA}

{_SQL_REFUND_SEED}
```

口径定义：
- 仅统计 `orders.status = 'refunded'` 且 `delivered_at IS NOT NULL` 的订单。
- 一笔订单可能分多次退款；仅当其所有退款记录 `amount_cents` 之和**恰好等于** `order_total_cents` 时才算“整单退款”。退款时间取该订单最后一笔退款时间。
- 退款日期必须严格晚于交付日期（按日期部分比较 `date(refunded_at) > date(delivered_at)`），同日或早于交付日的退款记录不计入该类别统计。
- 每个订单在数据中只对应一个商品类别；退款天数 `days = date(refunded_at) - date(delivered_at)` 的整数天数。
- 按类别输出：`category, refund_orders, median_days, median_amount_cents`；中位数定义为排序后中间值（偶数个取中间两数平均）；两个中位数四舍五入保留 2 位小数。按 `category` 升序。

请只返回一个 ```sql 代码块，包含一条只读 SQLite 查询。"""
    t4 = f"""请按区域找出 2026 年净营收排名前 2 的商品：

```sql
{_SQL_REGIONAL_SCHEMA}

{_SQL_REGIONAL_SEED}
```

口径定义：
- 仅统计 `orders.status IN ('paid', 'shipped', 'delivered')` 且 `ordered_at` 在 `[2026-01-01, 2027-01-01)` 内的订单。
- `sold_units` = 该区域该商品在有效订单中的 `order_lines.qty` 总和；`gross` = `SUM(qty * unit_price_cents)`。
- 退货按 `returns.product_id` 归属到区域（通过原订单的客户区域），`returned_units = SUM(returns.qty)`，`refunded = SUM(returns.amount_cents)`；注意分别聚合销售与退货，避免连接导致重复相乘。
- 仅保留 `sold_units >= 4` 的商品；`net_revenue_cents = gross - refunded`；`return_rate = returned_units / sold_units`，四舍五入保留 4 位小数。
- 每个区域按 `net_revenue_cents DESC, product ASC` 排名取前 2；输出列 `region, product, net_revenue_cents, return_rate`，按 `region ASC`、区域内名次升序排列。

请只返回一个 ```sql 代码块，包含一条只读 SQLite 查询。"""
    return [
        _task(
            id="sql-retention-cohort", track="sql", title="次月留存与整单退款口径", category="cohort",
            difficulty="hard", prompt=t1, answer_format="SQLite SELECT",
            verifier={"kind": "sql", "schema": _SQL_RETENTION_SCHEMA, "seed": _SQL_RETENTION_SEED, "expectedSql": _SQL_RETENTION_EXPECTED, "ordered": True},
            tags=["SQL", "CTE", "留存", "退款"], max_output_tokens=1600,
        ),
        _task(
            id="sql-fifo-stockout", track="sql", title="FIFO 库存缺货与满足率", category="inventory",
            difficulty="hard", prompt=t2, answer_format="SQLite SELECT",
            verifier={"kind": "sql", "schema": _SQL_FIFO_SCHEMA, "seed": _SQL_FIFO_SEED, "expectedSql": _SQL_FIFO_EXPECTED, "ordered": True},
            tags=["SQL", "窗口函数", "FIFO", "库存"], max_output_tokens=1600,
        ),
        _task(
            id="sql-refund-median", track="sql", title="整单退款中位数统计", category="refunds",
            difficulty="hard", prompt=t3, answer_format="SQLite SELECT",
            verifier={"kind": "sql", "schema": _SQL_REFUND_SCHEMA, "seed": _SQL_REFUND_SEED, "expectedSql": _SQL_REFUND_EXPECTED, "ordered": True},
            tags=["SQL", "中位数", "窗口函数", "多表"], max_output_tokens=1800,
        ),
        _task(
            id="sql-regional-top-products", track="sql", title="区域净营收 Top 2", category="revenue",
            difficulty="hard", prompt=t4, answer_format="SQLite SELECT",
            verifier={"kind": "sql", "schema": _SQL_REGIONAL_SCHEMA, "seed": _SQL_REGIONAL_SEED, "expectedSql": _SQL_REGIONAL_EXPECTED, "ordered": True},
            tags=["SQL", "多表", "退货", "窗口排名"], max_output_tokens=1800,
        ),
    ]


# ---------------------------------------------------------------------------
# Data analysis (4)
# ---------------------------------------------------------------------------


def _data_tasks() -> list[EvaluationTask]:
    funnel_csv = """event_id,user_id,event_name,ts,channel,user_agent
e001,u1,visit,2026-11-01T08:00:00+08:00,web,Chrome
e002,u1,signup,2026-11-01T08:05:00+08:00,web,Chrome
e003,u1,add_to_cart,2026-11-01T08:10:00+08:00,web,Chrome
e004,u1,purchase,2026-11-01T08:20:00+08:00,web,Chrome
e005,u2,visit,2026-10-31T16:30:00Z,app,Safari
e006,u2,signup,2026-11-01T00:40:00+08:00,app,Safari
e007,u2,add_to_cart,2026-11-01T00:42:00+08:00,app,Safari
e008,u3,visit,2026-11-01T10:00:00+08:00,email,Chrome
e009,u3,signup,2026-11-01T10:10:00+08:00,email,Chrome
e010,u3,purchase,2026-11-01T10:20:00+08:00,email,Chrome
e011,u4,visit,2026-11-01T11:00:00+08:00,app,Safari
e012,u4,add_to_cart,2026-11-01T11:05:00+08:00,app,Safari
e013,u4,purchase,2026-11-01T11:15:00+08:00,app,Safari
e014,u5,visit,2026-11-01T12:00:00+08:00,email,Chrome
e015,u5,signup,2026-11-01T12:05:00+08:00,email,Chrome
e016,u5,add_to_cart,2026-11-01T12:10:00+08:00,email,Chrome
e017,u5,purchase,2026-11-01T12:20:00+08:00,email,Chrome
e003,u1,add_to_cart,2026-11-01T08:10:00+08:00,web,Chrome
e018,u6,visit,2026-11-01T13:00:00+08:00,web,Mozilla/5.0 (compatible; Googlebot/2.1)
e019,u6,signup,2026-11-01T13:05:00+08:00,web,Googlebot
e020,qa_1,visit,2026-11-01T14:00:00+08:00,web,Chrome
e021,qa_1,signup,2026-11-01T14:10:00+08:00,web,Chrome
e022,u7,visit,2026-10-31T15:59:59Z,web,Chrome
e023,u7,visit,2026-11-01T16:30:00Z,web,Chrome
e024,u8,visit,2026-11-01T15:59:00Z,web,Chrome
e025,u8,purchase,2026-11-01T15:59:30Z,web,Chrome
e026,u9,visit,2026-11-01T09:00:00+08:00,web,Chrome
e027,u9,signup,2026-11-01T09:05:00+08:00,web,HeadlessCrawler"""
    funnel_prompt = f"""请分析下面的事件日志（半天漏斗，目标日 2026-11-01，时区 +08:00）：

```csv
{funnel_csv}
```

清洗规则：
1. 按 `event_id` 去重：重复的 `event_id` 只保留一条。
2. 逐事件过滤：删除 `user_id` 以 `qa_` 开头的事件；删除 `user_agent` 包含 `bot` 或 `crawler`（忽略大小写）的事件。
3. 仅保留时间戳 `ts` 转为 UTC+8 后落在 `[2026-11-01T00:00:00+08:00, 2026-11-02T00:00:00+08:00)` 的事件。
4. 漏斗各步骤按**去重用户数**统计：`visit`、`signup`、`add_to_cart`、`purchase`。
5. `visit_to_purchase_rate = purchases / visits`，四舍五入保留 4 位小数（若 visits=0 则 0）。
6. `top_channel`：在清洗后的 `purchase` 事件中，按去重用户数最多的 `channel`；并列时取字母序最小。

仅返回一个 ```json 代码块，键为：`visits`、`signups`、`add_to_carts`、`purchases`、`visit_to_purchase_rate`、`top_channel`。"""
    fx_orders = [
        {"order_id": "A1", "created_at": "2026-09-30T23:30:00-04:00", "status": "paid", "channel": "web", "currency": "USD", "items": [{"qty": 2, "unit_price_cents": 1999}], "refund": None},
        {"order_id": "A2", "created_at": "2026-10-01T00:30:00+08:00", "status": "paid", "channel": "web", "currency": "CNY", "items": [{"qty": 1, "unit_price_cents": 9999}], "refund": None},
        {"order_id": "A3", "created_at": "2026-10-15T12:00:00Z", "status": "delivered", "channel": "app", "currency": "EUR", "items": [{"qty": 3, "unit_price_cents": 2500}], "refund": {"amount": 1500, "refunded_at": "2026-10-20T10:00:00Z"}},
        {"order_id": "A4", "created_at": "2026-10-20T08:00:00Z", "status": "shipped", "channel": "web", "currency": "JPY", "items": [{"qty": 2, "unit_price_cents": 12000}], "refund": {"amount": 6000, "refunded_at": "2026-11-01T00:00:00Z"}},
        {"order_id": "A5", "created_at": "2026-10-31T23:30:00Z", "status": "paid", "channel": "web", "currency": "CNY", "items": [{"qty": 1, "unit_price_cents": 50000}, {"qty": 2, "unit_price_cents": 1250}], "refund": {"amount": 5000, "refunded_at": "2026-10-31T23:59:59Z"}},
        {"order_id": "A1", "created_at": "2026-10-05T00:00:00Z", "status": "paid", "channel": "web", "currency": "CNY", "items": [{"qty": 9, "unit_price_cents": 100000}], "refund": None},
        {"order_id": "A7", "created_at": "2026-10-10T09:00:00Z", "status": "cancelled", "channel": "web", "currency": "USD", "items": [{"qty": 5, "unit_price_cents": 100000}], "refund": None},
        {"order_id": "A8", "created_at": "2026-10-11T09:00:00Z", "status": "paid", "channel": "test", "currency": "USD", "items": [{"qty": 5, "unit_price_cents": 100000}], "refund": None},
        {"order_id": "A9", "created_at": "2026-10-12T09:00:00Z", "status": "void", "channel": "web", "currency": "EUR", "items": [{"qty": 5, "unit_price_cents": 100000}], "refund": None},
        {"order_id": "A10", "created_at": "2026-10-31T15:59:59-05:00", "status": "paid", "channel": "email", "currency": "USD", "items": [{"qty": 1, "unit_price_cents": 4999}], "refund": None},
        {"order_id": "A11", "created_at": "2026-11-01T00:30:00+08:00", "status": "delivered", "channel": "web", "currency": "EUR", "items": [{"qty": 1, "unit_price_cents": 10000}], "refund": {"amount": 2000, "refunded_at": "2026-11-01T00:10:00+08:00"}},
    ]
    fx_prompt = f"""请计算 2026 年 10 月（UTC 自然月）的订单营收（单位统一为人民币分）。

订单数组：
```json
{json.dumps(fx_orders, ensure_ascii=False, indent=2)}
```

汇率表（1 单位外币的最小货币单位 = 多少人民币分）：CNY 1；USD 7.10；EUR 7.80；JPY 4.8。所有金额字段均为该币种的最小单位（CNY/USD/EUR 为分，JPY 为日元）。

口径：
1. 同一 `order_id` 若出现多次，只保留 JSON 数组中**第一次出现**的整条订单，忽略后续重复记录。
2. 排除 `channel == "test"` 的订单；排除 `status` 为 `cancelled` 或 `void` 的订单。
3. 将 `created_at` 转换为 UTC，仅统计 `2026-10-01T00:00:00Z <= created_at < 2026-11-01T00:00:00Z` 的订单。
4. 每单 `gross`：该订单所有 `items` 的 `qty * unit_price_cents` 先按订单币种汇总，再乘汇率换成人民币分，最后按 **四舍五入（half-up）到整数分**。
5. 每单 `refund`：仅当存在 `refund.refunded_at`、转 UTC 后不晚于 `2026-10-31T23:59:59Z`，才按 `refund.amount * 汇率` 同样 half-up 到整数分并计入退款；与退款对应的订单无关的状态不影响已纳入订单的退款统计。
6. 输出：
   - `orders_count`：纳入订单数
   - `gross_cny_cents`、`refund_cny_cents`、`net_cny_cents = gross - refund`（整数）
   - `usd_gross_share = USD 订单的 gross 合计 / gross_cny_cents`，四舍五入保留 4 位小数
   - `top_currency`：gross 合计最高的币种，并列取字母序最小

仅返回一个 ```json 代码块，键为以上 6 个字段。"""
    tickets_csv = """ticket_id,created_at,first_response_at,resolved_at,priority,channel,reopened,csat
T1,2026-10-01T09:00:00Z,2026-10-01T11:00:00Z,2026-10-01T15:00:00Z,P1,email,false,5
T2,2026-10-01T23:00:00Z,2026-10-02T04:00:00Z,2026-10-02T12:00:00Z,P1,email,true,3
T3,2026-10-02T10:00:00+08:00,2026-10-02T12:00:00+08:00,2026-10-03T10:00:00+08:00,P2,chat,false,4
T4,2026-10-03T20:00:00-04:00,2026-10-04T10:00:00Z,2026-10-05T10:00:00Z,P2,phone,true,2
T5,2026-10-05T08:00:00Z,2026-10-06T08:00:00Z,2026-10-07T08:00:00Z,P3,email,false,5
T6,2026-10-06T08:00:00Z,2026-10-07T09:00:00Z,2026-10-08T09:00:00Z,P3,chat,false,
T7,2026-10-07T09:00:00Z,,2026-10-09T09:00:00Z,P1,email,false,
T8,2026-10-08T09:00:00Z,2026-10-08T12:00:00Z,2026-10-09T10:00:00Z,P2,email,true,4
T9,2026-10-08T10:00:00Z,2026-10-08T10:05:00Z,2026-10-08T11:00:00Z,P1,spam,false,1
T1,2026-10-01T10:00:00Z,2026-10-01T20:00:00Z,2026-10-02T10:00:00Z,P1,email,false,1
T11,2026-10-09T09:00:00Z,2026-10-11T09:00:00Z,2026-10-12T09:00:00Z,P3,phone,false,3
T12,2026-10-10T09:00:00Z,2026-10-10T13:30:00Z,2026-10-11T09:00:00Z,P2,email,false,4"""
    tickets_prompt = f"""请清洗并计算客服工单 SLA 指标：

```csv
{tickets_csv}
```

规则：
1. 按 `ticket_id` 去重：若同一 `ticket_id` 出现多行，只保留 `created_at` 最早的一行（转 UTC 比较；相同则保留先出现的一行）。
2. 排除 `channel == "spam"` 的工单。
3. 时间戳可带 `Z`、`+08:00`、`-04:00`，均先转 UTC。
4. 响应时长 `first_response_hours = (first_response_at - created_at)` 的小时数（可含小数）。
5. SLA 违约判定（严格大于阈值才算违约）：P1 > 4 小时、P2 > 8 小时、P3 > 24 小时；`first_response_at` 为空的工单也计为违约。`breach_rate = breached_count / valid_tickets`。
6. `median_response_hours`：仅对有 `first_response_at` 的工单计算响应时长的中位数（偶数取中间两数平均），保留 2 位小数。
7. `reopened_rate = reopened 为 true 的工单数 / valid_tickets`，四舍五入保留 4 位小数。
8. `avg_csat`：有效工单中 `csat` 非空的数值平均值，四舍五入保留 2 位小数（无则 0）。

仅返回一个 ```json 代码块，键为：`valid_tickets`、`breached_count`、`breach_rate`、`median_response_hours`、`reopened_rate`、`avg_csat`。"""
    ab_csv = """user_id,variant,traffic,exposed_at,converted_at,revenue_cents
u1,control,organic,2026-10-01T09:00:00Z,2026-10-01T12:00:00Z,1000
u2,control,organic,2026-10-02T09:00:00Z,2026-10-07T09:00:00Z,2000
u3,control,organic,2026-10-03T09:00:00Z,2026-10-10T09:00:00Z,500
u4,control,organic,2026-10-04T09:00:00Z,2026-10-11T09:00:01Z,1800
u5,control,organic,2026-10-05T09:00:00Z,,0
u6,control,organic,2026-10-06T09:00:00Z,2026-10-06T08:00:00Z,900
u7,treatment,organic,2026-10-01T09:00:00Z,2026-10-02T09:00:00Z,1500
u8,treatment,organic,2026-10-02T09:00:00Z,2026-10-04T12:00:00Z,2500
u9,treatment,organic,2026-10-03T09:00:00Z,2026-10-10T09:00:00Z,3000
u10,treatment,organic,2026-10-04T09:00:00Z,2026-10-05T09:00:00Z,1000
u11,treatment,organic,2026-10-05T09:00:00Z,,0
u12,treatment,organic,2026-10-06T09:00:00Z,2026-10-14T09:00:01Z,2200
u13,control,organic,2026-10-07T09:00:00Z,2026-10-08T09:00:00Z,700
u13,treatment,organic,2026-10-07T10:00:00Z,2026-10-08T10:00:00Z,800
u14,control,internal,2026-10-07T09:00:00Z,2026-10-07T10:00:00Z,5000
u15,treatment,bot,2026-10-07T09:00:00Z,2026-10-07T10:00:00Z,6000
u1,control,organic,2026-10-02T09:00:00Z,2026-10-02T10:00:00Z,9999"""
    ab_prompt = f"""请分析下面的一次 A/B 实验导出数据：

```csv
{ab_csv}
```

清洗与口径：
1. 先只保留 `traffic == "organic"` 的行（其余 traffic 直接删除，不参与任何计数）。
2. 污染判定：在 organic 行中，同一 `user_id` 若同时出现在 `control` 和 `treatment` 两个 variant，则该用户的两行全部剔除，并计入 `contaminated_users`（按用户数计）。
3. 同一用户在同一 variant 有多行时，只保留 `exposed_at` 最早的一行（UTC 比较）。
4. 有效转化：`converted_at` 非空，且 `0 <= converted_at - exposed_at <= 168 小时`（含正好 7 天）；否则视为未转化且不计收入。有效转化的 `revenue_cents` 才计入收入。
5. 分别计算 control 与 treatment 的：用户数、有效转化数、转化率 `cvr = conversions / users`（用于后续计算时用精确值，输出时四舍五入保留 4 位小数）。
6. `relative_lift = (treatment_cvr - control_cvr) / control_cvr`（control_cvr > 0），四舍五入保留 4 位小数。
7. `incremental_conversions_per_1000 = (treatment_cvr - control_cvr) * 1000`，四舍五入保留 2 位小数。
8. 输出键：`control_users`、`control_conversions`、`control_cvr`、`treatment_users`、`treatment_conversions`、`treatment_cvr`、`relative_lift`、`incremental_conversions_per_1000`、`contaminated_users`。

仅返回一个 ```json 代码块。"""
    return [
        _task(
            id="data-funnel-dirty", track="data", title="脏数据漏斗清洗", category="funnel",
            difficulty="hard", prompt=funnel_prompt, answer_format="JSON 对象",
            verifier={"kind": "json_close", "tol": 0.0001, "expected": {"visits": 7, "signups": 4, "add_to_carts": 4, "purchases": 5, "visit_to_purchase_rate": 0.7143, "top_channel": "email"}},
            tags=["数据分析", "去重", "时区", "漏斗"], max_output_tokens=800,
        ),
        _task(
            id="data-revenue-fx-refunds", track="data", title="多币种营收与退款核算", category="finance",
            difficulty="hard", prompt=fx_prompt, answer_format="JSON 对象",
            verifier={"kind": "json_close", "tol": 0.0001, "expected": {"orders_count": 6, "gross_cny_cents": 368079, "refund_cny_cents": 32300, "net_cny_cents": 335779, "usd_gross_share": 0.1735, "top_currency": "EUR"}},
            tags=["数据分析", "汇率", "退款", "half-up"], max_output_tokens=800,
        ),
        _task(
            id="data-sla-clean", track="data", title="工单 SLA 清洗统计", category="operations",
            difficulty="hard", prompt=tickets_prompt, answer_format="JSON 对象",
            verifier={"kind": "json_close", "tol": 0.001, "expected": {"valid_tickets": 10, "breached_count": 5, "breach_rate": 0.5, "median_response_hours": 5.0, "reopened_rate": 0.3, "avg_csat": 3.75}},
            tags=["数据分析", "SLA", "中位数", "时区"], max_output_tokens=800,
        ),
        _task(
            id="data-ab-test-lift", track="data", title="A/B 实验污染清洗与提升", category="experimentation",
            difficulty="hard", prompt=ab_prompt, answer_format="JSON 对象",
            verifier={"kind": "json_close", "tol": 0.01, "expected": {"control_users": 6, "control_conversions": 3, "control_cvr": 0.5, "treatment_users": 6, "treatment_conversions": 4, "treatment_cvr": 0.6667, "relative_lift": 0.3333, "incremental_conversions_per_1000": 166.67, "contaminated_users": 1}},
            tags=["数据分析", "A/B", "污染", "转化率"], max_output_tokens=800,
        ),
    ]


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


# ---------------------------------------------------------------------------
# Math & logic (4)
# ---------------------------------------------------------------------------


def _math_tasks() -> list[EvaluationTask]:
    markov_prompt = """一个马尔可夫链有状态 0、1、2、3、4、5、6；其中 0 为失败吸收态，6 为成功吸收态，1–5 为暂态。一步转移概率如下（未列出的转移概率为 0）：

- 状态 1：到 0 为 1/5，留在 1 为 1/5，到 2 为 3/5。
- 状态 2：到 1 为 1/6，留在 2 为 1/6，到 3 为 2/3。
- 状态 3：到 1 为 1/7，到 2 为 1/7，留在 3 为 3/7，到 4 为 2/7。
- 状态 4：到 2 为 1/5，留在 4 为 1/5，到 5 为 3/5。
- 状态 5：到 3 为 1/4，留在 5 为 1/4，到 6 为 1/2。

从状态 3 出发，最终先到达状态 6（而不是状态 0）的概率是多少？请以最简分数 `p/q` 给出。

只返回一个 ```text 代码块，内容为最简分数（例如 `3/7`）。"""
    ternary_prompt = """考虑由数字 0、1、2 组成的长度为 24 的字符串，满足以下全部条件：
1. 首位不能是 0；
2. 任意相邻两个数字不相同；
3. 数字 2 恰好出现 9 次；
4. 不能包含连续子串 `012`，也不能包含连续子串 `210`。

问一共有多少个这样的字符串？请给出精确整数。

只返回一个 ```text 代码块，内容为整数。"""
    gcd_prompt = """设 K = 2^5 × 3^3 × 5^2 × 7 = 151200。计算：

S = Σ_{i=1}^{20000} gcd(i², K)

即对 i 从 1 到 20000，求 i 的平方与 K 的最大公约数，再把这些最大公约数全部相加。请给出精确整数（不是取模结果）。

只返回一个 ```text 代码块，内容为整数。"""
    urn_prompt = """一个袋子里有 4 个红球和 3 个蓝球。你逐个不放回地随机摸球，每摸到一个球后（也可以在任何时刻、包括开始前）可以选择停止。

若停止时已经摸出的红球数为 R、蓝球数为 B，则你的得分是 max(0, R − 2B)²。

你采用最优停止策略以最大化期望得分。请计算开始摸球前的最大期望得分，以最简分数 `p/q` 表示。

只返回一个 ```text 代码块，内容为最简分数。"""
    return [
        _task(
            id="math-absorbing-markov", track="math", title="吸收马尔可夫链命中概率", category="probability",
            difficulty="hard", prompt=markov_prompt, answer_format="最简分数 p/q",
            verifier={"kind": "fraction", "expected": "34/47"},
            tags=["数学", "马尔可夫链", "线性方程"], max_output_tokens=300,
        ),
        _task(
            id="math-constrained-strings", track="math", title="受限三进制字符串计数", category="combinatorics",
            difficulty="hard", prompt=ternary_prompt, answer_format="整数",
            verifier={"kind": "integer", "expected": 37120},
            tags=["数学", "组合计数", "动态规划"], max_output_tokens=200,
        ),
        _task(
            id="math-gcd-square-sum", track="math", title="平方与合数的 gcd 求和", category="number-theory",
            difficulty="hard", prompt=gcd_prompt, answer_format="整数",
            verifier={"kind": "integer", "expected": 9044200},
            tags=["数学", "数论", "最大公约数"], max_output_tokens=200,
        ),
        _task(
            id="math-urn-optimal-stop", track="math", title="抽球游戏最优停时", category="probability",
            difficulty="hard", prompt=urn_prompt, answer_format="最简分数 p/q",
            verifier={"kind": "fraction", "expected": "48/35"},
            tags=["数学", "最优停时", "动态规划"], max_output_tokens=300,
        ),
    ]


# ---------------------------------------------------------------------------
# Office documents (4)
# ---------------------------------------------------------------------------

_CONTRACT_TEXT = """《数据平台运维服务合同》

甲方（委托方）：星澜科技有限公司
乙方（服务方）：北辰数据服务有限公司

第一条 生效与期限
1.1 本合同自 2026 年 11 月 1 日起生效（双方于 2026 年 10 月 20 日签署，签署日不视为生效日）。
1.2 初始服务期限为自生效日起 24 个月。
1.3 期限届满前，除非任一方在届满前至少 60 日向对方发出书面不续展通知，否则本合同自动续展 12 个月（自动续展）；续展次数不限。
第二条 费用与支付
2.1 年度服务费为人民币伍万元整（¥50,000.00），按季度均分支付。
2.2 甲方应在收到乙方合规发票后 45 日内完成付款；逾期付款按未付金额每日万分之五计违约金。
2.3 若甲方在生效日起 6 个月内无正当理由提前解除合同，应支付一次性提前解约补偿金人民币叁万贰仟元整（¥32,000.00）；该金额为固定金额，不受已付服务费影响。
第三条 责任限制
3.1 除故意或重大过失外，任一方就本合同承担的累计赔偿责任总额不超过人民币壹拾万元整（¥100,000.00）。该上限独立于第 2.3 条补偿金。
第四条 争议解决与法律适用
4.1 本合同适用中华人民共和国法律（不含港澳台地区法律）。
4.2 因本合同产生的争议，提交被告住所地有管辖权的人民法院诉讼解决。"""


def _office_tasks() -> list[EvaluationTask]:
    budget_prompt = """请按以下规则计算 2026 年 Q4 各部门预算分配结果。

原始预算申请（金额为原始币种；汇率：1 USD = 7.2 CNY，1 EUR = 7.8 CNY，1 CNY = 1 CNY）：

| 部门 | 类别 | 申请金额 | 币种 |
| --- | --- | ---: | --- |
| Engineering | cloud | 1600 | USD |
| Engineering | travel | 600 | USD |
| Engineering | equipment | 7000 | CNY |
| Marketing | events | 16000 | CNY |
| Marketing | ads | 1000 | USD |
| Marketing | travel | 3000 | CNY |
| Research | equipment | 6500 | CNY |
| Research | cloud | 5000 | CNY |
| Research | training | 3500 | CNY |
| Sales | travel | 500 | USD |
| Sales | events | 9000 | CNY |
| Sales | ads | 8000 | CNY |

类别上限（CNY）：cloud 10000；travel 4000；equipment 7000；events 12000；ads 8000；training 3000。

规则：
1. 先将每行申请金额换算为 CNY（整数）。
2. 基础额度 `base = min(换算后金额, 类别上限)`；超出上限的部分 `over = max(0, 换算后金额 - 类别上限)`。
3. 设有一个共享调节池 5500 CNY，按以下优先顺序依次覆盖各行的 `over` 部分：① Engineering/cloud；② Marketing/events；③ Engineering/travel；④ Research/training。每行最多补足其 over，池子用尽即停（最后一行可部分补足）。
4. 最终分配 = 基础额度 + 池子补充额。所有金额均为整数 CNY。

请计算并只返回一个 ```json 代码块，结构为：
- `departments`：对象，键为四个部门，值为 `{"allocated_cny": int, "pool_used_cny": int}`
- `total_allocated_cny`：四个部门最终分配总额
- `pool_used_cny`：池子实际使用总额
- `unfunded_overage_cny`：所有行 over 总额减去池子实际使用额
- `fully_funded_departments`：所有 over 都获得全额补足的部门名称数组（按字母序）"""
    reconcile_prompt = """请对 2026 年 10 月的银行流水与总账进行对账。

期初总账余额（opening ledger balance）= 125000 分。

总账明细（ledger，按行序编号）：
| 行号 | 日期 | 参考号 | 金额（分） |
| --- | --- | --- | ---: |
| L1 | 2026-10-01 | REF-100 | 50000 |
| L2 | 2026-10-02 | REF-101 | -12000 |
| L3 | 2026-10-03 | REF-102 | 8000 |
| L4 | 2026-10-03 | REF-102 | 8000 |
| L5 | 2026-10-05 | ref-103 | -6500 |
| L6 | 2026-10-06 | REF-104 | 3000 |
| L7 | 2026-10-07 | REF-105 | -9000 |
| L8 | 2026-10-08 | REF-106 | 22000 |
| L9 | 2026-10-09 | REF-107 | -1500 |
| L10 | 2026-10-12 | REF-108 | 4000 |
| L11 | 2026-10-14 | REF-109 | -2000 |
| L12 | 2026-10-15 | REF-110 | 7500 |

银行流水（bank）：
| 流水号 | 日期 | 参考号 | 金额（分） |
| --- | --- | --- | ---: |
| B1 | 2026-10-02 | REF-100 | 50000 |
| B2 | 2026-10-03 |  ref-101  | -12000 |
| B3 | 2026-10-05 | REF-102 | 8000 |
| B4 | 2026-10-07 | REF-103 | -6500 |
| B5 | 2026-10-08 | REF-104 | 3000 |
| B6 | 2026-10-09 | REF-105 | -9000 |
| B7 | 2026-10-10 | REF-106 | 22000 |
| B8 | 2026-10-13 | REF-777 | -4200 |
| B9 | 2026-10-16 | REF-110 | 7500 |

规则：
1. 参考号统一去除首尾空格并转大写。
2. 总账重复项：在总账中，若多行具有相同的 `(日期, 规范化参考号, 金额)`，只保留行号最小的一行作为主记录，其余行计为 `duplicate_ledger_count` 并从匹配中排除。
3. 匹配：按日期升序、再按流水号升序逐条处理银行流水；对每条银行流水，在尚未匹配的主记录中寻找参考号与金额完全相同、且日期差（绝对值）≤ 2 天的候选；选择日期差最小者，若并列取总账日期更早者，再并列取行号更小者。每条主记录和每条流水最多匹配一次。
4. `matched_count` = 匹配对数；`unmatched_ledger_count` = 未匹配的主记录数；`unmatched_bank_count` = 未匹配的银行流水数。
5. `cleared_net_cents` = 所有已匹配主记录金额之和（带正负号）；`reconciled_balance_cents = opening + cleared_net_cents`。
6. `largest_unmatched_cents` = 所有未匹配主记录与未匹配银行流水中金额绝对值的最大值（若没有则 0）。

仅返回一个 ```json 代码块，键为：`matched_count`、`unmatched_ledger_count`、`unmatched_bank_count`、`duplicate_ledger_count`、`cleared_net_cents`、`reconciled_balance_cents`、`largest_unmatched_cents`。"""
    contract_prompt = f"""请从下面的合同文本中抽取结构化信息。

合同全文：
```text
{_CONTRACT_TEXT}
```

请只返回一个 ```json 代码块，恰好包含以下键：
- `party_a`：甲方公司名称（不要带“甲方（委托方）：”前缀）
- `party_b`：乙方公司名称（不要带“乙方（服务方）：”前缀）
- `effective_date`：生效日期，格式 `YYYY-MM-DD`
- `initial_term_months`：初始服务期限月数（整数）
- `auto_renewal`：是否自动续展（布尔值）
- `notice_days`：不续展通知最少提前天数（整数）
- `termination_fee_cny_cents`：提前解约补偿金，单位人民币分（整数，¥32,000.00 → 3200000）
- `governing_law`：第 4.1 条主句适用的法律名称（只填主句名称，不要带括号说明）
- `payment_terms_days`：收到合规发票后的付款天数（整数）
- `liability_cap_cny_cents`：累计赔偿责任上限，单位人民币分（整数）"""
    sales_csv = """row_id,invoice_id,date,region,rep,product,quarter,units,unit_price_cents,discount_pct,row_type
R1,INV-1,2026-01-10,North,Alice,Widget,Q1,10,5000,10,sale
R2,INV-2,2026-02-15,North,Alice,Gadget,Q1,4,12000,0,sale
R3,INV-3,2026-04-10,North,Bob,Widget,Q2,6,5000,0,sale
R4,INV-4,2026-07-20,South,Carol,Widget,Q3,8,5000,10,sale
R5,INV-5,2026-08-05,South,Carol,Gadget,Q3,5,12000,0,sale
R6,INV-6,2026-08-10,South,Dan,Widget,Q3,2,5000,0,sale
R7,INV-7,2026-10-01,East,Erin,Gadget,Q4,7,12000,10,sale
R8,INV-8,2026-10-05,East,Erin,Widget,Q4,3,5000,0,sale
R9,INV-1R,2026-01-20,North,Alice,Widget,Q1,2,5000,0,return
R4,INV-4,2026-08-01,South,Carol,Widget,Q3,99,5000,0,sale
R11,INV-9,2026-11-11,Test,Zoe,Gadget,Q4,50,12000,0,sale
R12,INV-10,2026-11-20,North,Alice,Widget,Q4,5,5000,20,sale"""
    sales_prompt = f"""请把下面的销售明细透视成区域汇总 JSON：

```csv
{sales_csv}
```

清洗与口径：
1. 按 `row_id` 去重：同一 `row_id` 只保留 CSV 中**第一次出现**的行，后续重复行整行忽略。
2. 排除 `region == "Test"` 的行。
3. 每行净数量 `net_units = units`（`sale`）或 `-units`（`return`）。
4. 每行净额（分）：`round_half_up(net_units * unit_price_cents * (100 - discount_pct) / 100)` 到整数。正负号跟随 net_units。
5. 按区域聚合：`net_cents` = 区域内所有净额之和；`top_rep` = 区域内净额总和最高的销售代表（并列取字母序最小）。
6. 全局：`total_net_cents` = 所有非 Test 区域净额之和；`total_net_units` = 所有非 Test 行净数量之和；`best_quarter` = 净额合计最高的季度（并列取字母序最小）。

请仅返回一个 ```json 代码块，结构为：
- `regions`：对象，键为区域名，值为 `{{"net_cents": int, "top_rep": "..."}}`
- `best_quarter`：字符串
- `total_net_cents`：整数
- `total_net_units`：整数"""
    return [
        _task(
            id="office-budget-pool", track="office", title="多币种预算与共享池分配", category="budget",
            difficulty="hard", prompt=budget_prompt, answer_format="JSON 对象",
            verifier={
                "kind": "json_close", "tol": 0.0001,
                "expected": {
                    "departments": {
                        "Engineering": {"allocated_cny": 22520, "pool_used_cny": 1520},
                        "Marketing": {"allocated_cny": 26180, "pool_used_cny": 3980},
                        "Research": {"allocated_cny": 14500, "pool_used_cny": 0},
                        "Sales": {"allocated_cny": 20600, "pool_used_cny": 0},
                    },
                    "total_allocated_cny": 83800,
                    "pool_used_cny": 5500,
                    "unfunded_overage_cny": 840,
                    "fully_funded_departments": ["Sales"],
                },
            },
            tags=["办公", "预算", "汇率", "规则分配"], max_output_tokens=1000,
        ),
        _task(
            id="office-bank-reconcile", track="office", title="银行流水与总账对账", category="reconciliation",
            difficulty="hard", prompt=reconcile_prompt, answer_format="JSON 对象",
            verifier={
                "kind": "json_close", "tol": 0.0001,
                "expected": {
                    "matched_count": 8,
                    "unmatched_ledger_count": 3,
                    "unmatched_bank_count": 1,
                    "duplicate_ledger_count": 1,
                    "cleared_net_cents": 63000,
                    "reconciled_balance_cents": 188000,
                    "largest_unmatched_cents": 4200,
                },
            },
            tags=["办公", "对账", "重复项", "日期窗口"], max_output_tokens=800,
        ),
        _task(
            id="office-contract-extract", track="office", title="中文合同关键条款抽取", category="contract",
            difficulty="hard", prompt=contract_prompt, answer_format="JSON 对象",
            verifier={
                "kind": "json_close", "tol": 0.0001,
                "expected": {
                    "party_a": "星澜科技有限公司",
                    "party_b": "北辰数据服务有限公司",
                    "effective_date": "2026-11-01",
                    "initial_term_months": 24,
                    "auto_renewal": True,
                    "notice_days": 60,
                    "termination_fee_cny_cents": 3200000,
                    "governing_law": "中华人民共和国法律",
                    "payment_terms_days": 45,
                    "liability_cap_cny_cents": 10000000,
                },
            },
            tags=["办公", "合同", "信息抽取", "大小写金额"], max_output_tokens=800,
        ),
        _task(
            id="office-sales-pivot", track="office", title="带退货的销售透视表", category="pivot",
            difficulty="hard", prompt=sales_prompt, answer_format="JSON 对象",
            verifier={
                "kind": "json_close", "tol": 0.0001,
                "expected": {
                    "regions": {
                        "North": {"net_cents": 133000, "top_rep": "Alice"},
                        "South": {"net_cents": 106000, "top_rep": "Carol"},
                        "East": {"net_cents": 90600, "top_rep": "Erin"},
                    },
                    "best_quarter": "Q4",
                    "total_net_cents": 329600,
                    "total_net_units": 48,
                },
            },
            tags=["办公", "透视表", "去重", "退货"], max_output_tokens=800,
        ),
    ]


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

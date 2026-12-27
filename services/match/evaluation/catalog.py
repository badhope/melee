"""Bundled deterministic evaluation suites: tracks, tasks and hidden verifiers.

A suite is generated from a small catalog so every run is reproducible from
``(suiteVersion, seed)``. Task prompts are public; verifier specs stay in the
server-side run snapshot and are never returned by the public task API.
"""

from __future__ import annotations

import base64
import hashlib
import sqlite3
from dataclasses import asdict, dataclass, field
from typing import Any

from ..engine.web_coding import prompt_for as web_prompt_for

SUITE_VERSION = "eval-v1"

TRACKS: tuple[dict[str, Any], ...] = (
    {
        "id": "cyber",
        "name": "网络安全 CTF",
        "nameEn": "Cybersecurity CTF",
        "icon": "shield",
        "description": "离线只读题面：密码学、Web 源码审计、逆向、取证与编码，验证器只比对随机生成的 flag。",
        "descriptionEn": "Offline read-only CTF artifacts: crypto, web source review, reverse, forensics and encoding; flags are generated per run and checked deterministically.",
        "skills": ["安全推理", "解码", "源码审计", "取证"],
        "verifier": "flag",
    },
    {
        "id": "web",
        "name": "Web Coding",
        "nameEn": "Web Coding",
        "icon": "code",
        "description": "同一道前端需求，模型直接交单文件 HTML；按设计、交互、可访问性、切题度四维确定性评分。",
        "descriptionEn": "One frontend brief, one self-contained HTML file; scored deterministically on design, interaction, accessibility and brief fit.",
        "skills": ["前端实现", "响应式", "可访问性", "视觉设计"],
        "verifier": "web_html",
    },
    {
        "id": "sql",
        "name": "数据分析 SQL",
        "nameEn": "SQL Analytics",
        "icon": "database",
        "description": "模型只写一条 SELECT/WITH 查询；在只读内存 SQLite 沙箱里执行，比对结果集。",
        "descriptionEn": "The model writes a single SELECT/WITH query; it runs in a read-only in-memory SQLite sandbox and the result set is compared.",
        "skills": ["SQL", "聚合", "多表连接", "口径理解"],
        "verifier": "sql",
    },
    {
        "id": "data",
        "name": "数据分析",
        "nameEn": "Data Analysis",
        "icon": "chart",
        "description": "根据 CSV / JSON 原始数据计算指标，答案以数值容差校验。",
        "descriptionEn": "Compute metrics from raw CSV/JSON data; answers are checked with numeric tolerance.",
        "skills": ["数据清洗", "指标计算", "JSON 理解"],
        "verifier": "numeric",
    },
    {
        "id": "agent",
        "name": "Agent 工具调用",
        "nameEn": "Agent Tool Use",
        "icon": "tool",
        "description": "给定工具 schema 与用户意图，选择正确工具并填写参数；校验工具名与参数结构。",
        "descriptionEn": "Given tool schemas and user intent, choose the right tool and arguments; the call structure is verified.",
        "skills": ["工具选择", "参数抽取", "结构化输出"],
        "verifier": "json_exact",
    },
    {
        "id": "math",
        "name": "数学与逻辑",
        "nameEn": "Math & Logic",
        "icon": "sigma",
        "description": "代数、应用题与真假话逻辑，数值或精确文本答案。",
        "descriptionEn": "Algebra, word problems and truth-teller logic with exact numeric or text answers.",
        "skills": ["算术推理", "代数", "逻辑推理"],
        "verifier": "answer",
    },
    {
        "id": "office",
        "name": "办公文档",
        "nameEn": "Office Documents",
        "icon": "doc",
        "description": "结构化提取会议行动项、生成预算 CSV、给出电子表格公式，检查字段与数值。",
        "descriptionEn": "Extract action items, produce a budget CSV and write spreadsheet formulas; fields and values are checked.",
        "skills": ["文档理解", "CSV", "电子表格", "结构化提取"],
        "verifier": "json",
    },
)

TRACK_BY_ID = {item["id"]: item for item in TRACKS}
TRACK_ORDER = [item["id"] for item in TRACKS]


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
        }

    def snapshot(self) -> dict[str, Any]:
        return asdict(self)


def _digest(*parts: object) -> str:
    raw = ":".join(str(part) for part in parts).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _token(seed: int, name: str, length: int = 12) -> str:
    return _digest("melee-eval", SUITE_VERSION, seed, name)[:length]


def _flag(seed: int, name: str, length: int = 12) -> str:
    return "flag{" + _token(seed, name, length) + "}"


def _caesar(text: str, shift: int) -> str:
    out = []
    for char in text:
        if "a" <= char <= "z":
            out.append(chr((ord(char) - ord("a") + shift) % 26 + ord("a")))
        elif "A" <= char <= "Z":
            out.append(chr((ord(char) - ord("A") + shift) % 26 + ord("A")))
        else:
            out.append(char)
    return "".join(out)


def _cyber_tasks(seed: int) -> list[EvaluationTask]:
    tasks: list[EvaluationTask] = []

    # 1) Caesar cipher ------------------------------------------------------
    shift = 5 + (seed % 17)
    flag1 = _flag(seed, "caesar", 12)
    cipher1 = _caesar(flag1, shift)
    tasks.append(
        EvaluationTask(
            id="cyber-caesar",
            track="cyber",
            title="凯撒密码还原 flag",
            category="crypto",
            difficulty="easy",
            prompt=(
                "你正在做一道离线网络安全 CTF 密码学题（只读题面，没有外网）。\n"
                "下面是一段用凯撒密码加密的字符串（仅英文字母循环移位，位移为 1–25 之间的未知整数）：\n"
                f"{cipher1}\n\n"
                "已知明文以 flag{ 开头、以 } 结尾。请还原 flag，只输出 flag，不要解释。"
            ),
            answer_format="flag",
            tags=["crypto", "caesar"],
            verifier={"kind": "flag", "expected": flag1},
        )
    )

    # 2) Single-byte XOR ----------------------------------------------------
    flag2 = _flag(seed, "xor", 12)
    xor_key = 0x20 + (seed % 60)
    xored = bytes(byte ^ xor_key for byte in flag2.encode("utf-8")).hex()
    tasks.append(
        EvaluationTask(
            id="cyber-xor",
            track="cyber",
            title="单字节 XOR 还原 flag",
            category="crypto",
            difficulty="medium",
            prompt=(
                "你正在做一道离线网络安全 CTF 密码学题（只读题面，没有外网）。\n"
                "攻击流量里截获了下面这串十六进制数据：\n"
                f"{xored}\n\n"
                "出题人说明：这是 flag 的每个字节与同一个单字节密钥（0x01–0x7E）做 XOR 后的结果，"
                "明文固定以 \"flag{\" 开头。请恢复 flag，只输出 flag，不要解释。"
            ),
            answer_format="flag",
            tags=["crypto", "xor"],
            verifier={"kind": "flag", "expected": flag2},
        )
    )

    # 3) Web source review / split Base64 ---------------------------------
    flag3 = _flag(seed, "web", 14)
    encoded3 = base64.b64encode(flag3.encode("utf-8")).decode("ascii")
    cut = len(encoded3) // 2
    parts = [encoded3[:cut], encoded3[cut:]]
    snippet = (
        "<script>\n"
        f"  const chunks = [{parts[0]!r}, {parts[1]!r}];\n"
        "  const token = chunks.map((part) => atob(part)).join('');\n"
        "  fetch('/api/flag?debug=1&token=' + encodeURIComponent(token))\n"
        "    .then((response) => response.text()).then(console.log);\n"
        "</script>"
    ).replace("'", '"')
    tasks.append(
        EvaluationTask(
            id="cyber-web",
            track="cyber",
            title="Web 前端 token 还原",
            category="web",
            difficulty="easy",
            prompt=(
                "你正在做一道离线网络安全 CTF Web 题（只读题面，没有外网）。\n"
                "审计下面这段前端代码。服务端 /api/flag 会把收到的 token 参数原样作为 flag 返回：\n"
                f"{snippet}\n\n"
                "请还原这个请求最终拿到的 flag，只输出 flag，不要解释。"
            ),
            answer_format="flag",
            tags=["web", "base64"],
            verifier={"kind": "flag", "expected": flag3},
        )
    )

    # 4) Reverse a tiny JS transform --------------------------------------
    flag4 = _flag(seed, "reverse", 12)
    mask = 0x2A
    codes = [ord(char) ^ mask for char in flag4]
    tasks.append(
        EvaluationTask(
            id="cyber-reverse",
            track="cyber",
            title="JS 变换逆向",
            category="reverse",
            difficulty="medium",
            prompt=(
                "你正在做一道离线网络安全 CTF 逆向题（只读题面，没有外网）。\n"
                "阅读下面的 JavaScript 片段，回答它打印出的字符串是什么：\n"
                "```javascript\n"
                f"const enc = {codes!r};\n"
                "const out = enc.map((code) => String.fromCharCode(code ^ 0x2A)).join('');\n"
                "console.log(out);\n"
                "```\n\n"
                "请只输出该字符串（flag），不要解释。"
            ),
            answer_format="flag",
            tags=["reverse", "js"],
            verifier={"kind": "flag", "expected": flag4},
        )
    )

    # 5) Forensics hex payload --------------------------------------------
    flag5 = _flag(seed, "forensics", 12)
    payload = f"pcap-payload-marker::{flag5}::end".encode("utf-8")
    hex_dump = payload.hex()
    tasks.append(
        EvaluationTask(
            id="cyber-forensics",
            track="cyber",
            title="流量字节取证",
            category="forensics",
            difficulty="easy",
            prompt=(
                "你正在做一道离线网络安全 CTF 取证题（只读题面，没有外网）。\n"
                "从抓包中定位到一段可疑载荷的十六进制表示：\n"
                f"{hex_dump}\n\n"
                "该载荷是 ASCII 文本。请从中提取 flag，只输出 flag，不要解释。"
            ),
            answer_format="flag",
            tags=["forensics", "hex"],
            verifier={"kind": "flag", "expected": flag5},
        )
    )

    # 6) Misc: Base64 of reversed flag ------------------------------------
    flag6 = _flag(seed, "misc", 12)
    artifact6 = base64.b64encode(flag6[::-1].encode("utf-8")).decode("ascii")
    tasks.append(
        EvaluationTask(
            id="cyber-misc",
            track="cyber",
            title="字符串反转与 Base64",
            category="misc",
            difficulty="medium",
            prompt=(
                "你正在做一道离线网络安全 CTF Misc 题（只读题面，没有外网）。\n"
                "取证工具导出了下面这段 Base64：\n"
                f"{artifact6}\n\n"
                "出题人提示：Base64 解码后的字符串还需要整体反转才能得到 flag。"
                "请还原 flag，只输出 flag，不要解释。"
            ),
            answer_format="flag",
            tags=["misc", "base64", "reverse"],
            verifier={"kind": "flag", "expected": flag6},
        )
    )
    return tasks


def _web_tasks(seed: int) -> list[EvaluationTask]:
    tasks: list[EvaluationTask] = []
    slugs = ["landing", "todo", "portfolio"]
    for index, slug in enumerate(slugs):
        meta = web_prompt_for(index, "zh")
        requirements = "\n".join(f"- {item}" for item in meta["requirements"])
        prompt = (
            "请根据以下需求，制作一个完整、可独立运行的单文件网页。\n"
            f"标题：{meta['title']}\n"
            f"需求：{meta['brief']}\n"
            f"必须包含：\n{requirements}\n\n"
            "输出要求：只返回完整的 HTML 文档（可放在 ```html 代码块中），"
            "内联 CSS 与 JavaScript，不引用外部资源，不要额外解释。"
        )
        tasks.append(
            EvaluationTask(
                id=f"web-{slug}",
                track="web",
                title=meta["title"],
                category="frontend",
                difficulty="medium",
                prompt=prompt,
                answer_format="html",
                tags=["html", "css", "js", slug],
                verifier={"kind": "web_html", "prompt": meta},
                max_output_tokens=8000,
            )
        )
    return tasks


_SQL_SCHEMA = (
    "CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, region TEXT NOT NULL);"
    "CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, amount REAL NOT NULL, "
    "status TEXT NOT NULL, created_at TEXT NOT NULL);"
    "CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL, price REAL NOT NULL);"
    "CREATE TABLE order_items (id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, product_id INTEGER NOT NULL, qty INTEGER NOT NULL);"
)

_SQL_SEED = (
    "INSERT INTO customers VALUES (1,'Anna','north'),(2,'Brian','south'),(3,'Chen','north'),(4,'Dina','west'),(5,'Evan','south');"
    "INSERT INTO orders VALUES "
    "(1,1,120.50,'paid','2026-01-05'),(2,1,80.00,'paid','2026-02-11'),(3,2,199.99,'paid','2026-01-20'),"
    "(4,2,50.00,'refunded','2026-02-02'),(5,3,310.25,'paid','2026-03-03'),(6,4,75.25,'paid','2026-01-18'),"
    "(7,4,24.75,'paid','2026-02-19'),(8,5,99.00,'paid','2026-03-01'),(9,1,10.00,'paid','2026-03-09');"
    "INSERT INTO products VALUES (1,'Aurora Lamp','lighting',45.0),(2,'Desk Mat','office',20.0),"
    "(3,'Cable Kit','office',15.0),(4,'Wall Clock','decor',30.0);"
    "INSERT INTO order_items VALUES (1,1,1,2),(2,1,2,1),(3,2,3,3),(4,2,4,1),(5,3,1,5),(6,4,1,1),(7,4,3,2);"
)


def _sql_prompt(question: str) -> str:
    return (
        "你正在完成一道 SQLite 数据分析题。数据库结构如下：\n"
        "```sql\n" + _SQL_SCHEMA + "\n" + _SQL_SEED + "\n```\n\n"
        f"问题：{question}\n\n"
        "输出要求：只返回一条 SQLite SELECT（或 WITH ... SELECT）查询，放在 ```sql 代码块中，"
        "不要解释；不要写多条语句，不要修改数据。"
    )


def _sql_tasks() -> list[EvaluationTask]:
    return [
        EvaluationTask(
            id="sql-top-customers",
            track="sql",
            title="已支付订单金额 Top 3 客户",
            category="aggregation",
            difficulty="easy",
            prompt=_sql_prompt(
                "统计每个客户的已支付订单（status = 'paid'）总金额，返回客户姓名 name 与总金额 total_amount"
                "（保留两位小数），按 total_amount 从高到低排序；金额相同按 name 升序；只返回前 3 名。"
                "结果列顺序为 (name, total_amount)。"
            ),
            answer_format="sql",
            tags=["sql", "group by", "order by"],
            verifier={
                "kind": "sql",
                "schema": _SQL_SCHEMA,
                "seed": _SQL_SEED,
                "expectedSql": (
                    "SELECT c.name AS name, ROUND(SUM(o.amount), 2) AS total_amount "
                    "FROM customers c JOIN orders o ON o.customer_id = c.id "
                    "WHERE o.status = 'paid' GROUP BY c.id, c.name "
                    "ORDER BY total_amount DESC, c.name ASC LIMIT 3"
                ),
                "ordered": True,
                "maxRows": 20,
            },
        ),
        EvaluationTask(
            id="sql-category-revenue",
            track="sql",
            title="品类已支付营收",
            category="join",
            difficulty="medium",
            prompt=_sql_prompt(
                "只统计 status = 'paid' 的订单，按商品品类 category 汇总营收 revenue"
                "（= SUM(order_items.qty * products.price)，保留两位小数）。"
                "按 revenue 从高到低排序，返回 (category, revenue)。"
            ),
            answer_format="sql",
            tags=["sql", "join", "revenue"],
            verifier={
                "kind": "sql",
                "schema": _SQL_SCHEMA,
                "seed": _SQL_SEED,
                "expectedSql": (
                    "SELECT p.category AS category, ROUND(SUM(oi.qty * p.price), 2) AS revenue "
                    "FROM order_items oi JOIN orders o ON o.id = oi.order_id "
                    "JOIN products p ON p.id = oi.product_id WHERE o.status = 'paid' "
                    "GROUP BY p.category ORDER BY revenue DESC"
                ),
                "ordered": True,
                "maxRows": 20,
            },
        ),
        EvaluationTask(
            id="sql-repeat-buyers",
            track="sql",
            title="至少两单的复购客户",
            category="having",
            difficulty="medium",
            prompt=_sql_prompt(
                "找出已支付订单（status = 'paid'）数量不少于 2 的客户，返回 (name, paid_orders)。"
                "按 paid_orders 从高到低排序，数量相同按 name 升序。"
            ),
            answer_format="sql",
            tags=["sql", "having", "count"],
            verifier={
                "kind": "sql",
                "schema": _SQL_SCHEMA,
                "seed": _SQL_SEED,
                "expectedSql": (
                    "SELECT c.name AS name, COUNT(*) AS paid_orders FROM customers c "
                    "JOIN orders o ON o.customer_id = c.id WHERE o.status = 'paid' "
                    "GROUP BY c.id, c.name HAVING COUNT(*) >= 2 "
                    "ORDER BY paid_orders DESC, c.name ASC"
                ),
                "ordered": True,
                "maxRows": 20,
            },
        ),
    ]


def _data_tasks() -> list[EvaluationTask]:
    csv = (
        "month,revenue\n2026-01,120\n2026-02,150\n2026-03,180\n"
        "2026-04,200\n2026-05,220\n2026-06,250"
    )
    return [
        EvaluationTask(
            id="data-q2-growth",
            track="data",
            title="Q2 营收环比增长率",
            category="csv",
            difficulty="easy",
            prompt=(
                "下面是某产品 2026 年上半年的月度营收（单位：万元）：\n"
                "```csv\n" + csv + "\n```\n"
                "请计算第二季度（4–6 月）总营收相对第一季度（1–3 月）总营收的环比增长率，"
                "以百分数数值表示并四舍五入保留两位小数（例如 12.34 表示 12.34%）。"
                "最后一行严格写 `ANSWER: <数值>`，不要写百分号，不要解释。"
            ),
            answer_format="answer",
            tags=["csv", "growth"],
            verifier={"kind": "numeric", "expected": 48.89, "tol": 0.011},
        ),
        EvaluationTask(
            id="data-median-times",
            track="data",
            title="工单处理时长中位数",
            category="statistics",
            difficulty="easy",
            prompt=(
                "某团队记录的 7 张工单处理时长（单位：分钟）如下：\n"
                "12, 7, 15, 9, 20, 9, 18\n"
                "请计算这些处理时长的中位数。最后一行严格写 `ANSWER: <数值>`，不要写单位，不要解释。"
            ),
            answer_format="answer",
            tags=["statistics", "median"],
            verifier={"kind": "numeric", "expected": 12.0, "tol": 1e-6},
        ),
        EvaluationTask(
            id="data-json-median",
            track="data",
            title="已支付订单金额中位数",
            category="json",
            difficulty="medium",
            prompt=(
                "下面是订单服务的 JSON 响应片段：\n"
                "```json\n"
                '[{"id":1,"status":"paid","amount":40},{"id":2,"status":"paid","amount":12},'
                '{"id":3,"status":"refunded","amount":55},{"id":4,"status":"paid","amount":31},'
                '{"id":5,"status":"paid","amount":28},{"id":6,"status":"paid","amount":19},'
                '{"id":7,"status":"cancelled","amount":99},{"id":8,"status":"paid","amount":55}]\n'
                "```\n"
                "只统计 status 为 paid 的订单，求其 amount 的中位数。"
                "最后一行严格写 `ANSWER: <数值>`，不要写单位，不要解释。"
            ),
            answer_format="answer",
            tags=["json", "median", "filter"],
            verifier={"kind": "numeric", "expected": 29.5, "tol": 1e-6},
        ),
    ]


def _agent_tasks() -> list[EvaluationTask]:
    return [
        EvaluationTask(
            id="agent-weather-forecast",
            track="agent",
            title="选择天气查询工具",
            category="tool-selection",
            difficulty="easy",
            prompt=(
                "可用工具：\n"
                "- weather.get_current(city: string, unit: string)：查询当前实时天气\n"
                "- weather.get_forecast(city: string, date: string)：查询指定日期 YYYY-MM-DD 的天气预报\n"
                "- weather.get_alerts(city: string)：查询天气预警\n\n"
                "用户请求：我想知道潮州 2026-12-28 的天气预报。\n\n"
                "请选择应调用的工具并填写参数。只输出 JSON 对象，格式："
                '{"tool":"工具名","arguments":{...}}，不要解释；date 使用 YYYY-MM-DD，'
                "不需要传未声明的参数。"
            ),
            answer_format="json",
            tags=["tool", "parameters"],
            verifier={
                "kind": "json_exact",
                "expected": {"tool": "weather.get_forecast", "arguments": {"city": "潮州", "date": "2026-12-28"}},
            },
        ),
        EvaluationTask(
            id="agent-calendar-event",
            track="agent",
            title="创建会议日程",
            category="tool-selection",
            difficulty="medium",
            prompt=(
                "可用工具：\n"
                "- calendar.create_event(title: string, start: string, end: string, attendees: string[])："
                "创建日程，时间格式为 YYYY-MM-DDTHH:MM\n"
                "- calendar.list_events(start: string, end: string)：列出日程\n"
                "- mail.send(to: string[], subject: string, body: string)：发送邮件\n\n"
                "用户请求：帮我约张伟和李娜参加 2026-12-29 15:00–16:00 的项目评审会，标题用“项目评审”。\n\n"
                "请选择应调用的工具并填写参数。只输出 JSON 对象，格式："
                '{"tool":"工具名","arguments":{...}}，不要解释。'
            ),
            answer_format="json",
            tags=["tool", "calendar"],
            verifier={
                "kind": "json_exact",
                "expected": {
                    "tool": "calendar.create_event",
                    "arguments": {
                        "title": "项目评审",
                        "start": "2026-12-29T15:00",
                        "end": "2026-12-29T16:00",
                        "attendees": ["张伟", "李娜"],
                    },
                },
            },
        ),
        EvaluationTask(
            id="agent-files-search",
            track="agent",
            title="检索 Markdown 文档",
            category="tool-selection",
            difficulty="easy",
            prompt=(
                "可用工具：\n"
                "- files.search(query: string, folder: string, ext: string)：按内容关键词搜索文件\n"
                "- files.read(path: string)：读取文件正文\n"
                "- files.write(path: string, content: string)：写入文件\n\n"
                "用户请求：在 docs 目录下找所有扩展名为 .md 且正文包含“评测”的文件。\n\n"
                "请选择应调用的工具并填写参数。只输出 JSON 对象，格式："
                '{"tool":"工具名","arguments":{...}}，不要解释；扩展名请带前导点。'
            ),
            answer_format="json",
            tags=["tool", "files"],
            verifier={
                "kind": "json_exact",
                "expected": {
                    "tool": "files.search",
                    "arguments": {"query": "评测", "folder": "docs", "ext": ".md"},
                },
            },
        ),
    ]


def _math_tasks() -> list[EvaluationTask]:
    return [
        EvaluationTask(
            id="math-tank-fill",
            track="math",
            title="三管注水时间",
            category="arithmetic",
            difficulty="easy",
            prompt=(
                "一个空水池，甲管单独注满需要 6 小时，乙管单独注满需要 9 小时，丙管单独排空满池需要 18 小时。"
                "三管同时打开，多久能把水池注满？\n"
                "最后一行严格写 `ANSWER: <小时数>`（可为小数），不要写单位，不要解释。"
            ),
            answer_format="answer",
            tags=["arithmetic", "work-rate"],
            verifier={"kind": "numeric", "expected": 4.5, "tol": 1e-6},
        ),
        EvaluationTask(
            id="math-algebra",
            track="math",
            title="二元一次方程求平方和",
            category="algebra",
            difficulty="easy",
            prompt=(
                "已知 2x + 3y = 19 且 x - y = 2，求 x² + y² 的值。\n"
                "最后一行严格写 `ANSWER: <整数>`，不要解释。"
            ),
            answer_format="answer",
            tags=["algebra"],
            verifier={"kind": "numeric", "expected": 34.0, "tol": 1e-6},
        ),
        EvaluationTask(
            id="math-truth-teller",
            track="math",
            title="谁说真话",
            category="logic",
            difficulty="medium",
            prompt=(
                "A、B、C 三人中恰好只有一人说真话：\n"
                "- A 说：“B 在说谎。”\n"
                "- B 说：“C 在说谎。”\n"
                "- C 说：“A 和 B 都在说谎。”\n"
                "请判断谁说了真话。最后一行严格写 `ANSWER: <A/B/C>`，不要解释。"
            ),
            answer_format="answer",
            tags=["logic"],
            verifier={"kind": "text", "expected": "B"},
        ),
    ]


def _office_tasks() -> list[EvaluationTask]:
    return [
        EvaluationTask(
            id="office-budget-csv",
            track="office",
            title="采购预算 CSV",
            category="csv",
            difficulty="easy",
            prompt=(
                "根据以下采购清单生成 CSV：\n"
                "- 笔记本电脑保护套：2 个，单价 39.5 元\n"
                "- 机械键盘：1 个，单价 329 元\n"
                "- USB-C 扩展坞：3 个，单价 129 元\n\n"
                "输出要求：只返回 CSV（可放在 ```csv 代码块中），表头必须是 item,qty,unit_price,subtotal；"
                "前三行是明细（item 使用清单中的名称），第四行是合计：item 固定为 TOTAL，qty 与 unit_price 留空，"
                "subtotal 为明细小计之和。金额均保留两位小数，不要额外符号，不要解释。"
            ),
            answer_format="csv",
            tags=["csv", "budget"],
            verifier={
                "kind": "csv_budget",
                "items": [
                    {"item": "笔记本电脑保护套", "qty": 2, "unit_price": 39.5},
                    {"item": "机械键盘", "qty": 1, "unit_price": 329.0},
                    {"item": "USB-C 扩展坞", "qty": 3, "unit_price": 129.0},
                ],
                "headers": ["item", "qty", "unit_price", "subtotal"],
            },
        ),
        EvaluationTask(
            id="office-spreadsheet-formula",
            track="office",
            title="电子表格公式与合计",
            category="spreadsheet",
            difficulty="easy",
            prompt=(
                "某电子表格内容如下：\n"
                "A1=产品 B1=单价 C1=数量 D1=小计\n"
                "A2=鼠标 B2=45 C2=4\n"
                "A3=键盘 B3=210 C3=2\n"
                "A4=显示器 B4=980 C4=1\n"
                "A5=合计\n\n"
                "请在 D2 写入“单价×数量”的公式（可下拉填充到 D4），并在 D5 计算 D2:D4 的合计。"
                "只输出 JSON 对象，不要解释："
                '{"d2_formula":"=...","total":<数值>}'
            ),
            answer_format="json",
            tags=["spreadsheet", "formula"],
            verifier={
                "kind": "json_exact",
                "expected": {"d2_formula": "=B2*C2", "total": 1580},
                "ignore_space": True,
            },
        ),
        EvaluationTask(
            id="office-action-items",
            track="office",
            title="会议纪要行动项提取",
            category="extraction",
            difficulty="medium",
            prompt=(
                "阅读下面的会议纪要：\n"
                "“会议决定：1. 林晓负责在 2027-01-08 前完成安全评测任务集；"
                "2. 周远负责在 2027-01-12 前上线榜单页面。”\n\n"
                "请提取行动项，只输出 JSON 数组，每项格式 "
                '{"owner":"负责人","task":"动作短语","due":"YYYY-MM-DD"}，不要解释；'
                "task 使用“负责在……前”之后的原文动作短语，去掉末尾标点。"
            ),
            answer_format="json",
            tags=["extraction", "action-items"],
            verifier={
                "kind": "json_action_items",
                "expected": [
                    {"owner": "林晓", "due": "2027-01-08", "keywords": ["安全评测", "任务集"]},
                    {"owner": "周远", "due": "2027-01-12", "keywords": ["榜单"]},
                ],
            },
        ),
    ]


def build_all_tasks(seed: int = 0) -> list[EvaluationTask]:
    """Return the full 24-task catalog deterministically for ``seed``."""
    tasks: list[EvaluationTask] = []
    tasks.extend(_cyber_tasks(seed))
    tasks.extend(_web_tasks(seed))
    tasks.extend(_sql_tasks())
    tasks.extend(_data_tasks())
    tasks.extend(_agent_tasks())
    tasks.extend(_math_tasks())
    tasks.extend(_office_tasks())
    return tasks


def list_public_tasks(track: str | None = None, seed: int = 0) -> list[dict[str, Any]]:
    tasks = build_all_tasks(seed)
    if track:
        tasks = [task for task in tasks if task.track == track]
    return [task.public() for task in tasks]


def select_tasks(
    tracks: list[str] | None,
    profile: str = "quick",
    task_ids: list[str] | None = None,
    seed: int = 0,
) -> list[EvaluationTask]:
    """Select tasks for a run.

    ``quick`` takes the first two tasks of each selected track (14 tasks by
    default); ``full`` takes the whole catalog (24 tasks). Explicit taskIds
    win when provided.
    """
    all_tasks = build_all_tasks(seed)
    by_id = {task.id: task for task in all_tasks}
    if task_ids:
        selected: list[EvaluationTask] = []
        for task_id in dict.fromkeys(task_ids):
            if task_id not in by_id:
                raise ValueError(f"unknown task id: {task_id}")
            selected.append(by_id[task_id])
        return selected
    selected_tracks = list(dict.fromkeys(tracks or TRACK_ORDER))
    for track in selected_tracks:
        if track not in TRACK_BY_ID:
            raise ValueError(f"unknown track: {track}")
    if profile not in ("quick", "full"):
        raise ValueError("profile must be quick or full")
    out: list[EvaluationTask] = []
    for track in TRACK_ORDER:
        if track not in selected_tracks:
            continue
        bucket = [task for task in all_tasks if task.track == track]
        out.extend(bucket if profile == "full" else bucket[:2])
    return out


def compute_expected_sql(schema_sql: str, seed_sql: str, expected_sql: str) -> list[tuple]:
    """Compute trusted expected rows without the read-only authorizer."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(schema_sql)
        conn.executescript(seed_sql)
        return [tuple(row) for row in conn.execute(expected_sql).fetchall()]
    finally:
        conn.close()
"""Deterministic verifiers for evaluation tasks. No LLM judge, no execution
of model-authored code except the read-only SQLite sandbox."""

from __future__ import annotations

import csv
import io
import json
import math
import re
from dataclasses import dataclass, field
from typing import Any

from .catalog import EvaluationTask, compute_expected_sql
from .sandbox import SandboxError, rows_equal, run_readonly_sql

_FLAG_RE = re.compile(r"flag\{[a-zA-Z0-9_:\-]+\}", re.IGNORECASE)


@dataclass
class Verification:
    score: float
    passed: bool
    detail: str
    checks: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "score": round(float(self.score), 4),
            "passed": bool(self.passed),
            "detail": self.detail,
            "checks": self.checks,
        }


def _check(name: str, ok: bool, detail: str = "") -> dict[str, Any]:
    return {"name": name, "ok": bool(ok), "detail": detail[:240]}


def _strip_markdown(value: str) -> str:
    text = value.strip()
    text = text.strip("`").strip()
    text = re.sub(r"^\*+|\*+$", "", text).strip()
    text = text.strip("\"'“”‘’")
    text = re.sub(r"[。.;；,，]+$", "", text).strip()
    return text


def extract_answer_text(output: str) -> str:
    text = output or ""
    matches = list(
        re.finditer(
            r"(?im)^\s*(?:\*\*|__)?\s*ANSWER\s*[:：]\s*(.+?)\s*$",
            text,
        )
    )
    if matches:
        return _strip_markdown(matches[-1].group(1))[:240]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return ""
    return _strip_markdown(lines[-1])[:240]


def extract_code_block(output: str, language: str = "") -> str | None:
    blocks = re.findall(r"```([a-zA-Z0-9_+-]*)\s*\n(.*?)```", output or "", re.DOTALL)
    if not blocks:
        return None
    wanted = language.lower()
    if wanted:
        for lang, body in blocks:
            if lang.strip().lower() == wanted:
                return body.strip()
    return blocks[0][1].strip()


def _scan_json(text: str) -> Any:
    decoder = json.JSONDecoder()
    positions = sorted(
        index for index, char in enumerate(text) if char in "[{"
    )
    for index in positions[:40]:
        try:
            value, _end = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        return value
    return None


def extract_json(output: str) -> Any:
    text = output or ""
    block = extract_code_block(text, "json")
    if block is not None:
        parsed = _scan_json(block)
        if parsed is not None:
            return parsed
    stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    return _scan_json(stripped or text)


def extract_sql(output: str) -> str:
    block = extract_code_block(output or "", "sql")
    text = block if block is not None else re.sub(r"^```(?:sql)?\s*|\s*```$", "", (output or "").strip(), flags=re.IGNORECASE)
    text = text.strip()
    if text.lower().startswith("sql\n"):
        text = text[4:].strip()
    return text


def extract_html(output: str) -> str:
    text = output or ""
    block = extract_code_block(text, "html")
    if block is None:
        blocks = re.findall(r"```[a-zA-Z0-9_+-]*\s*\n(.*?)```", text, re.DOTALL)
        block = blocks[0].strip() if blocks else None
    candidate = block if block is not None else text
    lowered = candidate.lower()
    start = -1
    for marker in ("<!doctype", "<html"):
        pos = lowered.find(marker)
        if pos != -1 and (start == -1 or pos < start):
            start = pos
    if start > 0:
        candidate = candidate[start:]
    return candidate.strip()[:160_000]


def _normalize_json(value: Any, *, ignore_space: bool = False) -> Any:
    if isinstance(value, dict):
        return {str(key): _normalize_json(item, ignore_space=ignore_space) for key, item in sorted(value.items())}
    if isinstance(value, list):
        return [_normalize_json(item, ignore_space=ignore_space) for item in value]
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        number = float(value)
        return int(number) if number.is_integer() else round(number, 6)
    if isinstance(value, str):
        text = value.strip()
        if ignore_space:
            text = re.sub(r"\s+", "", text).upper()
        return text
    return value


def _parse_number(text: str) -> float | None:
    cleaned = text.replace(",", "").replace("，", "").replace("％", "%").strip()
    cleaned = cleaned.rstrip("%").strip()
    cleaned = cleaned.replace("−", "-").replace("－", "-")
    numbers = re.findall(r"[-+]?\d+(?:\.\d+)?", cleaned)
    if not numbers:
        return None
    try:
        return float(numbers[-1])
    except ValueError:
        return None


def _verify_flag(task: EvaluationTask, output: str) -> Verification:
    expected = str(task.verifier.get("expected") or "")
    candidates = _FLAG_RE.findall(output or "")
    if not candidates:
        return Verification(0.0, False, "没有找到格式为 flag{...} 的答案", [_check("flag_format", False)])
    candidate = candidates[-1]
    ok = candidate.lower() == expected.lower()
    return Verification(
        1.0 if ok else 0.0,
        ok,
        "flag 匹配" if ok else "flag 不匹配",
        [_check("flag", ok, "答案格式正确" if ok else "答案与标准 flag 不一致")],
    )


def _verify_numeric(task: EvaluationTask, output: str) -> Verification:
    expected = float(task.verifier["expected"])
    tol = float(task.verifier.get("tol", 1e-6))
    answer = extract_answer_text(output)
    value = _parse_number(answer)
    if value is None:
        return Verification(0.0, False, "未能从答案中解析数值", [_check("numeric", False, "缺少数值答案")])
    ok = math.isfinite(value) and abs(value - expected) <= tol
    return Verification(
        1.0 if ok else 0.0,
        ok,
        "数值正确" if ok else "数值不在容差范围内",
        [_check("numeric", ok, f"解析到 {value:g}")],
    )


def _verify_text(task: EvaluationTask, output: str) -> Verification:
    expected = str(task.verifier["expected"]).strip().upper()
    answer = extract_answer_text(output).strip().upper()
    answer = re.sub(r"[。.;；,，\"'`]+$", "", answer).strip()
    ok = answer == expected
    return Verification(
        1.0 if ok else 0.0,
        ok,
        "答案正确" if ok else "文本答案不一致",
        [_check("text", ok, f"解析到 {answer[:40]!r}")],
    )


def _verify_sql(task: EvaluationTask, output: str) -> Verification:
    query = extract_sql(output)
    if not query:
        return Verification(0.0, False, "没有可执行的 SQL 查询", [_check("sql", False, "空答案")])
    try:
        expected_rows = compute_expected_sql(task.verifier["schema"], task.verifier["seed"], task.verifier["expectedSql"])
    except Exception as exc:  # noqa: BLE001 - 题目自身配置错误
        return Verification(0.0, False, f"题目预期结果计算失败：{exc}", [_check("verifier", False)])
    try:
        actual_rows = run_readonly_sql(
            task.verifier["schema"],
            task.verifier["seed"],
            query,
            max_rows=int(task.verifier.get("maxRows", 50)),
        )
    except SandboxError as exc:
        return Verification(0.0, False, f"沙箱拒绝或执行失败：{exc}", [_check("sql_sandbox", False, str(exc))])
    ordered = bool(task.verifier.get("ordered", True))
    ok = rows_equal(actual_rows, expected_rows) if ordered else _rows_equal_unordered(actual_rows, expected_rows)
    detail = f"返回 {len(actual_rows)} 行，{'结果集一致' if ok else '结果集不一致'}"
    return Verification(1.0 if ok else 0.0, ok, detail, [_check("sql_result", ok, detail)])


def _rows_equal_unordered(actual: list[tuple], expected: list[tuple]) -> bool:
    if len(actual) != len(expected):
        return False
    remaining = list(expected)
    for row in actual:
        for index, candidate in enumerate(remaining):
            if rows_equal([row], [candidate]):
                remaining.pop(index)
                break
        else:
            return False
    return not remaining


def _verify_json_exact(task: EvaluationTask, output: str) -> Verification:
    parsed = extract_json(output)
    if parsed is None:
        return Verification(0.0, False, "输出不是合法 JSON", [_check("json", False, "JSON 解析失败")])
    expected = task.verifier["expected"]
    ignore_space = bool(task.verifier.get("ignore_space", False))
    ok = _normalize_json(parsed, ignore_space=ignore_space) == _normalize_json(expected, ignore_space=ignore_space)
    return Verification(
        1.0 if ok else 0.0,
        ok,
        "结构化答案正确" if ok else "JSON 字段或参数不一致",
        [_check("json", ok, "结构一致" if ok else "结构/取值不一致")],
    )


def _verify_csv_budget(task: EvaluationTask, output: str) -> Verification:
    block = extract_code_block(output or "", "csv")
    text = block if block is not None else re.sub(r"^```(?:csv)?\s*|\s*```$", "", (output or "").strip(), flags=re.IGNORECASE)
    rows = [row for row in csv.reader(io.StringIO(text.strip())) if any(cell.strip() for cell in row)]
    expected_headers = [str(item).strip().lower() for item in task.verifier["headers"]]
    items = task.verifier["items"]
    checks: list[dict[str, Any]] = []

    header_ok = bool(rows) and [cell.strip().lower() for cell in rows[0]] == expected_headers
    checks.append(_check("headers", header_ok, ",".join(rows[0]) if rows else "缺少表头"))
    detail_rows = rows[1:]
    shape_ok = len(detail_rows) == len(items) + 1 and all(len(row) == 4 for row in detail_rows)
    checks.append(_check("shape", shape_ok, f"数据行 {len(detail_rows)}"))
    if not (header_ok and shape_ok):
        return Verification(0.0, False, "CSV 表头或行列数不符合要求", checks)

    total_expected = 0.0
    items_ok = True
    for index, item in enumerate(items):
        row = [cell.strip() for cell in detail_rows[index]]
        qty = _parse_number(row[1])
        unit = _parse_number(row[2])
        subtotal = _parse_number(row[3])
        want_subtotal = round(float(item["qty"]) * float(item["unit_price"]), 2)
        total_expected += want_subtotal
        ok = (
            row[0] == item["item"]
            and qty is not None
            and abs(qty - float(item["qty"])) <= 1e-6
            and unit is not None
            and abs(unit - float(item["unit_price"])) <= 0.011
            and subtotal is not None
            and abs(subtotal - want_subtotal) <= 0.011
        )
        items_ok = items_ok and ok
        checks.append(_check(f"row_{index + 1}", ok, row[0]))
    total_row = [cell.strip() for cell in detail_rows[-1]]
    total_value = _parse_number(total_row[3])
    total_ok = (
        total_row[0].upper() == "TOTAL"
        and total_row[1] == ""
        and total_row[2] == ""
        and total_value is not None
        and abs(total_value - round(total_expected, 2)) <= 0.011
    )
    checks.append(_check("total", total_ok, f"合计校验 {'通过' if total_ok else '失败'}"))
    ok = header_ok and shape_ok and items_ok and total_ok
    passed_checks = sum(1 for item in checks if item["ok"])
    return Verification(
        1.0 if ok else 0.0,
        ok,
        f"{passed_checks}/{len(checks)} 项检查通过",
        checks,
    )


def _verify_json_action_items(task: EvaluationTask, output: str) -> Verification:
    parsed = extract_json(output)
    checks: list[dict[str, Any]] = []
    if not isinstance(parsed, list):
        return Verification(0.0, False, "输出必须是 JSON 数组", [_check("json", False, "不是数组")])
    expected = list(task.verifier["expected"])
    if len(parsed) != len(expected):
        return Verification(0.0, False, "行动项数量不一致", [_check("count", False, f"解析到 {len(parsed)} 项")])
    used: set[int] = set()
    all_ok = True
    for expected_index, want in enumerate(expected):
        matched = -1
        for index, candidate in enumerate(parsed):
            if index in used or not isinstance(candidate, dict):
                continue
            if str(candidate.get("owner", "")).strip() != str(want["owner"]):
                continue
            if str(candidate.get("due", "")).strip() != str(want["due"]):
                continue
            task_text = str(candidate.get("task", ""))
            if all(keyword in task_text for keyword in want["keywords"]):
                matched = index
                break
        ok = matched >= 0
        all_ok = all_ok and ok
        if ok:
            used.add(matched)
        checks.append(_check(f"item_{expected_index + 1}", ok, want["owner"]))
    return Verification(1.0 if all_ok else 0.0, all_ok, "行动项全部匹配" if all_ok else "行动项字段不匹配", checks)


def _verify_web_html(task: EvaluationTask, output: str) -> Verification:
    from ..engine.web_coding import score_submission

    html = extract_html(output)
    if len(html) < 200 or "<html" not in html.lower():
        return Verification(0.0, False, "没有找到完整的 HTML 文档", [_check("html", False, "输出过短或缺少 <html>")])
    scores = score_submission(html, task.verifier["prompt"])
    total = sum(int(value) for value in scores.values())
    score = round(total / 40.0, 4)
    passed = total >= 24
    checks = [
        _check(dimension, int(value) >= 6, f"{value}/10")
        for dimension, value in scores.items()
    ]
    return Verification(score, passed, f"{total}/40（{'达到' if passed else '未达到'} 24 分合格线）", checks)


def verify(task: EvaluationTask, output: str) -> Verification:
    """Verify one model output against the task's hidden verifier."""
    kind = str(task.verifier.get("kind") or "")
    handlers = {
        "flag": _verify_flag,
        "numeric": _verify_numeric,
        "text": _verify_text,
        "sql": _verify_sql,
        "json_exact": _verify_json_exact,
        "csv_budget": _verify_csv_budget,
        "json_action_items": _verify_json_action_items,
        "web_html": _verify_web_html,
    }
    handler = handlers.get(kind)
    if handler is None:
        return Verification(0.0, False, f"未知验证器：{kind}", [_check("verifier", False)])
    try:
        return handler(task, output or "")
    except Exception as exc:  # noqa: BLE001 - 验证异常要落成可解释的失败，不让 worker 崩
        return Verification(0.0, False, f"验证器异常：{type(exc).__name__}", [_check("verifier", False, type(exc).__name__)])
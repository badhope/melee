"""Deterministic verifiers for evaluation tasks. No LLM judge, no execution
of model-authored code except the read-only SQLite sandbox."""

from __future__ import annotations

import csv
import io
import json
import math
import re
from dataclasses import dataclass, field
from fractions import Fraction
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
    """Pick the most substantial JSON value embedded in prose.

    Preferring the first `[`/`{` misgrades answers such as
    `"Step [1]: {\"answer\": 42}"`: ``[1]`` parses before the real object.
    Decode every candidate and keep the largest serialized value.
    """
    decoder = json.JSONDecoder()
    positions = sorted(
        index for index, char in enumerate(text) if char in "[{"
    )
    best: Any = None
    best_size = -1
    for index in positions[:80]:
        try:
            value, _end = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        size = len(json.dumps(value, ensure_ascii=False, sort_keys=True))
        if size > best_size:
            best, best_size = value, size
    return best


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
    from ..engine.web_coding import evaluate_submission

    html = extract_html(output)
    if len(html) < 200 or "<html" not in html.lower():
        return Verification(0.0, False, "没有找到完整的 HTML 文档", [_check("html", False, "输出过短或缺少 <html>")])
    evaluated = evaluate_submission(html, task.verifier["prompt"])
    scores = evaluated["scores"]
    audit = evaluated["accessibilityAudit"]
    total = int(evaluated["total"])
    score = round(total / 40.0, 4)
    passed = total >= 24
    checks = [
        _check(dimension, int(value) >= 6, f"{value}/10")
        for dimension, value in scores.items()
    ]
    checks.append(_check(
        "accessibility_audit",
        not audit["violations"],
        f"mode={audit['mode']} engine={audit['engine']} 违规 {len(audit['violations'])} 条"
        + (f"：{', '.join(audit['violationIds'])}" if audit["violationIds"] else ""),
    ))
    return Verification(score, passed, f"{total}/40（{'达到' if passed else '未达到'} 24 分合格线；a11y 审计 {audit['mode']}）", checks)


def _answer_block(output: str) -> str:
    text = output or ""
    block = extract_code_block(text, "text")
    if block is None:
        block = extract_code_block(text)
    if block is not None:
        return block
    return text.strip()


def _verify_text_exact(task: EvaluationTask, output: str) -> Verification:
    want = str(task.verifier["expected"]).replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    got = _answer_block(output).replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if got == want:
        return Verification(1.0, True, "输出逐字符一致", [_check("stdout", True, "完全匹配")])
    want_lines = want.split("\n")
    got_lines = got.split("\n")
    first_diff = 0
    for index, (a, b) in enumerate(zip(want_lines, got_lines, strict=False)):
        if a != b:
            first_diff = index + 1
            break
    else:
        first_diff = min(len(want_lines), len(got_lines)) + 1
    detail = f"第 {first_diff} 行起不一致（期望 {len(want_lines)} 行，实际 {len(got_lines)} 行）"
    return Verification(0.0, False, detail, [_check("stdout", False, detail)])


def _verify_integer(task: EvaluationTask, output: str) -> Verification:
    expected = int(task.verifier["expected"])
    text = _answer_block(output)
    matches = re.findall(r"-?\d[\d,]*", text)
    if not matches:
        return Verification(0.0, False, "没有找到整数答案", [_check("integer", False, "缺少数值")])
    try:
        value = int(matches[-1].replace(",", ""))
    except ValueError:
        return Verification(0.0, False, "整数解析失败", [_check("integer", False, "格式错误")])
    ok = value == expected
    return Verification(1.0 if ok else 0.0, ok, "整数正确" if ok else "整数不一致",
                        [_check("integer", ok, f"解析到 {value}")])


def _verify_fraction(task: EvaluationTask, output: str) -> Verification:
    try:
        expected = Fraction(str(task.verifier["expected"]))
    except (ValueError, ZeroDivisionError):
        return Verification(0.0, False, "题目分数配置错误", [_check("verifier", False)])
    text = _answer_block(output)
    fractions = re.findall(r"(-?\d+)\s*/\s*(\d+)", text)
    value: Fraction | None = None
    if fractions:
        num, den = fractions[-1]
        if int(den) == 0:
            return Verification(0.0, False, "分母不能为 0", [_check("fraction", False, "分母为 0")])
        value = Fraction(int(num), int(den))
    else:
        decimals = re.findall(r"-?\d+(?:\.\d+)?", text)
        if decimals:
            try:
                value = Fraction(decimals[-1])
            except (ValueError, ZeroDivisionError):
                value = None
    if value is None:
        return Verification(0.0, False, "没有找到分数或小数答案", [_check("fraction", False, "缺少答案")])
    ok = value == expected
    return Verification(1.0 if ok else 0.0, ok, "分数正确" if ok else "分数不一致",
                        [_check("fraction", ok, f"解析到 {value.numerator}/{value.denominator}")])


def _normalize_leaf(value: Any, *, ignore_case: bool = True) -> Any:
    if isinstance(value, str):
        text = re.sub(r"\s+", " ", value).strip()
        return text.casefold() if ignore_case else text
    return value


def _leaf_count(value: Any) -> int:
    """Count comparable scalar leaves so partial scores never exceed 1.0."""
    if isinstance(value, dict):
        if not value:
            return 1
        return sum(_leaf_count(item) for item in value.values())
    if isinstance(value, list):
        if not value:
            return 1
        return sum(_leaf_count(item) for item in value)
    return 1


def _close_compare(actual: Any, expected: Any, tol: float) -> tuple[bool, int, int]:
    """Return (all_ok, matched_leaves, total_leaves) for a JSON-like value."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False, 0, _leaf_count(expected)
        total = 0
        matched = 0
        all_ok = True
        keys = set(expected.keys()) | set(str(key) for key in actual.keys())
        for key in keys:
            if key not in expected:
                total += _leaf_count(actual[key])
                all_ok = False
                continue
            if key not in actual:
                total += _leaf_count(expected[key])
                all_ok = False
                continue
            ok, sub_matched, sub_total = _close_compare(actual[key], expected[key], tol)
            total += sub_total
            matched += sub_matched
            all_ok = all_ok and ok
        return all_ok, matched, max(1, total)
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False, 0, _leaf_count(expected)
        matched = 0
        total = 0
        all_ok = True
        for item_actual, item_expected in zip(actual, expected, strict=True):
            ok, sub_matched, sub_total = _close_compare(item_actual, item_expected, tol)
            matched += sub_matched
            total += sub_total
            all_ok = all_ok and ok
        return all_ok, matched, max(1, total)
    if isinstance(expected, bool):
        ok = isinstance(actual, bool) and actual == expected
        return ok, 1 if ok else 0, 1
    if isinstance(expected, (int, float)):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False, 0, 1
        ok = math.isfinite(float(actual)) and abs(float(actual) - float(expected)) <= max(tol, 1e-9)
        return ok, 1 if ok else 0, 1
    if isinstance(expected, str):
        ok = isinstance(actual, str) and _normalize_leaf(actual) == _normalize_leaf(expected)
        return ok, 1 if ok else 0, 1
    ok = actual == expected
    return ok, 1 if ok else 0, 1


def _verify_json_close(task: EvaluationTask, output: str) -> Verification:
    parsed = extract_json(output)
    if parsed is None:
        return Verification(0.0, False, "输出不是合法 JSON", [_check("json", False, "JSON 解析失败")])
    expected = task.verifier["expected"]
    tol = float(task.verifier.get("tol", 0.001))
    checks: list[dict[str, Any]] = []
    if isinstance(expected, dict) and isinstance(parsed, dict):
        total = 0
        matched = 0
        all_ok = True
        for key, want in expected.items():
            if key not in parsed:
                ok, sub_total = False, 1
                sub_matched = 0
            else:
                ok, sub_matched, sub_total = _close_compare(parsed[key], want, tol)
            all_ok = all_ok and ok
            total += sub_total
            matched += sub_matched
            checks.append(_check(str(key), ok, "一致" if ok else "缺失或取值不一致"))
        extras = [key for key in parsed if key not in expected]
        if extras:
            all_ok = False
            total += sum(_leaf_count(parsed[key]) for key in extras)
            checks.append(_check("extra_keys", False, "多余键：" + ", ".join(map(str, extras[:5]))))
    else:
        ok, matched, total = _close_compare(parsed, expected, tol)
        all_ok = ok
        checks.append(_check("json", ok, "一致" if ok else "取值不一致"))
    score = round(matched / max(1, total), 4)
    detail = "JSON 字段全部正确" if all_ok else f"{matched}/{total} 个字段匹配"
    return Verification(score if not all_ok else 1.0, all_ok, detail, checks)


def _verify_web_html_spec(task: EvaluationTask, output: str) -> Verification:
    from ..engine.web_coding import evaluate_submission

    html = extract_html(output)
    checks: list[dict[str, Any]] = []
    if len(html) < 200 or "<html" not in html.lower():
        return Verification(0.0, False, "没有找到完整的 HTML 文档", [_check("html", False, "输出过短或缺少 <html>")])
    evaluated = evaluate_submission(html, task.verifier["prompt"])
    scores = evaluated["scores"]
    audit = evaluated["accessibilityAudit"]
    total = int(evaluated["total"])
    min_total = int(task.verifier.get("minScore", 32))
    min_dim = int(task.verifier.get("minDimension", 7))
    dims_ok = True
    for dimension, value in scores.items():
        ok = int(value) >= min_dim
        dims_ok = dims_ok and ok
        checks.append(_check(dimension, ok, f"{value}/10（门槛 ≥{min_dim}）"))
    checks.append(_check(
        "accessibility_audit",
        not audit["violations"],
        f"mode={audit['mode']} engine={audit['engine']} 违规 {len(audit['violations'])} 条"
        + (f"：{', '.join(audit['violationIds'])}" if audit["violationIds"] else ""),
    ))
    gates_ok = True
    for index, pattern in enumerate(task.verifier.get("requiredPatterns") or [], start=1):
        ok = re.search(pattern, html, re.IGNORECASE | re.DOTALL) is not None
        gates_ok = gates_ok and ok
        checks.append(_check(f"required_{index}", ok, pattern[:80]))
    for index, pattern in enumerate(task.verifier.get("forbiddenPatterns") or [], start=1):
        hit = re.search(pattern, html, re.IGNORECASE | re.DOTALL) is not None
        ok = not hit
        gates_ok = gates_ok and ok
        checks.append(_check(f"forbidden_{index}", ok, "未出现" if ok else "命中禁用模式"))
    passed = total >= min_total and dims_ok and gates_ok
    # 硬性结构门禁不通过时不得保留分数，否则会绕过门禁污染榜单均分。
    score = round(total / 40.0, 4) if gates_ok else 0.0
    detail = f"{total}/40（合格线 ≥{min_total}；四维门槛 ≥{min_dim}；结构门禁{'通过' if gates_ok else '未通过，得分记 0'}；a11y 审计 {audit['mode']}/{audit['engine']}）"
    return Verification(score, passed, detail, checks)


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
        "text_exact": _verify_text_exact,
        "integer": _verify_integer,
        "fraction": _verify_fraction,
        "json_close": _verify_json_close,
        "web_html_spec": _verify_web_html_spec,
    }
    handler = handlers.get(kind)
    if handler is None:
        return Verification(0.0, False, f"未知验证器：{kind}", [_check("verifier", False)])
    try:
        return handler(task, output or "")
    except Exception as exc:  # noqa: BLE001 - 验证异常要落成可解释的失败，不让 worker 崩
        return Verification(0.0, False, f"验证器异常：{type(exc).__name__}", [_check("verifier", False, type(exc).__name__)])
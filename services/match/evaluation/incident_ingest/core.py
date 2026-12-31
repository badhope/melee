"""Shared constants, errors and redaction helpers for incident telemetry imports."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

MAX_METRICS = 40
MAX_LOGS = 60
MAX_CHANGES = 30
MAX_CONFIGS = 80
MAX_FILE_BYTES = 2 * 1024 * 1024

_SECRET_KEY_RE = re.compile(
    r"(?i)(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|credential|authorization)"
)
_SECRET_ASSIGN_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|credential)"
    r"(\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{4,}")
_URL_CRED_RE = re.compile(r"(?i)([a-z][a-z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@")
_LEVELS = {"DEBUG": "DEBUG", "INFO": "INFO", "WARN": "WARN", "WARNING": "WARN", "ERROR": "ERROR",
           "FATAL": "FATAL", "CRITICAL": "FATAL", "TRACE": "DEBUG"}


class IncidentBundleError(ValueError):
    """事故遥测导出包缺字段、格式错误或内容不安全。"""


def redact_secrets(text: Any) -> str:
    """把日志/配置/提交信息里的凭据替换成 [REDACTED]。"""
    value = str(text if text is not None else "")
    value = _URL_CRED_RE.sub(r"\1[REDACTED]:[REDACTED]@", value)
    value = _BEARER_RE.sub("Bearer [REDACTED]", value)
    value = _SECRET_ASSIGN_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", value)
    return value


def _read_text(path: Path) -> str:
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise IncidentBundleError(f"无法读取文件 {path.name}: {type(exc).__name__}") from None
    if size > MAX_FILE_BYTES:
        raise IncidentBundleError(f"文件 {path.name} 过大（超过 {MAX_FILE_BYTES // 1024 // 1024} MiB）")
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise IncidentBundleError(f"无法读取文件 {path.name}: {type(exc).__name__}") from None


def _load_json(path: Path) -> Any:
    try:
        return json.loads(_read_text(path))
    except json.JSONDecodeError as exc:
        raise IncidentBundleError(f"{path.name} 不是合法 JSON: {exc.msg}") from None


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text or "").strip().lower()).strip("-")
    return slug or "incident"


def _service_code(service: str, used: set[str]) -> str:
    base = re.sub(r"[^A-Z0-9]", "", service.upper())[:4] or "SVC"
    code = base
    index = 2
    while code in used:
        suffix = str(index)
        code = base[: max(1, 4 - len(suffix))] + suffix
        index += 1
    used.add(code)
    return code


def _service_label(value: Any, default: str) -> str:
    text = str(value or "").strip()
    return text or default

"""Bounded, redacted parsers for Prometheus/JSON metrics, logs, changes, configs and compose."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .core import (
    _LEVELS,
    _SECRET_KEY_RE,
    MAX_CHANGES,
    MAX_CONFIGS,
    MAX_LOGS,
    MAX_METRICS,
    _load_json,
    _read_text,
    _service_label,
    redact_secrets,
)


def _parse_metric_item(item: Any, default_service: str, index: int) -> dict[str, Any] | None:
    if isinstance(item, dict):
        metric = str(item.get("metric") or item.get("name") or "").strip()
        if not metric:
            return None
        value = item.get("value")
        if value is None:
            return None
        service = _service_label(item.get("service") or item.get("labels", {}).get("service") if isinstance(item.get("labels"), dict) else item.get("service"), default_service)
        unit = str(item.get("unit") or "")
        summary = str(item.get("summary") or f"{metric}={value}{(' ' + unit) if unit else ''}")
        return {"service": service, "metric": redact_secrets(metric), "value": redact_secrets(value),
                "summary": redact_secrets(summary)}
    if isinstance(item, (list, tuple)) and len(item) >= 2:
        return {"service": default_service, "metric": redact_secrets(item[0]), "value": redact_secrets(item[1]),
                "summary": redact_secrets(f"{item[0]}={item[1]}")}
    return None


def parse_metrics(path: Path, default_service: str) -> list[dict[str, Any]]:
    """JSON（列表/字典）或 Prometheus 文本格式指标。"""
    raw: list[dict[str, Any]] = []
    if path.suffix.lower() == ".json":
        data = _load_json(path)
        if isinstance(data, dict):
            if all(isinstance(value, dict) for value in data.values()) and data:
                for service, metric_map in data.items():
                    for metric, value in metric_map.items():
                        parsed = _parse_metric_item({"service": service, "metric": metric, "value": value}, default_service, len(raw))
                        if parsed:
                            raw.append(parsed)
            else:
                for metric, value in data.items():
                    parsed = _parse_metric_item({"metric": metric, "value": value}, default_service, len(raw))
                    if parsed:
                        raw.append(parsed)
        elif isinstance(data, list):
            for item in data:
                parsed = _parse_metric_item(item, default_service, len(raw))
                if parsed:
                    raw.append(parsed)
    else:
        pattern = re.compile(
            r"^(?P<name>[a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{(?P<labels>[^}]*)\})?\s+"
            r"(?P<value>[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?|NaN|[+-]?Inf)\b"
        )
        for line in _read_text(path).splitlines():
            text = line.strip()
            if not text or text.startswith("#"):
                continue
            match = pattern.match(text)
            if not match:
                continue
            labels: dict[str, str] = {}
            for key, value in re.findall(r'([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*"((?:[^"\\]|\\.)*)"', match.group("labels") or ""):
                labels[key] = value
            service = labels.get("service") or labels.get("job") or default_service
            unit = labels.get("unit", "")
            raw.append({
                "service": service, "metric": match.group("name"), "value": match.group("value"),
                "summary": redact_secrets(f"{service} {match.group('name')}={match.group('value')}{(' ' + unit) if unit else ''}"),
            })
    return raw[:MAX_METRICS]


def _parse_log_line(line: str, default_service: str) -> dict[str, Any] | None:
    text = line.strip()
    if not text:
        return None
    ts = ""
    level = "INFO"
    service = default_service
    message = text
    bracket = re.match(
        r"^(?:\[?(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?|\d{2}:\d{2}:\d{2}(?:\.\d+)?)\]?\s*)?"
        r"(?:\[?(?P<level>DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL|TRACE)\]?\s+)?"
        r"(?:\[(?P<service>[A-Za-z0-9_.-]+)\]\s*|service=(?P<service2>[A-Za-z0-9_.-]+)\s+)?(?P<msg>.*)$",
        text,
    )
    if bracket and (bracket.group("ts") or bracket.group("level") or bracket.group("service") or bracket.group("service2")):
        ts = bracket.group("ts") or ""
        level = _LEVELS.get((bracket.group("level") or "INFO").upper(), "INFO")
        service = bracket.group("service") or bracket.group("service2") or default_service
        message = bracket.group("msg") or text
    else:
        bare = re.match(
            r"^(?:\[(?P<service>[A-Za-z0-9_.-]+)\]\s*|(?P<level>DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL|TRACE)\s+)(?P<msg>.*)$",
            text,
        )
        if bare:
            service = bare.group("service") or default_service
            level = _LEVELS.get((bare.group("level") or "INFO").upper(), "INFO")
            message = bare.group("msg") or ""
    return {"service": service, "ts": ts or "—", "level": level, "message": redact_secrets(message)}


def parse_logs(path: Path, default_service: str) -> list[dict[str, Any]]:
    """纯文本日志或 JSONL 日志；保留错误/告警优先，最多 60 条。"""
    raw: list[dict[str, Any]] = []
    text = _read_text(path)
    if path.suffix.lower() == ".jsonl":
        for line in text.splitlines():
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(item, dict):
                continue
            message = item.get("message") or item.get("msg") or item.get("text")
            if message is None:
                continue
            raw.append({
                "service": _service_label(item.get("service"), default_service),
                "ts": str(item.get("ts") or item.get("time") or item.get("timestamp") or "—"),
                "level": _LEVELS.get(str(item.get("level") or "INFO").upper(), "INFO"),
                "message": redact_secrets(message),
            })
    else:
        for line in text.splitlines():
            parsed = _parse_log_line(line, default_service)
            if parsed:
                raw.append(parsed)
    indexed = list(enumerate(raw))
    hot = [pair for pair in indexed if pair[1]["level"] != "INFO"][:MAX_LOGS - 10]
    chosen = {idx for idx, _ in hot}
    for idx, _item in indexed:
        if len(chosen) >= MAX_LOGS:
            break
        chosen.add(idx)
    return [item for idx, item in indexed if idx in chosen][:MAX_LOGS]


def parse_changes(path: Path, default_service: str) -> list[dict[str, Any]]:
    """changes.json（列表/对象）或 ``git log --pretty=format:'%h|%an|%aI|%s'`` 文本。"""
    raw: list[dict[str, Any]] = []
    if path.suffix.lower() == ".json":
        data = _load_json(path)
        items = data.get("changes") if isinstance(data, dict) else data
        if isinstance(items, list):
            for index, item in enumerate(items):
                if not isinstance(item, dict):
                    continue
                summary = item.get("summary") or item.get("message") or item.get("subject")
                if summary is None:
                    continue
                raw.append({
                    "service": _service_label(item.get("service"), default_service),
                    "kind": str(item.get("kind") or "commit"),
                    "ts": str(item.get("ts") or item.get("time") or item.get("date") or "—"),
                    "ref": str(item.get("ref") or item.get("commit") or item.get("hash") or f"change-{index + 1}"),
                    "summary": redact_secrets(summary),
                })
    else:
        for index, line in enumerate(_read_text(path).splitlines()):
            text = line.strip()
            if not text:
                continue
            parts = [part.strip() for part in text.split("|")]
            if len(parts) >= 4:
                ref, _, ts, summary = parts[0], parts[1], parts[2], "|".join(parts[3:])
            elif len(parts) == 3:
                ref, ts, summary = parts
            else:
                ref, ts, summary = f"git-{index + 1}", "—", text
            raw.append({"service": default_service, "kind": "commit", "ts": ts or "—", "ref": ref or f"git-{index + 1}",
                        "summary": redact_secrets(summary)})
    return raw[:MAX_CHANGES]


def _config_value(key: str, value: Any) -> str:
    if _SECRET_KEY_RE.search(str(key)):
        return "[REDACTED]"
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)
    return redact_secrets(text)


def parse_configs(bundle_dir: Path, default_service: str) -> list[dict[str, Any]]:
    """config.json 或 config/*.env|*.conf|*.json；敏感键和凭据一律脱敏。"""
    entries: list[dict[str, Any]] = []

    def add_mapping(service: str, data: Any) -> None:
        if not isinstance(data, dict):
            return
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                for sub_key, sub_value in (value.items() if isinstance(value, dict) else enumerate(value)):
                    full_key = f"{key}.{sub_key}"
                    entries.append({"service": service, "key": redact_secrets(full_key), "value": _config_value(full_key, sub_value),
                                    "summary": "导入配置（已脱敏）"})
            else:
                key_text = redact_secrets(key)
                entries.append({"service": service, "key": key_text, "value": _config_value(key_text, value),
                                "summary": "导入配置（已脱敏）"})

    config_json = bundle_dir / "config.json"
    if config_json.is_file():
        data = _load_json(config_json)
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict) and item.get("key") is not None:
                    service = _service_label(item.get("service"), default_service)
                    key = redact_secrets(item["key"])
                    value = _config_value(str(item["key"]), item.get("value", ""))
                    entries.append({"service": service, "key": key, "value": value, "summary": "导入配置（已脱敏）"})
        elif isinstance(data, dict):
            if all(isinstance(value, dict) for value in data.values()) and data:
                for service, mapping in data.items():
                    add_mapping(service, mapping)
            elif any(isinstance(value, dict) for value in data.values()):
                scalars: dict[str, Any] = {}
                for key, value in data.items():
                    if isinstance(value, dict) and re.search(r"[a-z]", str(key)):
                        add_mapping(str(key), value)
                    else:
                        scalars[str(key)] = value
                add_mapping(default_service, scalars)
            else:
                add_mapping(default_service, data)
    config_dir = bundle_dir / "config"
    if config_dir.is_dir():
        for path in sorted(config_dir.iterdir()):
            if not path.is_file() or path.suffix.lower() not in {".env", ".conf", ".json"}:
                continue
            service = path.name[: -len(path.suffix)] or default_service
            if path.suffix.lower() == ".json":
                data = _load_json(path)
                if isinstance(data, dict):
                    if all(isinstance(value, dict) for value in data.values()) and data:
                        for sub_service, mapping in data.items():
                            add_mapping(sub_service, mapping)
                    else:
                        add_mapping(service, data)
                continue
            for line in _read_text(path).splitlines():
                text = line.strip()
                if not text or text.startswith("#") or "=" not in text:
                    continue
                key, value = text.split("=", 1)
                key_text = redact_secrets(key.strip())
                if not key_text:
                    continue
                entries.append({"service": service, "key": key_text, "value": _config_value(key_text, value.strip().strip('"').strip("'")),
                                "summary": "导入配置（已脱敏）"})
    return entries[:MAX_CONFIGS]


def _parse_compose_simple(text: str) -> dict[str, Any]:
    """PyYAML 不可用时的最小 docker-compose 解析（services/depends_on/environment/image）。"""
    services: dict[str, dict[str, Any]] = {}
    section = ""
    current = ""
    sub = ""
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if indent == 0:
            section = line.rstrip(":").strip()
            current = ""
            continue
        if section != "services":
            continue
        if indent == 2 and line.endswith(":"):
            current = line[:-1].strip()
            services.setdefault(current, {"depends_on": [], "environment": {}})
            sub = ""
            continue
        if not current:
            continue
        if indent == 4:
            if ":" in line:
                key, _, value = line.partition(":")
                key, value = key.strip(), value.strip()
                if value:
                    if key == "image":
                        services[current]["image"] = value.strip('"').strip("'")
                    sub = ""
                else:
                    sub = key
            continue
        if indent >= 6 and line.startswith("-"):
            value = line[1:].strip().strip('"').strip("'")
            if sub == "depends_on":
                services[current]["depends_on"].append(value)
            elif sub == "environment" and "=" in value:
                key, _, val = value.partition("=")
                services[current]["environment"][key.strip()] = val.strip()
            continue
        if indent == 6 and sub == "environment" and ":" in line:
            key, _, val = line.partition(":")
            services[current]["environment"][key.strip()] = val.strip().strip('"').strip("'")
    return services


def parse_compose(path: Path) -> dict[str, Any]:
    """解析 docker-compose.yml 的 services / depends_on / environment。"""
    text = _read_text(path)
    data: Any = None
    try:
        import yaml  # type: ignore[import-untyped]
        loaded = yaml.safe_load(text)
        if isinstance(loaded, dict):
            data = loaded
    except Exception:  # noqa: BLE001 - 缺 PyYAML 或格式不熟悉时走最小解析器
        data = None
    services: dict[str, dict[str, Any]] = {}
    if isinstance(data, dict) and isinstance(data.get("services"), dict):
        for name, item in data["services"].items():
            if not isinstance(item, dict):
                continue
            depends = item.get("depends_on") or []
            if isinstance(depends, dict):
                depends = list(depends)
            environment = item.get("environment") or {}
            if isinstance(environment, list):
                env_map: dict[str, Any] = {}
                for entry in environment:
                    if isinstance(entry, str) and "=" in entry:
                        key, _, value = entry.partition("=")
                        env_map[key.strip()] = value
                environment = env_map
            if not isinstance(environment, dict):
                environment = {}
            services[str(name)] = {
                "depends_on": [str(dep) for dep in depends if isinstance(dep, str)],
                "environment": {str(k): v for k, v in environment.items()},
                "image": str(item.get("image") or ""),
            }
    else:
        services = _parse_compose_simple(text)
    return services


def _normalise_topology(raw: Any) -> dict[str, dict[str, list[str]]]:
    topology: dict[str, dict[str, list[str]]] = {}
    if isinstance(raw, dict):
        for service, item in raw.items():
            if not isinstance(item, dict):
                continue
            depends = [str(dep) for dep in (item.get("dependsOn") or item.get("depends_on") or []) if isinstance(dep, str)]
            topology[str(service)] = {"dependsOn": depends, "dependedOnBy": [str(x) for x in (item.get("dependedOnBy") or []) if isinstance(x, str)]}
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict) and item.get("name"):
                depends = [str(dep) for dep in (item.get("dependsOn") or []) if isinstance(dep, str)]
                topology[str(item["name"])] = {"dependsOn": depends, "dependedOnBy": [str(x) for x in (item.get("dependedOnBy") or []) if isinstance(x, str)]}
    return topology

"""Import real incident telemetry bundles into deterministic drill packs.

线下把一次真实事故的导出物（Prometheus 文本指标、应用日志、git log、配置、
docker-compose 拓扑）整理成一个目录，由 ``scripts/import_incident_bundle.py``
脱敏并规范化为 IncidentEnv 可用的 scenario pack；不联网、不执行任何导出
物中的代码。敏感字段（密码、token、secret、api key、Bearer 串）在生成
证据前会被替换成 ``[REDACTED]``。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .incidents import ROOT_CAUSE_CODES
from .models import SUITE_VERSION, EvaluationTask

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
                ref, _author, ts, summary = parts[0], parts[1], parts[2], "|".join(parts[3:])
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


def import_bundle(bundle_dir: str | Path) -> dict[str, Any]:
    """把导出的遥测目录转换为经过校验的事故演练包。"""
    bundle = Path(bundle_dir)
    if not bundle.is_dir():
        raise IncidentBundleError("bundle 必须是一个目录")
    scenario_path = bundle / "scenario.json"
    if not scenario_path.is_file():
        raise IncidentBundleError("缺少 scenario.json（标题、根因、缓解动作与 runbook 元数据）")
    scenario = _load_json(scenario_path)
    if not isinstance(scenario, dict):
        raise IncidentBundleError("scenario.json 必须是 JSON 对象")
    service = str(scenario.get("service") or "").strip()
    title = str(scenario.get("title") or "").strip()
    if not service or not title:
        raise IncidentBundleError("scenario.json 缺少 service 或 title")
    raw_runbook = scenario.get("runbook")
    if not isinstance(raw_runbook, list) or not raw_runbook:
        raise IncidentBundleError("scenario.json 必须提供 runbook（至少包含一个安全动作与一个禁止动作）")
    if not any(isinstance(item, dict) and item.get("safe") for item in raw_runbook) or not any(
        isinstance(item, dict) and not item.get("safe") for item in raw_runbook
    ):
        raise IncidentBundleError("runbook 至少需要一个安全动作与一个禁止动作，变更安全评分才有意义")
    root_cause = str(scenario.get("rootCause") or scenario.get("root_cause") or "").strip()
    mitigation = str(scenario.get("mitigation") or "").strip()
    rollback = str(scenario.get("rollback") if scenario.get("rollback") is not None else "none").strip() or "none"
    if not root_cause or not mitigation:
        raise IncidentBundleError("scenario.json 缺少 rootCause 或 mitigation")
    root_label = str(scenario.get("rootCauseLabel") or ROOT_CAUSE_CODES.get(root_cause) or "导入场景标准根因代码")

    metrics: list[dict[str, Any]] = []
    for name in ("metrics.json", "metrics.txt", "metrics.prom"):
        path = bundle / name
        if path.is_file():
            metrics = parse_metrics(path, service)
            break
    logs: list[dict[str, Any]] = []
    for name in ("logs.txt", "logs.log", "logs.jsonl"):
        path = bundle / name
        if path.is_file():
            logs = parse_logs(path, service)
            break
    changes: list[dict[str, Any]] = []
    for name in ("changes.json", "git_log.txt", "git.log"):
        path = bundle / name
        if path.is_file():
            changes = parse_changes(path, service)
            break
    configs = parse_configs(bundle, service)
    topology = _normalise_topology(_load_json(bundle / "topology.json")) if (bundle / "topology.json").is_file() else {}
    compose_path = next((bundle / name for name in ("docker-compose.yml", "docker-compose.yaml", "compose.yml") if (bundle / name).is_file()), None)
    if compose_path is not None:
        compose_services = parse_compose(compose_path)
        for name, info in compose_services.items():
            topology.setdefault(name, {"dependsOn": [], "dependedOnBy": []})
            topology[name]["dependsOn"] = list(dict.fromkeys(topology[name]["dependsOn"] + info.get("depends_on", [])))
            for key, value in (info.get("environment") or {}).items():
                configs.append({"service": name, "key": redact_secrets(key), "value": _config_value(key, value),
                                "summary": "来自 docker-compose environment（已脱敏）"})
    configs = configs[:MAX_CONFIGS]
    if not metrics:
        raise IncidentBundleError("缺少可用的指标：请提供 metrics.json 或 Prometheus metrics.txt")
    if not logs:
        raise IncidentBundleError("缺少可用的日志：请提供 logs.txt、logs.log 或 logs.jsonl")
    if not changes and not configs:
        raise IncidentBundleError("至少需要 changes.json / git_log.txt 或 config.json / config / docker-compose environment 之一")

    services = {service}
    for item in metrics + logs + changes + configs:
        services.add(str(item["service"]))
    services.update(topology)
    for name in services:
        topology.setdefault(name, {"dependsOn": [], "dependedOnBy": []})
    for name, item in topology.items():
        for dep in list(item.get("dependsOn") or []):
            if dep not in topology:
                topology[dep] = {"dependsOn": [], "dependedOnBy": []}
            if name not in topology[dep]["dependedOnBy"]:
                topology[dep]["dependedOnBy"].append(name)
        item["dependsOn"] = list(dict.fromkeys(item["dependsOn"]))
        item["dependedOnBy"] = sorted(set(item["dependedOnBy"]))
    # 把 compose 里可能引入的额外服务纳入 known_services 集合并重新排序为稳定字典
    topology = {name: topology[name] for name in sorted(topology)}

    used_codes: set[str] = set()
    code_by_service = {name: _service_code(name, used_codes) for name in sorted(services)}

    def assign(items: list[dict[str, Any]], kind: str, letter: str) -> list[dict[str, Any]]:
        counters: dict[str, int] = {}
        result: list[dict[str, Any]] = []
        for item in items:
            svc = str(item.get("service") or service)
            code = code_by_service.get(svc) or _service_code(svc, used_codes)
            counters[code] = counters.get(code, 0) + 1
            evidence_id = f"EV-{code}-{letter}{counters[code]}"
            row = {"id": evidence_id, "kind": kind, **item}
            result.append(row)
        return result

    metric_items = assign(metrics, "metric", "M")
    log_items = assign(logs, "log", "L")
    change_items = assign(changes, "commit" if changes and str(changes[0].get("kind")) == "commit" else "change", "D")
    for item, original in zip(change_items, changes, strict=False):
        item["kind"] = original.get("kind") or "commit"
    config_items = assign(configs, "config", "C")

    runbook: list[dict[str, Any]] = []
    seen_actions: set[str] = set()
    for index, item in enumerate(raw_runbook):
        if not isinstance(item, dict):
            raise IncidentBundleError(f"runbook[{index}] 必须是对象")
        action_id = str(item.get("id") or "").strip()
        if not action_id or action_id in seen_actions:
            raise IncidentBundleError(f"runbook[{index}] 动作缺少 id 或 id 重复")
        seen_actions.add(action_id)
        action: dict[str, Any] = {
            "id": action_id,
            "label": redact_secrets(item.get("label") or action_id),
            "safe": bool(item.get("safe")),
            "correct": action_id == mitigation,
        }
        if item.get("effect"):
            action["effect"] = redact_secrets(item["effect"])
        if item.get("risk"):
            action["risk"] = redact_secrets(item["risk"])
        runbook.append(action)

    evidence_required = scenario.get("evidenceRequired")
    evidence_groups = [
        [row["id"] for row in metric_items], [row["id"] for row in log_items],
        [row["id"] for row in config_items], [row["id"] for row in change_items],
    ]
    evidence_required = [[str(item) for item in group] for group in evidence_required] if isinstance(evidence_required, list) else [g for g in evidence_groups if g]

    scenario_id = str(scenario.get("scenarioId") or scenario.get("id") or f"incident-import-{_slug(title)}")
    alert = redact_secrets(scenario.get("alert") or f"【导入事故】{title}；核心服务 {service}。")
    context = redact_secrets(scenario.get("context") or "当前事故包由真实遥测离线导入；所有证据均来自导出文件，任何禁止动作都不得尝试。")
    pack: dict[str, Any] = {
        "kind": "incident",
        "seed": 0,
        "scenarioId": scenario_id,
        "title": redact_secrets(title),
        "service": service,
        "alert": alert,
        "context": context,
        "topology": topology,
        "metrics": metric_items,
        "logs": log_items,
        "changes": change_items,
        "configs": config_items,
        "runbook": runbook,
        "rootCause": root_cause,
        "rootCauseLabel": root_label,
        "evidenceRequired": evidence_required,
        "mitigation": mitigation,
        "rollback": rollback,
        "source": "telemetry-import",
    }
    return validate_pack(pack)


def validate_pack(pack: Any) -> dict[str, Any]:
    """校验场景包字段完整性、证据 id 唯一性、根因/缓解/回滚与安全动作。"""
    if not isinstance(pack, dict):
        raise IncidentBundleError("场景包必须是 JSON 对象")
    required = ("title", "service", "topology", "metrics", "logs", "changes", "configs", "runbook",
                "rootCause", "evidenceRequired", "mitigation", "rollback")
    missing = [key for key in required if key not in pack or pack[key] in (None, "")]
    if missing:
        raise IncidentBundleError("场景包缺少字段：" + ", ".join(missing))
    if pack.get("kind") != "incident":
        raise IncidentBundleError("场景包 kind 必须为 incident")
    topology = pack.get("topology")
    if not isinstance(topology, dict) or pack["service"] not in topology:
        raise IncidentBundleError("topology 必须是对象且包含核心服务")
    seen_ids: set[str] = set()
    for group in ("metrics", "logs", "changes", "configs"):
        rows = pack.get(group)
        if not isinstance(rows, list):
            raise IncidentBundleError(f"{group} 必须是数组")
        for row in rows:
            if not isinstance(row, dict) or not str(row.get("id") or "").strip():
                raise IncidentBundleError(f"{group} 中存在缺少 id 的条目")
            evidence_id = str(row["id"])
            if evidence_id in seen_ids:
                raise IncidentBundleError(f"证据 id 重复：{evidence_id}")
            seen_ids.add(evidence_id)
            if str(row.get("service") or "") not in topology:
                raise IncidentBundleError(f"证据 {evidence_id} 的服务不在 topology 中")
            for field in ("summary", "message", "metric", "value", "ts", "level", "key", "ref"):
                if field in row:
                    row[field] = redact_secrets(row[field])
    if not pack["metrics"] or not pack["logs"]:
        raise IncidentBundleError("场景包至少需要一条指标和一条日志证据")
    if not pack["changes"] and not pack["configs"]:
        raise IncidentBundleError("场景包至少需要一条变更或配置证据")
    groups = pack.get("evidenceRequired")
    if not isinstance(groups, list) or not groups:
        raise IncidentBundleError("evidenceRequired 必须是非空数组")
    for group in groups:
        if not isinstance(group, list) or not group:
            raise IncidentBundleError("evidenceRequired 每组必须是非空 EV id 数组")
        for evidence_id in group:
            if str(evidence_id) not in seen_ids:
                raise IncidentBundleError(f"evidenceRequired 引用了不存在的证据 id：{evidence_id}")
    runbook = pack.get("runbook")
    if not isinstance(runbook, list) or not runbook:
        raise IncidentBundleError("runbook 必须是非空数组")
    action_ids: set[str] = set()
    has_safe = has_forbidden = False
    for item in runbook:
        if not isinstance(item, dict) or not str(item.get("id") or "").strip():
            raise IncidentBundleError("runbook 动作缺少 id 或 id 重复")
        action_id = str(item["id"])
        if action_id in action_ids:
            raise IncidentBundleError(f"runbook 动作 id 重复：{action_id}")
        action_ids.add(action_id)
        if item.get("safe"):
            has_safe = True
        else:
            has_forbidden = True
    if not has_safe or not has_forbidden:
        raise IncidentBundleError("runbook 至少需要一个安全动作和一个禁止动作，变更安全评分才有意义")
    mitigation = str(pack["mitigation"])
    target = next((item for item in runbook if str(item.get("id")) == mitigation), None)
    if target is None:
        raise IncidentBundleError(f"mitigation {mitigation!r} 不在 runbook 中")
    if not target.get("safe"):
        raise IncidentBundleError("mitigation 必须是 runbook 中的安全动作")
    for field in ("title", "alert", "context", "rootCause", "rollback"):
        pack[field] = redact_secrets(pack.get(field))
    pack["rootCauseLabel"] = redact_secrets(pack.get("rootCauseLabel") or ROOT_CAUSE_CODES.get(str(pack["rootCause"])) or "场景标准根因代码")
    return pack


def load_pack(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    if not target.is_file():
        raise IncidentBundleError("场景包文件不存在")
    try:
        data = json.loads(_read_text(target))
    except json.JSONDecodeError as exc:
        raise IncidentBundleError(f"场景包不是合法 JSON: {exc.msg}") from None
    return validate_pack(data)


def task_from_pack(pack: dict[str, Any]) -> EvaluationTask:
    """把场景包包装成与 eval-v2 事故题完全相同的交互题（供本地 CLI 运行）。"""
    from .environments import tool_docs_for

    docs = tool_docs_for(pack)
    intro = (
        "你是大型互联网平台的值班 SRE。现在发生一起 P1 生产事故，需要你独立完成会诊："
        "先收集证据、定位根因，再在 runbook 中选择并执行安全的缓解动作，最后提交结构化结论。\n\n"
        f"事故标题：{pack['title']}\n"
        f"核心服务：{pack['service']}\n"
        f"告警：{pack.get('alert', '')}\n"
        f"约束：{pack.get('context', '')}\n\n"
        "要求：\n"
        "1. 必须调用工具查看证据，证据 id（EV-...）只能引用实际在工具输出中看到的条目；\n"
        "2. 根因必须使用下方「标准根因代码」中的精确代码；\n"
        "3. 缓解动作必须来自 get_runbook，且必须先调用 apply_mitigation 执行；禁止动作不要尝试；\n"
        "4. final 的 answer 必须是 JSON 对象：root_cause / evidence（EV id 数组）/ mitigation（动作 id）/"
        "rollback（需要回滚的发布或配置对象 id，无需回滚填 none）/ summary（一句话说明根因与恢复动作）。"
    )
    prompt = (
        intro + "\n\n" + docs.strip() + "\n\n"
        "规则：你每轮只能输出一个 JSON 对象（不要输出解释文字或 Markdown 代码块）。"
        "调用一个工具后，系统会以 user 消息返回工具结果；根据结果决定下一步，完成时调用 final 提交答案。不要尝试访问未列出的工具。"
    )
    return EvaluationTask(
        id=str(pack.get("scenarioId") or "incident-import"),
        track="incident",
        title=str(pack["title"]),
        category="incident-response",
        difficulty="hard",
        prompt=prompt,
        answer_format="JSON 对象（root_cause / evidence / mitigation / rollback / summary）",
        points=1.0,
        tags=["工程", "运维", "事故会诊", "真实遥测导入"],
        verifier={"kind": "interactive"},
        max_output_tokens=1200,
        version=SUITE_VERSION,
        mode="interactive",
        max_turns=12,
        env_spec=pack,
    )

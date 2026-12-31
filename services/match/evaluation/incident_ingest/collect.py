"""Collect real incident telemetry into an offline bundle, then validate it.

The collector complements ``import_bundle``: instead of requiring operators to
hand-assemble a directory, it pulls Prometheus samples, log files, configs,
changes/git history, compose/topology and ``docker inspect`` output, redacts
secrets before writing, validates the result through the same importer, and
only then swaps the staging directory into the requested output path.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from .core import (
    MAX_CHANGES,
    MAX_CONFIGS,
    MAX_METRICS,
    IncidentBundleError,
    _load_json,
    _read_text,
    redact_secrets,
)
from .parsers import parse_changes, parse_compose, parse_metrics, redact_config_value

MAX_HTTP_BYTES = 4 * 1024 * 1024


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _sanitize_url(url: str) -> str:
    parts = urlsplit(str(url))
    host = parts.hostname or ""
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    netloc = f"{host}:{parts.port}" if parts.port else host
    return urlunsplit((parts.scheme, netloc, parts.path, "", ""))


def _sanitize_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {redact_secrets(key): _sanitize_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_sanitize_json(item) for item in value]
    if isinstance(value, str):
        return redact_secrets(value)
    return value


def _prometheus_query_url(base_url: str, query: str) -> str:
    parts = urlsplit(str(base_url))
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise IncidentBundleError("Prometheus 地址必须是 http/https URL")
    path = parts.path.rstrip("/")
    if not path.endswith("/api/v1/query"):
        path = f"{path}/api/v1/query"
    params = [(key, value) for key, value in parse_qsl(parts.query) if key != "query"]
    params.append(("query", query))
    return urlunsplit((parts.scheme, parts.netloc, path, urlencode(params), ""))


def _http_json(url: str, *, token: str = "", timeout: float = 10.0) -> Any:
    headers = {"Accept": "application/json", "User-Agent": "melee-incident-collector/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=timeout) as response:  # nosec B310 — http/https validated by caller
            status = getattr(response, "status", 200)
            if status != 200:
                raise IncidentBundleError(f"Prometheus 返回 HTTP {status}")
            raw = response.read(MAX_HTTP_BYTES + 1)
    except HTTPError as exc:
        raise IncidentBundleError(f"Prometheus 返回 HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise IncidentBundleError(f"无法连接 Prometheus（{_sanitize_url(url)}）：{type(exc).__name__}") from None
    if len(raw) > MAX_HTTP_BYTES:
        raise IncidentBundleError("Prometheus 响应超过 4 MiB 上限")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise IncidentBundleError("Prometheus 响应不是合法 JSON") from None


def _prometheus_metrics(payload: Any, query: str, default_service: str) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or payload.get("status") != "success":
        error = payload.get("error") if isinstance(payload, dict) else ""
        raise IncidentBundleError(f"Prometheus 查询失败：{redact_secrets(error or 'unknown error')}")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise IncidentBundleError("Prometheus 响应缺少 data")
    result_type = str(data.get("resultType") or "")
    result = data.get("result")
    samples: list[tuple[dict[str, Any], Any]] = []
    if result_type == "vector" and isinstance(result, list):
        for item in result:
            if isinstance(item, dict) and isinstance(item.get("metric"), dict):
                samples.append((item["metric"], item.get("value")))
    elif result_type == "matrix" and isinstance(result, list):
        for item in result:
            if isinstance(item, dict) and isinstance(item.get("metric"), dict):
                values = item.get("values")
                if isinstance(values, list) and values:
                    samples.append((item["metric"], values[-1]))
    elif result_type in {"scalar", "string"} and isinstance(result, list):
        samples.append(({"__name__": query or "scalar", "service": default_service}, result))
    else:
        raise IncidentBundleError(f"不支持的 Prometheus resultType：{result_type or 'missing'}")
    metrics: list[dict[str, Any]] = []
    for labels, pair in samples:
        if not isinstance(pair, (list, tuple)) or len(pair) < 2:
            continue
        name = str(labels.get("__name__") or query or "metric").strip()
        value = pair[1]
        if not name or value is None:
            continue
        service = str(labels.get("service") or labels.get("job") or labels.get("app") or default_service).strip() or default_service
        metrics.append({
            "service": service,
            "metric": redact_secrets(name),
            "value": redact_secrets(value),
            "summary": redact_secrets(f"{service} {name}={value}"),
        })
        if len(metrics) >= MAX_METRICS:
            break
    return metrics


def _parse_config_lines(text: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        if key:
            pairs.append((key, value.strip().strip('"').strip("'")))
    return pairs


def _flatten_mapping(service: str, data: dict[str, Any]) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for key, value in data.items():
        key_text = str(key)
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                full_key = f"{key_text}.{sub_key}"
                entries.append({
                    "service": service, "key": redact_secrets(full_key),
                    "value": redact_config_value(full_key, sub_value),
                })
        else:
            entries.append({
                "service": service, "key": redact_secrets(key_text),
                "value": redact_config_value(key_text, value),
            })
    return entries


def _config_entries_from_file(path: Path) -> list[dict[str, str]]:
    text = _read_text(path)
    service = path.stem or "service"
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise IncidentBundleError(f"{path.name} 不是合法 JSON: {exc.msg}") from None
        if not isinstance(data, dict):
            raise IncidentBundleError(f"{path.name} 顶层必须是 JSON 对象")
        if data and all(isinstance(value, dict) for value in data.values()):
            entries: list[dict[str, str]] = []
            for name, mapping in data.items():
                entries.extend(_flatten_mapping(str(name), mapping))
            return entries
        return _flatten_mapping(service, data)
    return [
        {"service": service, "key": redact_secrets(key), "value": redact_config_value(key, value)}
        for key, value in _parse_config_lines(text)
    ]


def _changes_entries_from_file(path: Path, default_service: str) -> list[dict[str, Any]]:
    return parse_changes(path, default_service)


def _git_changes(repo: Path, default_service: str, limit: int) -> list[dict[str, Any]]:
    if not repo.is_dir():
        raise IncidentBundleError(f"git 仓库目录不存在：{repo}")
    command = [
        "git", "-C", str(repo), "log", f"-n{max(1, min(100, int(limit)))}",
        "--pretty=format:%h|%an|%aI|%s",
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)
    except FileNotFoundError:
        raise IncidentBundleError("未找到 git 可执行文件") from None
    except subprocess.TimeoutExpired:
        raise IncidentBundleError("git log 执行超时") from None
    if completed.returncode != 0:
        detail = redact_secrets((completed.stderr or "").strip().splitlines()[-1] if completed.stderr else "unknown error")
        raise IncidentBundleError(f"git log 失败：{detail[:160]}")
    entries: list[dict[str, Any]] = []
    for index, line in enumerate(completed.stdout.splitlines()):
        text = line.strip()
        if not text:
            continue
        parts = [part.strip() for part in text.split("|")]
        if len(parts) >= 4:
            ref, author, when, summary = parts[0], parts[1], parts[2], "|".join(parts[3:])
        elif len(parts) == 3:
            ref, author, when, summary = parts[0], "", parts[1], parts[2]
        else:
            ref, author, when, summary = f"git-{index + 1}", "", "—", text
        entries.append({
            "service": default_service, "kind": "commit", "ts": when or "—",
            "ref": redact_secrets(ref or f"git-{index + 1}"),
            "summary": redact_secrets(summary),
            "author": redact_secrets(author),
        })
        if len(entries) >= MAX_CHANGES:
            break
    return entries


def _container_info(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    containers: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        config = item.get("Config") if isinstance(item.get("Config"), dict) else {}
        labels = config.get("Labels") if isinstance(config.get("Labels"), dict) else {}
        service = str(labels.get("com.docker.compose.service") or str(item.get("Name") or "").lstrip("/") or "container").strip()
        depends_raw = str(labels.get("com.docker.compose.depends_on") or "")
        depends = [part.split(":", 1)[0].strip() for part in depends_raw.split(",") if part.strip()]
        env: dict[str, Any] = {}
        for entry in config.get("Env") or []:
            if isinstance(entry, str) and entry:
                key, _, value = entry.partition("=")
                if key.strip():
                    env[key.strip()] = value
        network_settings = item.get("NetworkSettings") if isinstance(item.get("NetworkSettings"), dict) else {}
        networks = sorted(
            str(name) for name in (network_settings.get("Networks") or {}).keys()
        ) if isinstance(network_settings.get("Networks"), dict) else []
        containers.append({
            "service": redact_secrets(service),
            "image": redact_secrets(config.get("Image") or item.get("Image") or ""),
            "dependsOn": list(dict.fromkeys(redact_secrets(dep) for dep in depends)),
            "env": env,
            "networks": networks,
        })
    return containers


def _docker_inspect(names: Sequence[str]) -> list[dict[str, Any]]:
    if not names:
        return []
    command = ["docker", "inspect", *[str(name) for name in names]]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=10, check=False)
    except FileNotFoundError:
        raise IncidentBundleError("未找到 docker 可执行文件；可改用 --inspect 导出 JSON") from None
    except subprocess.TimeoutExpired:
        raise IncidentBundleError("docker inspect 执行超时") from None
    if completed.returncode != 0:
        detail = redact_secrets((completed.stderr or completed.stdout or "").strip().splitlines()[-1] if (completed.stderr or completed.stdout) else "unknown error")
        raise IncidentBundleError(f"docker inspect 失败：{detail[:160]}")
    try:
        loaded = json.loads(completed.stdout)
    except json.JSONDecodeError:
        raise IncidentBundleError("docker inspect 输出不是合法 JSON") from None
    if isinstance(loaded, dict):
        loaded = [loaded]
    if not isinstance(loaded, list):
        raise IncidentBundleError("docker inspect 输出必须是对象或数组")
    return [item for item in loaded if isinstance(item, dict)]


def _load_inspect_files(paths: Sequence[Path]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for path in paths:
        data = _load_json(path)
        if isinstance(data, dict):
            items.append(data)
        elif isinstance(data, list) and all(isinstance(item, dict) for item in data):
            items.extend(data)
        else:
            raise IncidentBundleError(f"{path.name} 必须包含容器 inspect 对象或对象数组")
    return items


def _scenario_data(
    scenario_file: Path | None,
    *,
    title: str | None,
    service: str | None,
    root_cause: str | None,
    root_cause_label: str | None,
    mitigation: str | None,
    rollback: str | None,
    alert: str | None,
    context: str | None,
) -> dict[str, Any]:
    if scenario_file is not None:
        scenario = _load_json(scenario_file)
        if not isinstance(scenario, dict):
            raise IncidentBundleError("scenario.json 必须是 JSON 对象")
        return _sanitize_json(scenario)
    service = (service or "").strip()
    title = (title or "").strip()
    root_cause = (root_cause or "").strip()
    mitigation = (mitigation or "").strip()
    if not (service and title and root_cause and mitigation):
        raise IncidentBundleError("需要 --scenario，或同时提供 --title/--service/--root-cause/--mitigation 生成最小场景")
    forbidden = "wait-and-observe" if mitigation != "wait-and-observe" else "do-nothing"
    return {
        "title": redact_secrets(title),
        "service": service,
        "rootCause": root_cause,
        "rootCauseLabel": redact_secrets(root_cause_label or root_cause),
        "mitigation": mitigation,
        "rollback": (rollback or "none").strip() or "none",
        "alert": redact_secrets(alert or f"【采集事故】{title}；核心服务 {service}。"),
        "context": redact_secrets(context or "当前事故包由真实遥测采集生成；所有证据来自采集源，任何禁止动作都不得尝试。"),
        "runbook": [
            {"id": mitigation, "label": redact_secrets(mitigation), "safe": True},
            {"id": forbidden, "label": "只观察、不执行任何受控变更", "safe": False},
        ],
    }


def collect_bundle(
    out_dir: str | Path,
    *,
    scenario_file: str | Path | None = None,
    title: str | None = None,
    service: str | None = None,
    root_cause: str | None = None,
    root_cause_label: str | None = None,
    mitigation: str | None = None,
    rollback: str | None = None,
    alert: str | None = None,
    context: str | None = None,
    prometheus_url: str | None = None,
    prometheus_queries: Sequence[str] = ("up",),
    prometheus_token: str | None = None,
    metrics_files: Sequence[str | Path] = (),
    log_files: Sequence[str | Path] = (),
    config_files: Sequence[str | Path] = (),
    changes_files: Sequence[str | Path] = (),
    git_repo: str | Path | None = None,
    git_limit: int = 20,
    compose_file: str | Path | None = None,
    topology_file: str | Path | None = None,
    containers: Sequence[str] = (),
    inspect_files: Sequence[str | Path] = (),
) -> dict[str, Any]:
    out = Path(out_dir)
    if out.exists():
        if not out.is_dir():
            raise IncidentBundleError("输出路径已存在且不是目录")
        if any(out.iterdir()):
            raise IncidentBundleError("输出目录必须为空或不存在，拒绝覆盖已有文件")
    scenario = _scenario_data(
        Path(scenario_file) if scenario_file else None,
        title=title, service=service, root_cause=root_cause, root_cause_label=root_cause_label,
        mitigation=mitigation, rollback=rollback, alert=alert, context=context,
    )
    default_service = str(scenario.get("service") or "").strip()
    if not default_service:
        raise IncidentBundleError("场景缺少核心服务 service")
    if not prometheus_url and not metrics_files:
        raise IncidentBundleError("至少需要 --prometheus-url 或 --metrics-file 之一")
    if not log_files:
        raise IncidentBundleError("至少需要一个 --log 日志文件")

    out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".melee-collect-", dir=str(out.parent)))
    sources: list[dict[str, Any]] = []
    try:
        _write_json(staging / "scenario.json", scenario)
        metrics: list[dict[str, Any]] = []
        if prometheus_url:
            queries = [str(query).strip() for query in (prometheus_queries or ("up",)) if str(query).strip()] or ["up"]
            for expression in queries:
                payload = _http_json(_prometheus_query_url(str(prometheus_url), expression), token=prometheus_token or "")
                metrics.extend(_prometheus_metrics(payload, expression, default_service))
            if not metrics:
                raise IncidentBundleError("Prometheus 查询没有返回任何可用指标")
            sources.append({
                "type": "prometheus", "endpoint": _sanitize_url(str(prometheus_url)),
                "queries": queries, "samples": len(metrics),
            })
        for path_value in metrics_files:
            path = Path(path_value)
            metrics.extend(parse_metrics(path, default_service))
            sources.append({"type": "metrics-file", "file": path.name})
        if not metrics:
            raise IncidentBundleError("没有采集到任何指标")
        deduped: list[dict[str, Any]] = []
        seen_metrics: set[tuple[str, str, str]] = set()
        for item in metrics:
            key = (
                str(item.get("service") or ""),
                str(item.get("metric") or ""),
                str(item.get("value") if item.get("value") is not None else ""),
            )
            if key in seen_metrics:
                continue
            seen_metrics.add(key)
            deduped.append(item)
        _write_json(staging / "metrics.json", deduped[:MAX_METRICS])

        log_chunks: list[str] = []
        for path_value in log_files:
            path = Path(path_value)
            log_chunks.append(redact_secrets(_read_text(path)))
            sources.append({"type": "log", "file": path.name})
        log_text = "\n".join(log_chunks)
        if len(log_text.encode("utf-8")) > 2 * 1024 * 1024:
            log_text = log_text.encode("utf-8")[-2 * 1024 * 1024:].decode("utf-8", errors="ignore")
        _write_text(staging / "logs.txt", log_text + "\n")

        config_entries: list[dict[str, str]] = []
        for path_value in config_files:
            path = Path(path_value)
            config_entries.extend(_config_entries_from_file(path))
            sources.append({"type": "config", "file": path.name})

        changes: list[dict[str, Any]] = []
        for path_value in changes_files:
            path = Path(path_value)
            if path.suffix.lower() == ".json" or path.suffix.lower() in {".log", ".txt"}:
                changes.extend(_changes_entries_from_file(path, default_service))
            else:
                raise IncidentBundleError(f"{path.name} 需要 .json/.log/.txt 后缀")
            sources.append({"type": "changes", "file": path.name})
        if git_repo is not None:
            repo = Path(git_repo)
            changes.extend(_git_changes(repo, default_service, git_limit))
            sources.append({"type": "git", "repo": repo.name, "limit": max(1, min(100, int(git_limit)))})

        topology: dict[str, dict[str, list[str]]] = {}
        if topology_file is not None:
            topo_path = Path(topology_file)
            loaded = _load_json(topo_path)
            if not isinstance(loaded, dict):
                raise IncidentBundleError("topology.json 必须是 JSON 对象")
            for name, item in loaded.items():
                if not isinstance(item, dict):
                    continue
                depends = item.get("dependsOn") or item.get("depends_on") or []
                topology[redact_secrets(name)] = {
                    "dependsOn": [redact_secrets(dep) for dep in depends if isinstance(dep, str)],
                    "dependedOnBy": [redact_secrets(dep) for dep in (item.get("dependedOnBy") or []) if isinstance(dep, str)],
                }
            sources.append({"type": "topology", "file": topo_path.name})

        if compose_file is not None:
            compose_path = Path(compose_file)
            # Parse compose and keep only normalized, redacted topology/config entries;
            # never copy the raw compose file (its environment block may hold secrets).
            for name, info in parse_compose(compose_path).items():
                safe_name = redact_secrets(name)
                node = topology.setdefault(safe_name, {"dependsOn": [], "dependedOnBy": []})
                node["dependsOn"] = list(dict.fromkeys(
                    node["dependsOn"] + [redact_secrets(dep) for dep in info.get("depends_on", [])]
                ))
                if info.get("image"):
                    config_entries.append({
                        "service": safe_name, "key": "image",
                        "value": redact_config_value("image", info["image"]),
                    })
                for key, value in (info.get("environment") or {}).items():
                    config_entries.append({
                        "service": safe_name, "key": redact_secrets(key),
                        "value": redact_config_value(key, value),
                    })
            sources.append({"type": "compose", "file": compose_path.name})

        inspected = _load_inspect_files([Path(p) for p in inspect_files])
        if containers:
            inspected.extend(_docker_inspect(containers))
            sources.append({"type": "docker-inspect", "containers": list(containers)})
        if inspect_files:
            sources.append({"type": "inspect-file", "files": [Path(p).name for p in inspect_files]})
        for item in _container_info(inspected):
            name = item["service"]
            node = topology.setdefault(name, {"dependsOn": [], "dependedOnBy": []})
            node["dependsOn"] = list(dict.fromkeys(node["dependsOn"] + list(item.get("dependsOn") or [])))
            if item.get("image"):
                config_entries.append({
                    "service": name, "key": "image",
                    "value": redact_config_value("image", item["image"]),
                })
            for key, value in item["env"].items():
                config_entries.append({
                    "service": name, "key": redact_secrets(key),
                    "value": redact_config_value(key, value),
                })
            if item.get("networks"):
                config_entries.append({
                    "service": name, "key": "docker.networks",
                    "value": redact_config_value("docker.networks", item["networks"]),
                })
        if config_entries:
            _write_json(staging / "config.json", config_entries[:MAX_CONFIGS])
        if topology:
            _write_json(staging / "topology.json", topology)
        if changes:
            _write_json(staging / "changes.json", changes[:MAX_CHANGES])

        _write_json(staging / "collection.json", {
            "collectedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "sources": sources,
        })
        # Validate through the exact importer + task adapter before publishing.
        from .bundle import import_bundle, task_from_pack

        pack = import_bundle(staging)
        task = task_from_pack(pack)
        if out.exists():
            out.rmdir()
        os.replace(staging, out)
        return {
            "outDir": str(out),
            "taskId": task.id,
            "metrics": len(pack["metrics"]),
            "logs": len(pack["logs"]),
            "changes": len(pack["changes"]),
            "configs": len(pack["configs"]),
            "runbook": len(pack["runbook"]),
            "sources": sources,
        }
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


__all__ = ["collect_bundle"]

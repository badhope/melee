#!/usr/bin/env python
"""从真实遥测来源采集并生成 melee 事故演练 bundle。

支持来源：
    Prometheus HTTP API   --prometheus-url URL [--metric-query EXPR]...
    指标文件              --metrics-file metrics.json|metrics.txt（可多次）
    日志文件              --log app.log（可多次；至少一个）
    配置文件              --config app.env|config.json（可多次）
    变更记录 / git 仓库   --changes changes.json|git.log；--git-repo ./repo
    编排与拓扑            --compose docker-compose.yml；--topology topology.json
    容器                  --container NAME（调用 docker inspect）或 --inspect FILE
    场景                  --scenario scenario.json，或 --title/--service/--root-cause/--mitigation

采集器会先脱敏再写入 bundle（配置值/日志/Bearer 凭据/URL 凭据），用现有导入器
校验通过后才原子落盘到 --out（输出目录必须为空或不存在）。Prometheus Bearer token
只从 --prometheus-token-env 指定的环境变量读取（默认 PROMETHEUS_TOKEN），不出现在
命令行或输出里。

用法：
    python scripts/collect_incident_bundle.py --out ./incident-export \
        --scenario ./scenario.json --prometheus-url http://127.0.0.1:9090 \
        --metric-query 'up{job="api"}' --log ./api.log --config ./api.env \
        --git-repo ./repo --compose ./docker-compose.yml --container api-1
    python scripts/import_incident_bundle.py --bundle ./incident-export --out incident-pack.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.match.evaluation.incident_ingest import IncidentBundleError, collect_bundle  # noqa: E402


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect real incident telemetry into a validated melee bundle")
    parser.add_argument("--out", required=True, help="empty or non-existent output directory for the bundle")
    parser.add_argument("--scenario", help="scenario.json with title/service/rootCause/mitigation/runbook")
    parser.add_argument("--title", help="incident title when generating a minimal scenario")
    parser.add_argument("--service", help="core service when generating a minimal scenario")
    parser.add_argument("--root-cause", help="root-cause code when generating a minimal scenario")
    parser.add_argument("--root-cause-label", help="human label for a custom root-cause code")
    parser.add_argument("--mitigation", help="safe mitigation action id when generating a minimal scenario")
    parser.add_argument("--rollback", help="rollback target when generating a minimal scenario")
    parser.add_argument("--alert", help="alert text when generating a minimal scenario")
    parser.add_argument("--context", help="context text when generating a minimal scenario")
    parser.add_argument("--prometheus-url", help="Prometheus base URL (http/https)")
    parser.add_argument("--metric-query", action="append", dest="metric_queries",
                        help="PromQL instant query (repeatable; default: up)")
    parser.add_argument("--prometheus-token-env", default="PROMETHEUS_TOKEN",
                        help="environment variable holding the Prometheus bearer token")
    parser.add_argument("--metrics-file", action="append", default=[],
                        help="local metrics.json / metrics.txt / metrics.prom (repeatable)")
    parser.add_argument("--log", action="append", default=[], help="log file to collect (repeatable; at least one)")
    parser.add_argument("--config", action="append", default=[], help="config file to sanitize (repeatable)")
    parser.add_argument("--changes", action="append", default=[],
                        help="changes.json or git-log-format text file (repeatable)")
    parser.add_argument("--git-repo", help="local git repository to read recent commits from")
    parser.add_argument("--git-limit", type=int, default=20, help="number of commits to read (1-100)")
    parser.add_argument("--compose", help="docker-compose.yml to normalize into topology/config")
    parser.add_argument("--topology", help="topology.json to include")
    parser.add_argument("--container", action="append", default=[], help="docker container name for docker inspect")
    parser.add_argument("--inspect", action="append", default=[], help="exported docker inspect JSON file (repeatable)")
    parser.add_argument("--json", action="store_true", dest="as_json", help="print the summary as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    token = os.environ.get(args.prometheus_token_env or "PROMETHEUS_TOKEN", "")
    try:
        summary = collect_bundle(
            args.out,
            scenario_file=args.scenario,
            title=args.title,
            service=args.service,
            root_cause=args.root_cause,
            root_cause_label=args.root_cause_label,
            mitigation=args.mitigation,
            rollback=args.rollback,
            alert=args.alert,
            context=args.context,
            prometheus_url=args.prometheus_url,
            prometheus_queries=args.metric_queries or ("up",),
            prometheus_token=token,
            metrics_files=args.metrics_file,
            log_files=args.log,
            config_files=args.config,
            changes_files=args.changes,
            git_repo=args.git_repo,
            git_limit=args.git_limit,
            compose_file=args.compose,
            topology_file=args.topology,
            containers=args.container,
            inspect_files=args.inspect,
        )
    except IncidentBundleError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"wrote {summary['outDir']} ({summary['metrics']} metrics, {summary['logs']} logs, "
              f"{summary['changes']} changes, {summary['configs']} configs, "
              f"{summary['runbook']} runbook actions, task {summary['taskId']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

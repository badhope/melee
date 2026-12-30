#!/usr/bin/env python
"""把一次真实事故的离线遥测目录转成 melee 确定性事故演练包。

目录内容（最小集）：
    scenario.json        标题/核心服务/根因根码/缓解动作/rollback/runbook（必填）
    metrics.json|txt     JSON 指标列表/字典，或 Prometheus 文本指标
    logs.txt|jsonl       纯文本日志或 JSONL（service= 或 [service] 或默认核心服务）
    changes.json|git_log.txt   变更列表或 git log --pretty=format:'%h|%an|%aI|%s'
    config.json，或 config/*.env|*.conf|*.json
    topology.json / docker-compose.yml  （可选；缺省自动从证据服务推导）

凭据字段（password/token/secret/api_key/Bearer/URL 账号密码）会在输出前脱敏为 [REDACTED]。

用法：
    python scripts/import_incident_bundle.py --bundle ./incident-export --out incident-pack.json
    python scripts/import_incident_bundle.py --bundle ./incident-export      # 输出 JSON 到 stdout
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.match.evaluation.incident_ingest import IncidentBundleError, import_bundle  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import a real incident telemetry bundle into a melee drill pack")
    parser.add_argument("--bundle", required=True, help="directory with scenario.json and exported telemetry")
    parser.add_argument("--out", help="write the normalized pack to this JSON path (atomic replace)")
    parser.add_argument("--quiet", action="store_true", help="do not print the JSON pack to stdout when --out is used")
    args = parser.parse_args(argv)
    try:
        pack = import_bundle(args.bundle)
    except IncidentBundleError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(pack, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(out)
        if not args.quiet:
            print(f"wrote {out} ({len(pack['metrics'])} metrics, {len(pack['logs'])} logs, "
                  f"{len(pack['changes'])} changes, {len(pack['configs'])} configs, "
                  f"{len(pack['runbook'])} runbook actions)")
        return 0
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

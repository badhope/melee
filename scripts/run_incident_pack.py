#!/usr/bin/env python
"""在本地用真实模型跑一份导入的事故演练包（不经过服务器/数据库）。

模型配置从参数或环境变量读取：
    MELEE_MODEL_BASE_URL / MELEE_MODEL_API_KEY / MELEE_MODEL（/ MELEE_MODEL_PROTOCOL）

用法：
    python scripts/run_incident_pack.py --pack incident-pack.json \
        --base-url https://api.example.com/v1 --model qwen-max --api-key "$KEY"
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.match.evaluation import runner  # noqa: E402
from services.match.evaluation.client import EvalModelConfig  # noqa: E402
from services.match.evaluation.incident_ingest import IncidentBundleError, load_pack, task_from_pack  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one imported incident drill pack against a model")
    parser.add_argument("--pack", required=True)
    parser.add_argument("--base-url", default=os.environ.get("MELEE_MODEL_BASE_URL", ""))
    parser.add_argument("--model", default=os.environ.get("MELEE_MODEL", ""))
    parser.add_argument("--protocol", default=os.environ.get("MELEE_MODEL_PROTOCOL", "openai"))
    parser.add_argument("--api-key", default=os.environ.get("MELEE_MODEL_API_KEY", ""))
    parser.add_argument("--max-tokens", type=int, default=1200)
    parser.add_argument("--json", action="store_true", help="print a machine-readable JSON summary")
    parser.add_argument("--require-pass", action="store_true", help="exit 1 when the model does not pass")
    args = parser.parse_args(argv)
    if not (args.base_url and args.model and args.api_key):
        parser.error("需要 --base-url/--model/--api-key（或对应 MELEE_MODEL_* 环境变量）")
    try:
        pack = load_pack(args.pack)
    except IncidentBundleError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    task = task_from_pack(pack)
    config = EvalModelConfig(
        base_url=args.base_url, api_key=args.api_key, model=args.model, protocol=args.protocol,
        temperature=0.2, max_tokens=args.max_tokens, timeout_s=90.0, max_retries=1,
    )
    outcome = runner._run_interactive(config, task, args.max_tokens)  # noqa: SLF001 - CLI 复用同一运行循环
    verification = outcome.get("verification")
    summary = {
        "scenarioId": task.id,
        "title": task.title,
        "status": outcome.get("status"),
        "error": outcome.get("error"),
        "passed": bool(verification and verification.passed),
        "score": float(verification.score) if verification else 0.0,
        "detail": verification.detail if verification else "",
        "checks": verification.checks if verification else [],
        "inputTokens": outcome.get("input_tokens"),
        "outputTokens": outcome.get("output_tokens"),
        "elapsedMs": outcome.get("elapsed_ms"),
        "output": outcome.get("output") or "",
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(f"# {task.title} — {summary['status']} — {'PASS' if summary['passed'] else 'FAIL'} ({summary['score']:.2f})")
        if summary["error"]:
            print(f"error: {summary['error']}")
        print(summary["output"])
        print(f"-> {summary['detail']}")
    if args.require_pass and not summary["passed"]:
        return 1
    return 0 if summary["status"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())

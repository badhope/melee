#!/usr/bin/env python3
"""Web asset gzip budget gate (excludes vendor/ Three.js)."""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
# Registered budgets in KiB (gzip level 9). Raising a budget is a deliberate PR change.
BUDGETS_KB = {
    "html": 105.0,
    "css": 150.0,
    "js": 500.0,
    "total": 720.0,
}


def gzip_size(path: Path) -> int:
    return len(gzip.compress(path.read_bytes(), compresslevel=9))


def collect() -> dict[str, dict[str, int]]:
    groups: dict[str, dict[str, int]] = {"html": {}, "css": {}, "js": {}}
    for path in sorted(WEB.rglob("*")):
        if not path.is_file():
            continue
        parts = path.relative_to(WEB).parts
        if "vendor" in parts or "assets" in parts or "test" in parts:
            continue
        suffix = path.suffix.lower()
        if suffix == ".html":
            groups["html"][path.relative_to(WEB).as_posix()] = gzip_size(path)
        elif suffix == ".css":
            groups["css"][path.relative_to(WEB).as_posix()] = gzip_size(path)
        elif suffix == ".js":
            groups["js"][path.relative_to(WEB).as_posix()] = gzip_size(path)
    return groups


def check(groups: dict[str, dict[str, int]] | None = None) -> list[str]:
    groups = groups if groups is not None else collect()
    problems: list[str] = []
    total = 0
    for kind in ("html", "css", "js"):
        size_kb = sum(groups.get(kind, {}).values()) / 1024.0
        total += size_kb
        if size_kb > BUDGETS_KB[kind]:
            problems.append(f"{kind} gzip {size_kb:.1f} KiB exceeds budget {BUDGETS_KB[kind]} KiB")
    if total > BUDGETS_KB["total"]:
        problems.append(f"total gzip {total:.1f} KiB exceeds budget {BUDGETS_KB['total']} KiB")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    groups = collect()
    sizes = {kind: round(sum(items.values()) / 1024.0, 1) for kind, items in groups.items()}
    sizes["total"] = round(sum(sizes.values()), 1)
    if args.json:
        print(json.dumps({"sizesKiB": sizes, "budgetsKiB": BUDGETS_KB}, indent=2))
    else:
        print(f"web gzip sizes (KiB): {sizes} / budgets {BUDGETS_KB}")
    problems = check(groups)
    for problem in problems:
        print("FAIL", problem, file=sys.stderr)
    if not problems:
        print("web budget ok")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
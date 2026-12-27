#!/usr/bin/env python3
"""Write or verify SHA256SUMS.txt for release artifacts.

Usage:
  python scripts/release_checksums.py write dist
  python scripts/release_checksums.py verify dist
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

TARGETS = ("melee-portable-win64.zip", "melee-setup.exe")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def artifact_files(directory: Path) -> list[Path]:
    exact = [directory / name for name in TARGETS if (directory / name).is_file()]
    if exact:
        return exact
    # Installer name can carry a version suffix (melee-setup-1.2.3-win64.exe).
    setup = sorted(directory.glob("melee-setup*.exe"))
    portable = sorted(directory.glob("melee-portable*.zip"))
    return portable + setup


def write_sums(directory: Path, names: list[str] | None = None) -> Path:
    directory = Path(directory)
    files = artifact_files(directory)
    if names:
        wanted = set(names)
        files = [path for path in files if path.name in wanted or path.name in TARGETS]
    if not files:
        raise SystemExit(f"no release artifacts found in {directory}")
    lines = [f"{sha256_file(path)}  {path.name}" for path in sorted(files, key=lambda p: p.name)]
    target = directory / "SHA256SUMS.txt"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def verify_sums(directory: Path) -> list[str]:
    directory = Path(directory)
    manifest = directory / "SHA256SUMS.txt"
    if not manifest.is_file():
        return ["SHA256SUMS.txt missing"]
    problems: list[str] = []
    entries = 0
    for raw in manifest.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            problems.append(f"malformed line: {line}")
            continue
        expected, name = parts[0], parts[1].lstrip("*")
        path = directory / name
        if not path.is_file():
            problems.append(f"missing artifact: {name}")
            continue
        entries += 1
        actual = sha256_file(path)
        if actual != expected:
            problems.append(f"checksum mismatch: {name}")
    if entries == 0 and not problems:
        problems.append("manifest has no entries")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("write", "verify"))
    parser.add_argument("directory")
    parser.add_argument("--name", action="append", default=[], help="limit to these artifact names")
    args = parser.parse_args(argv)
    directory = Path(args.directory)
    if args.action == "write":
        target = write_sums(directory, args.name or None)
        print(f"wrote {target}")
        return 0
    problems = verify_sums(directory)
    if problems:
        for problem in problems:
            print(f"FAIL {problem}", file=sys.stderr)
        return 1
    print(f"OK checksums verified in {directory}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
#!/usr/bin/env python3
"""Backup → restore into a fresh directory → start isolated service → verify."""
from __future__ import annotations

import argparse
import json
import shutil
import socket
import sqlite3
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from _harness import start_server, stop_process, wait_health  # noqa: E402


def _backup_sqlite(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(source))
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def _get(base: str, path: str):
    with urllib.request.urlopen(base + path, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def _post(base: str, path: str, body: dict):
    req = urllib.request.Request(
        base + path, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def run_drill(source_db: str | Path, *, keep: bool = False) -> dict:
    source_db = Path(source_db)
    if not source_db.exists():
        raise SystemExit(f"database not found: {source_db}")
    work = Path(tempfile.mkdtemp(prefix="melee-restore-drill-"))
    restored_dir = work / "restored"
    restored_db = restored_dir / "match.db"
    _backup_sqlite(source_db, restored_db)
    source_media = source_db.parent
    if (source_media / "cards").is_dir():
        shutil.copytree(source_media / "cards", restored_dir / "cards", dirs_exist_ok=True)
    if (source_media / "clips").is_dir():
        shutil.copytree(source_media / "clips", restored_dir / "clips", dirs_exist_ok=True)

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    base = f"http://127.0.0.1:{port}"
    proc = start_server(port, str(restored_db), extra_env={"MELEE_SCHEDULE": "off"})
    checks: list[str] = []
    problems: list[str] = []
    try:
        wait_health(base, timeout=30)
        checks.append("health")
        with sqlite3.connect(str(restored_db)) as conn:
            rows = conn.execute("SELECT match_id FROM matches ORDER BY created_at DESC LIMIT 5").fetchall()
        match_id = rows[0][0] if rows else None
        if match_id:
            events = _get(base, f"/matches/{match_id}/events")["events"]
            if not events:
                problems.append(f"restored match {match_id} has no events")
            checks.append("events")
            recap = _get(base, f"/matches/{match_id}/recap")
            if not recap.get("oneLine"):
                problems.append("restored recap is empty")
            checks.append("recap")
            ticket = _post(base, f"/matches/{match_id}/media-ticket", {})
            if not ticket.get("ticket"):
                problems.append("restored media ticket failed")
            checks.append("media-ticket")
            with urllib.request.urlopen(base + f"/matches/{match_id}/card.png", timeout=30) as response:
                png = response.read(8)
            if png != b"\x89PNG\r\n\x1a\n":
                problems.append("restored card is not a PNG")
            checks.append("card")
        else:
            check_match = _post(base, "/matches", {"game": "tic-tac-toe", "seed": 1, "players": [{"id": "A"}, {"id": "B"}]})
            if not check_match.get("matchId"):
                problems.append("could not create a match on restored service")
            checks.append("create-match")
    finally:
        stop_process(proc)
    result = {
        "ok": not problems,
        "checks": checks,
        "problems": problems,
        "restoredDir": str(restored_dir),
    }
    if not keep:
        shutil.rmtree(work, ignore_errors=True)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("database", nargs="?", default="data/match.db")
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    report = run_drill(args.database, keep=args.keep)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
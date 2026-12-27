"""Versioned lineups: reusable player/model configurations snapshotted per match."""

from __future__ import annotations

import hashlib
import sqlite3
import time
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS lineups (
  lineup_id  TEXT NOT NULL,
  version    INTEGER NOT NULL,
  name       TEXT NOT NULL,
  game       TEXT NOT NULL,
  specs      TEXT NOT NULL,
  created_at REAL NOT NULL,
  PRIMARY KEY (lineup_id, version)
);
CREATE TABLE IF NOT EXISTS lineup_heads (
  lineup_id  TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  game       TEXT NOT NULL,
  version    INTEGER NOT NULL,
  updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS match_lineups (
  match_id     TEXT PRIMARY KEY,
  lineup_id    TEXT NOT NULL,
  version      INTEGER NOT NULL,
  game         TEXT NOT NULL,
  specs_hash   TEXT NOT NULL,
  snapshot     TEXT NOT NULL,
  created_at   REAL NOT NULL
);
"""


class LineupError(ValueError):
    pass


def _connect(db_path: str | Path) -> sqlite3.Connection:
    from .db import connect, ensure_schema

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(str(db_path), timeout=10, rows=True)
    ensure_schema(conn, db_path, SCHEMA, "lineups")
    return conn


def _normalize_specs(specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(specs, list) or len(specs) < 2 or len(specs) > 16:
        raise LineupError("lineup needs 2-16 player specs")
    ids = []
    for spec in specs:
        if not isinstance(spec, dict):
            raise LineupError("each player spec must be an object")
        pid = str(spec.get("id") or "").strip()
        if not pid or len(pid) > 32:
            raise LineupError("player id must be 1-32 characters")
        ids.append(pid)
    if len(set(ids)) != len(ids):
        raise LineupError("player ids must be unique")
    return specs


def specs_hash(specs: list[dict[str, Any]]) -> str:
    import json

    canonical = json.dumps(specs, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def save_lineup(db_path: str | Path, name: str, game: str, specs: list[dict[str, Any]]) -> dict[str, Any]:
    import json

    cleaned = str(name or "").strip()
    if not cleaned or len(cleaned) > 80:
        raise LineupError("lineup name must be 1-80 characters")
    game_id = str(game or "").strip()
    if not game_id:
        raise LineupError("game is required")
    normalized = _normalize_specs(specs)
    lineup_id = "ln_" + specs_hash([cleaned, game_id])[:10]
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT name, version FROM lineup_heads WHERE lineup_id = ?", (lineup_id,)).fetchone()
        if row is not None and row["name"] != cleaned:
            # Extremely unlikely hash collision on different names: keep ids separate.
            lineup_id = "ln_" + specs_hash([cleaned, game_id, str(time.time())])[:10]
            row = None
        version = int(row["version"]) + 1 if row is not None else 1
        conn.execute(
            "INSERT INTO lineups (lineup_id, version, name, game, specs, created_at) VALUES (?,?,?,?,?,?)",
            (lineup_id, version, cleaned, game_id, json.dumps(normalized, ensure_ascii=False), time.time()),
        )
        conn.execute(
            "INSERT INTO lineup_heads (lineup_id, name, game, version, updated_at) VALUES (?,?,?,?,?) "
            "ON CONFLICT(lineup_id) DO UPDATE SET name=excluded.name, game=excluded.game, version=excluded.version, updated_at=excluded.updated_at",
            (lineup_id, cleaned, game_id, version, time.time()),
        )
        conn.commit()
        return _row_dict(conn, lineup_id, version)
    finally:
        conn.close()


def _row_dict(conn: sqlite3.Connection, lineup_id: str, version: int | None = None) -> dict[str, Any]:
    import json

    if version is None:
        row = conn.execute(
            "SELECT l.lineup_id, l.version, l.name, l.game, l.specs, l.created_at FROM lineups l "
            "JOIN lineup_heads h ON h.lineup_id = l.lineup_id AND h.version = l.version WHERE l.lineup_id = ?",
            (lineup_id,),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT lineup_id, version, name, game, specs, created_at FROM lineups WHERE lineup_id = ? AND version = ?",
            (lineup_id, version),
        ).fetchone()
    if row is None:
        raise KeyError(lineup_id)
    specs = json.loads(row["specs"])
    return {
        "lineupId": row["lineup_id"],
        "version": row["version"],
        "name": row["name"],
        "game": row["game"],
        "specs": specs,
        "specsHash": specs_hash(specs),
        "createdAt": row["created_at"],
    }


def get_lineup(db_path: str | Path, lineup_id: str, version: int | None = None) -> dict[str, Any]:
    conn = _connect(db_path)
    try:
        return _row_dict(conn, lineup_id, version)
    except KeyError:
        raise LineupError(f"lineup {lineup_id} not found") from None
    finally:
        conn.close()


def list_lineups(db_path: str | Path) -> list[dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            "SELECT l.lineup_id, l.version, l.name, l.game, l.specs, l.created_at FROM lineups l "
            "JOIN lineup_heads h ON h.lineup_id = l.lineup_id AND h.version = l.version ORDER BY l.name"
        ).fetchall()
    finally:
        conn.close()
    out = []
    for row in rows:
        item = _row_dict_from_row(row)
        out.append(item)
    return out


def _row_dict_from_row(row: sqlite3.Row) -> dict[str, Any]:
    import json

    specs = json.loads(row["specs"])
    return {
        "lineupId": row["lineup_id"],
        "version": row["version"],
        "name": row["name"],
        "game": row["game"],
        "specsCount": len(specs),
        "specsHash": specs_hash(specs),
        "createdAt": row["created_at"],
    }


def lineup_versions(db_path: str | Path, lineup_id: str) -> list[dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            "SELECT lineup_id, version, name, game, specs, created_at FROM lineups WHERE lineup_id = ? ORDER BY version",
            (lineup_id,),
        ).fetchall()
    finally:
        conn.close()
    return [_row_dict_from_row(row) for row in rows]


def delete_lineup(db_path: str | Path, lineup_id: str) -> bool:
    conn = _connect(db_path)
    try:
        cur = conn.execute("DELETE FROM lineup_heads WHERE lineup_id = ?", (lineup_id,))
        conn.execute("DELETE FROM lineups WHERE lineup_id = ?", (lineup_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()

def link_match_lineup(db_path: str | Path, match_id: str, lineup: dict[str, Any]) -> None:
    """Persist an immutable snapshot of the lineup used to create a match."""
    import json

    conn = _connect(db_path)
    try:
        conn.execute(
            "INSERT OR IGNORE INTO match_lineups (match_id, lineup_id, version, game, specs_hash, snapshot, created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (
                match_id, lineup["lineupId"], int(lineup["version"]), lineup["game"],
                lineup["specsHash"], json.dumps(lineup, ensure_ascii=False), time.time(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def match_lineup(db_path: str | Path, match_id: str) -> dict[str, Any] | None:
    import json

    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT snapshot FROM match_lineups WHERE match_id = ?", (match_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    try:
        data = json.loads(row["snapshot"])
    except (TypeError, ValueError):
        return None
    return data if isinstance(data, dict) else None

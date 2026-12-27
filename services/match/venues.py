"""Venues and tables: a live multi-table overview for event operators."""

from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from .eventlog import has_match

SCHEMA = """
CREATE TABLE IF NOT EXISTS venues (
  venue_id   TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  stage_id   TEXT NOT NULL DEFAULT 'default',
  updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS venue_tables (
  venue_id   TEXT NOT NULL,
  table_id   TEXT NOT NULL,
  match_id   TEXT NOT NULL,
  updated_at REAL NOT NULL,
  PRIMARY KEY (venue_id, table_id)
);
"""

_ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$")


class VenueError(ValueError):
    pass


def _connect(db_path: str | Path) -> sqlite3.Connection:
    from .db import connect, ensure_schema

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(str(db_path), timeout=10, rows=True)
    ensure_schema(conn, db_path, SCHEMA, "venues")
    return conn


def save_venue(db_path: str | Path, venue_id: str, name: str, stage_id: str = "default") -> dict[str, Any]:
    if not _ID.match(venue_id or ""):
        raise VenueError("venueId must be 1-48 letters, digits, '-' or '_'")
    cleaned = str(name or "").strip()
    if not cleaned or len(cleaned) > 80:
        raise VenueError("name must be 1-80 characters")
    stage = str(stage_id or "default").strip()[:48] or "default"
    conn = _connect(db_path)
    try:
        conn.execute(
            "INSERT INTO venues (venue_id, name, stage_id, updated_at) VALUES (?,?,?,?) "
            "ON CONFLICT(venue_id) DO UPDATE SET name=excluded.name, stage_id=excluded.stage_id, updated_at=excluded.updated_at",
            (venue_id, cleaned, stage, time.time()),
        )
        conn.commit()
    finally:
        conn.close()
    return {"venueId": venue_id, "name": cleaned, "stageId": stage}


def add_table(db_path: str | Path, venue_id: str, table_id: str, match_id: str) -> dict[str, Any]:
    if not _ID.match(venue_id or "") or not _ID.match(table_id or ""):
        raise VenueError("venue and table ids must be 1-48 letters, digits, '-' or '_'")
    if not has_match(db_path, match_id):
        raise VenueError("match not found")
    conn = _connect(db_path)
    try:
        venue = conn.execute("SELECT stage_id FROM venues WHERE venue_id = ?", (venue_id,)).fetchone()
        if venue is None:
            raise VenueError("venue not found")
        conn.execute(
            "INSERT INTO venue_tables (venue_id, table_id, match_id, updated_at) VALUES (?,?,?,?) "
            "ON CONFLICT(venue_id, table_id) DO UPDATE SET match_id=excluded.match_id, updated_at=excluded.updated_at",
            (venue_id, table_id, match_id, time.time()),
        )
        conn.commit()
    finally:
        conn.close()
    return {"venueId": venue_id, "tableId": table_id, "matchId": match_id}


def overview(db_path: str | Path) -> dict[str, Any]:
    """Two-dimensional venue/table layout with watch and 3D URLs per table."""
    conn = _connect(db_path)
    try:
        venues = conn.execute("SELECT venue_id, name, stage_id FROM venues ORDER BY venue_id").fetchall()
        tables = conn.execute(
            "SELECT venue_id, table_id, match_id FROM venue_tables ORDER BY venue_id, table_id"
        ).fetchall()
    finally:
        conn.close()
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in tables:
        grouped.setdefault(row["venue_id"], []).append(
            {
                "tableId": row["table_id"],
                "matchId": row["match_id"],
                "watchUrl": f"/watch.html?match={row['match_id']}&embed=1",
                "arenaUrl": f"/arena3d.html?match={row['match_id']}",
            }
        )
    out = [
        {
            "venueId": row["venue_id"],
            "name": row["name"],
            "stageId": row["stage_id"],
            "tables": grouped.get(row["venue_id"], []),
        }
        for row in venues
    ]
    return {"count": len(out), "tableCount": len(tables), "venues": out}
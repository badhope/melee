"""Validated stage packs: colours, camera presets, labels and layout."""

from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS stage_packs (
  stage_id   TEXT PRIMARY KEY,
  data       TEXT NOT NULL,
  updated_at REAL NOT NULL
);
"""

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_ALLOWED_KEYS = {"id", "name", "brandName", "colors", "camera", "labels", "layout"}
_COLOR_KEYS = {
    "gold": "--a3-gold",
    "cyan": "--a3-cyan",
    "cyanSoft": "--a3-cyan-soft",
    "space": "--a3-space",
    "ambient": "--a3-ambient",
    "accent": "--accent",
    "accentB": "--accent-b",
    "bg": "--bg",
    "panel": "--panel",
}
_CAMERAS = {"broadcast", "top", "side", "free"}
_LAYOUTS = {"arena", "studio", "broadcast"}


class StageValidationError(ValueError):
    """A stage pack failed schema validation."""


def default_stage() -> dict[str, Any]:
    return {
        "id": "default",
        "name": "Halo Arena",
        "brandName": "melee",
        "colors": {},
        "camera": ["broadcast", "top", "side", "free"],
        "labels": {},
        "layout": "arena",
        "builtin": True,
    }


def validate_stage_pack(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise StageValidationError("stage pack must be a JSON object")
    unknown = set(raw) - _ALLOWED_KEYS - {"builtin"}
    if unknown:
        raise StageValidationError(f"unknown stage pack fields: {', '.join(sorted(unknown))}")
    stage_id = str(raw.get("id") or "").strip()
    if not re.match(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$", stage_id):
        raise StageValidationError("id must be 1-48 chars of letters, digits, '-' or '_'")
    name = str(raw.get("name") or "").strip()
    if not name or len(name) > 80:
        raise StageValidationError("name must be 1-80 characters")
    brand = str(raw.get("brandName") or "melee").strip()
    if len(brand) > 40:
        raise StageValidationError("brandName must be at most 40 characters")
    colors = raw.get("colors")
    if colors is None:
        colors = {}
    if not isinstance(colors, dict):
        raise StageValidationError("colors must be an object")
    clean_colors: dict[str, str] = {}
    for key, value in colors.items():
        if key not in _COLOR_KEYS:
            raise StageValidationError(f"unsupported color hook {key}")
        if not isinstance(value, str) or not _HEX.match(value):
            raise StageValidationError(f"color {key} must be a hex colour")
        clean_colors[key] = value
    camera = raw.get("camera")
    if camera is None:
        camera = ["broadcast", "top", "side", "free"]
    if not isinstance(camera, list) or not camera or any(item not in _CAMERAS for item in camera):
        raise StageValidationError("camera must be a non-empty subset of broadcast/top/side/free")
    labels = raw.get("labels")
    if labels is None:
        labels = {}
    if not isinstance(labels, dict):
        raise StageValidationError("labels must be an object")
    clean_labels: dict[str, str] = {}
    for key, value in labels.items():
        if not isinstance(key, str) or not isinstance(value, str) or len(key) > 60 or len(value) > 120:
            raise StageValidationError("labels must map short strings to strings")
        clean_labels[key] = value
    layout = str(raw.get("layout") or "arena")
    if layout not in _LAYOUTS:
        raise StageValidationError("layout must be arena, studio or broadcast")
    return {
        "id": stage_id,
        "name": name,
        "brandName": brand,
        "colors": clean_colors,
        "camera": list(dict.fromkeys(camera)),
        "labels": clean_labels,
        "layout": layout,
    }


def _connect(db_path: str | Path) -> sqlite3.Connection:
    from .db import connect, ensure_schema

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(str(db_path), timeout=10, rows=True)
    ensure_schema(conn, db_path, SCHEMA, "stages")
    return conn


def save_stage(db_path: str | Path, raw: dict[str, Any]) -> dict[str, Any]:
    stage = validate_stage_pack(raw)
    conn = _connect(db_path)
    try:
        conn.execute(
            "INSERT INTO stage_packs (stage_id, data, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(stage_id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
            (stage["id"], json.dumps(stage, ensure_ascii=False), time.time()),
        )
        conn.commit()
    finally:
        conn.close()
    return stage


def list_stages(db_path: str | Path) -> list[dict[str, Any]]:
    out = [default_stage()]
    conn = _connect(db_path)
    try:
        rows = conn.execute("SELECT data FROM stage_packs ORDER BY stage_id").fetchall()
    finally:
        conn.close()
    for row in rows:
        try:
            data = json.loads(row["data"])
        except (TypeError, ValueError):
            continue
        if isinstance(data, dict):
            data["builtin"] = False
            out.append(data)
    return out


def get_stage(db_path: str | Path, stage_id: str | None) -> dict[str, Any]:
    """Unknown or malformed stage IDs fall back to the default pack safely."""
    if not stage_id or stage_id == "default":
        return default_stage()
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT data FROM stage_packs WHERE stage_id = ?", (stage_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        return {**default_stage(), "fallback": True}
    try:
        data = json.loads(row["data"])
        data = validate_stage_pack(data)
        data["builtin"] = False
        return data
    except (TypeError, ValueError):
        return {**default_stage(), "fallback": True}


def stage_css_vars(stage: dict[str, Any]) -> dict[str, str]:
    return {_COLOR_KEYS[key]: value for key, value in (stage.get("colors") or {}).items() if key in _COLOR_KEYS}
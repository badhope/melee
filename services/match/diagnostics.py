"""Redacted, reproducible diagnostic bundles for a single match."""

from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path
from typing import Any

from .eventlog import read_match
from .recap import build_recap

_SECRET_KEY_MARKERS = (
    "apikey",
    "api_key",
    "authorization",
    "secret",
    "password",
    "token",
    "credential",
    "privatekey",
    "private_key",
)

_SECRET_VALUE_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{8,}", re.IGNORECASE),
    re.compile(r"\b(?:ghp|gho|github_pat|xox[baprs])_[A-Za-z0-9_]{8,}\b"),
)


def redact_secrets(value: Any, key: str = "") -> Any:
    """Recursively strip credential-looking keys and token-shaped substrings."""
    lowered = key.lower().replace("-", "").replace("_", "")
    if any(marker.replace("_", "") in lowered for marker in _SECRET_KEY_MARKERS) and value:
        return "***redacted***"
    if isinstance(value, dict):
        return {str(k): redact_secrets(v, str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_secrets(item, key) for item in value]
    if isinstance(value, tuple):
        return [redact_secrets(item, key) for item in value]
    if isinstance(value, str):
        text = value
        for pattern in _SECRET_VALUE_PATTERNS:
            text = pattern.sub("***redacted***", text)
        return text
    return value


def _scrub_text(text: str) -> str:
    for pattern in _SECRET_VALUE_PATTERNS:
        text = pattern.sub("***redacted***", text)
    return text


def _failed_turns(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failed: list[dict[str, Any]] = []
    for event in events:
        kind = event.get("type")
        payload = event.get("payload") or {}
        if kind == "action.rejected":
            failed.append(
                {
                    "seq": event.get("seq"),
                    "player": event.get("player"),
                    "kind": "rejected",
                    "reason": payload.get("reason", ""),
                }
            )
        elif kind == "action.applied" and (payload.get("action") or {}).get("kind") == "forfeit":
            failed.append(
                {
                    "seq": event.get("seq"),
                    "player": event.get("player"),
                    "kind": "forfeit",
                    "reason": payload.get("reason", ""),
                }
            )
    return failed


def _event_summary(events: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    timeline: list[dict[str, Any]] = []
    for event in events:
        kind = str(event.get("type") or "")
        counts[kind] = counts.get(kind, 0) + 1
        if len(timeline) < 200:
            timeline.append(
                {
                    "seq": event.get("seq"),
                    "type": kind,
                    "player": event.get("player"),
                    "at": event.get("at"),
                }
            )
    return {"total": len(events), "counts": counts, "timeline": timeline, "truncated": len(events) > len(timeline)}


def build_diagnostic(
    db_path: str | Path,
    match_id: str,
    *,
    trace_id: str = "",
    input_price_per_mtok: float | None = None,
    output_price_per_mtok: float | None = None,
) -> dict[str, Any]:
    """Build a redacted diagnostic bundle that still explains every failure."""
    from .insights import build_insights

    events = read_match(db_path, match_id)
    created = next((event for event in events if event.get("type") == "match.created"), None)
    payload = (created or {}).get("payload") or {}
    config = redact_secrets(payload.get("config") or {})
    recap = build_recap(events)
    insights_events = []
    for event in events[-1000:]:
        insights_events.append(
            {
                "type": event.get("type"),
                "player": event.get("player"),
                "payload": redact_secrets(event.get("payload") or {}),
            }
        )
    insights = build_insights(
        insights_events,
        input_price_per_mtok=input_price_per_mtok,
        output_price_per_mtok=output_price_per_mtok,
    )
    problems = _scrub_text(json.dumps(recap.get("problems") or [], ensure_ascii=False))
    failed = redact_secrets(_failed_turns(events))
    fingerprint_source = json.dumps(
        [(event.get("seq"), event.get("type"), event.get("player")) for event in events],
        ensure_ascii=False,
    )
    import hashlib

    return {
        "schema": "melee.diagnostic.v1",
        "matchId": match_id,
        "traceId": _scrub_text(trace_id or ""),
        "game": payload.get("game") or "",
        "players": payload.get("players") or [],
        "seed": payload.get("seed"),
        "config": config,
        "eventSummary": _event_summary(events),
        "eventFingerprint": hashlib.sha256(fingerprint_source.encode("utf-8")).hexdigest(),
        "recapProblems": json.loads(problems) if isinstance(problems, str) else problems,
        "failedTurns": failed,
        "insights": insights,
        "reproduce": {
            "matchId": match_id,
            "game": payload.get("game") or "",
            "players": payload.get("players") or [],
            "config": config,
            "note": "Replay from the stored event log or create a match with the same game and config; secrets are intentionally absent.",
        },
        "redaction": {"applied": True, "secretPatterns": len(_SECRET_VALUE_PATTERNS)},
    }


def diagnostic_zip(bundle: dict[str, Any]) -> bytes:
    """Pack the JSON bundle plus a short human-readable summary into a zip."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("diagnostic.json", json.dumps(bundle, ensure_ascii=False, indent=2))
        lines = [
            f"match: {bundle.get('matchId', '')}",
            f"game: {bundle.get('game', '')}",
            f"trace: {bundle.get('traceId', '')}",
            f"events: {(bundle.get('eventSummary') or {}).get('total', 0)}",
            f"failed turns: {len(bundle.get('failedTurns') or [])}",
            f"recap problems: {len(bundle.get('recapProblems') or [])}",
        ]
        archive.writestr("summary.txt", "\n".join(lines) + "\n")
    return buffer.getvalue()
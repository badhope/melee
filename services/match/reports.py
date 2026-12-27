"""Auditable match report bundles with SHA256 manifests."""

from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path
from typing import Any

from .eventlog import read_match
from .insights import build_insights
from .messages import localize_recap
from .recap import build_recap


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _root_hash(hashes: dict[str, str]) -> str:
    joined = "".join(f"{name}:{hashes[name]}\n" for name in sorted(hashes))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def build_report(db_path: str | Path, match_id: str, *, lang: str = "") -> dict[str, Any]:
    events = read_match(db_path, match_id)
    created = next((event for event in events if event.get("type") == "match.created"), None)
    config = {
        "game": ((created or {}).get("payload") or {}).get("game"),
        "players": ((created or {}).get("payload") or {}).get("players") or [],
        "config": ((created or {}).get("payload") or {}).get("config") or {},
    }
    recap = build_recap(events)
    if lang:
        recap = localize_recap(recap, lang)
    insights = build_insights(events)
    sections = {"events": events, "config": config, "insights": insights, "recap": recap}
    hashes = {name: _sha256(value) for name, value in sections.items()}
    return {
        "schema": "melee.report.v1",
        "matchId": match_id,
        **sections,
        "manifest": {
            "algorithm": "sha256",
            "sections": hashes,
            "root": _root_hash(hashes),
        },
    }


def verify_report(report: dict[str, Any]) -> dict[str, Any]:
    """Recompute every section hash and the root; report tampering precisely."""
    problems: list[str] = []
    manifest = report.get("manifest") if isinstance(report, dict) else None
    if not isinstance(manifest, dict) or not isinstance(manifest.get("sections"), dict):
        return {"ok": False, "problems": ["manifest missing or malformed"]}
    expected = manifest["sections"]
    for section in ("events", "config", "insights", "recap"):
        if section not in report:
            problems.append(f"section {section} missing")
            continue
        actual = _sha256(report[section])
        if section not in expected:
            problems.append(f"manifest lacks section {section}")
        elif actual != expected[section]:
            problems.append(f"section {section} hash mismatch")
    if not problems:
        root = _root_hash(expected)
        if root != manifest.get("root"):
            problems.append("manifest root hash mismatch")
    return {"ok": not problems, "problems": problems, "root": manifest.get("root")}


def report_html(report: dict[str, Any]) -> str:
    """Printable, dependency-free HTML report; all user text is escaped."""
    manifest = report.get("manifest") or {}
    rows = "\n".join(
        f"<tr><td>{html.escape(str(name))}</td><td><code>{html.escape(str(value))}</code></td></tr>"
        for name, value in (manifest.get("sections") or {}).items()
    )
    recap = report.get("recap") or {}
    players = "\n".join(
        "<tr>"
        f"<td>{html.escape(str(row.get('player')))}</td>"
        f"<td>{html.escape(str(row.get('turns')))}</td>"
        f"<td>{html.escape(str((row.get('latencyMs') or {}).get('p50')))}</td>"
        f"<td>{html.escape(str((row.get('tokens') or {}).get('total')))}</td>"
        f"<td>{html.escape(str(row.get('costLabel')))}</td>"
        "</tr>"
        for row in report.get("insights", {}).get("players", [])
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>melee report · {html.escape(str(report.get('matchId', '')))}</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:900px;margin:32px auto;padding:0 20px;color:#111827;background:#fff}}
h1{{font-size:26px}} table{{border-collapse:collapse;width:100%;margin:16px 0}}
th,td{{border:1px solid #d1d5db;padding:8px;text-align:left;font-size:14px;vertical-align:top}}
code{{font-size:12px;word-break:break-all}} .manifest{{background:#f9fafb}}
@media print{{body{{margin:0}}}}
</style></head><body>
<h1>melee report · {html.escape(str(report.get('matchId', '')))}</h1>
<p><strong>One line:</strong> {html.escape(str(recap.get('oneLine', '')))}</p>
<p><strong>Winner:</strong> {html.escape(str(recap.get('winner') or '—'))}</p>
<h2>Players</h2>
<table><thead><tr><th>Player</th><th>Turns</th><th>p50 ms</th><th>Tokens</th><th>Cost</th></tr></thead><tbody>{players}</tbody></table>
<h2>Manifest (SHA256)</h2>
<table class="manifest"><tbody>{rows}<tr><td><strong>root</strong></td><td><code>{html.escape(str(manifest.get('root', '')))}</code></td></tr></tbody></table>
</body></html>"""
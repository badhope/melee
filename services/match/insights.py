"""Per-match insights derived only from the append-only event log.

Nothing here touches the database or runner state: the same event stream that
drives the broadcast also drives latency, token and cost summaries, so a replay
and a live match always produce identical numbers.
"""

from __future__ import annotations

import math
import os
from typing import Any

from .role_stats import build_role_stats


def _percentile(sorted_values: list[float], percentile: float) -> float | None:
    """Nearest-rank percentile: deterministic and easy to explain in the UI."""
    if not sorted_values:
        return None
    rank = max(1, math.ceil((percentile / 100.0) * len(sorted_values)))
    return round(sorted_values[min(rank, len(sorted_values)) - 1], 1)


def _usage_numbers(usage: Any) -> tuple[int, int, int, int]:
    """Return (input, output, total, requests) from any provider's usage blob."""
    if not isinstance(usage, dict):
        return 0, 0, 0, 0
    input_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    output_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    total_tokens = int(usage.get("total_tokens") or usage.get("tokensUsedTotal") or input_tokens + output_tokens)
    requests = int(usage.get("requests") or 0)
    return input_tokens, output_tokens, total_tokens, requests


def _price_from_env() -> tuple[float | None, float | None]:
    raw_in = os.environ.get("MELEE_INPUT_PRICE_PER_MTOK", "").strip()
    raw_out = os.environ.get("MELEE_OUTPUT_PRICE_PER_MTOK", "").strip()
    try:
        price_in = float(raw_in) if raw_in else None
        price_out = float(raw_out) if raw_out else None
    except ValueError:
        return None, None
    return price_in, price_out


def build_insights(
    events: list[dict[str, Any]],
    *,
    input_price_per_mtok: float | None = None,
    output_price_per_mtok: float | None = None,
) -> dict[str, Any]:
    """Aggregate turns, latency, tokens, cost and forfeits per player.

    Cost is a number only when both prices are configured; otherwise the API
    returns ``costUsd: None`` and ``costLabel: "n/a"`` so clients never mistake
    an absent price for a free model.
    """
    if input_price_per_mtok is None and output_price_per_mtok is None:
        input_price_per_mtok, output_price_per_mtok = _price_from_env()

    created = next((event for event in events if event.get("type") == "match.created"), None)
    players: list[str] = []
    if created:
        for name in (created.get("payload") or {}).get("players") or []:
            if isinstance(name, str) and name not in players:
                players.append(name)

    buckets: dict[str, dict[str, Any]] = {}

    def bucket(name: str) -> dict[str, Any]:
        if name not in players:
            players.append(name)
        return buckets.setdefault(
            name,
            {
                "latencies": [],
                "applied": 0,
                "forfeits": 0,
                "rejected": 0,
                "inputTokens": 0,
                "outputTokens": 0,
                "totalTokens": 0,
                "requests": 0,
            },
        )

    for event in events:
        kind = event.get("type")
        payload = event.get("payload") or {}
        player = event.get("player")
        if kind == "action.applied" and isinstance(player, str):
            entry = bucket(player)
            entry["applied"] += 1
            action = payload.get("action") or {}
            if action.get("kind") == "forfeit":
                entry["forfeits"] += 1
            elapsed = payload.get("elapsedMs")
            if isinstance(elapsed, (int, float)) and elapsed >= 0:
                entry["latencies"].append(float(elapsed))
            input_tokens, output_tokens, total_tokens, requests = _usage_numbers(payload.get("usage"))
            entry["inputTokens"] += input_tokens
            entry["outputTokens"] += output_tokens
            entry["totalTokens"] += total_tokens
            entry["requests"] += requests
        elif kind == "action.rejected" and isinstance(player, str):
            bucket(player)["rejected"] += 1
        elif kind == "turn.forfeited" and isinstance(player, str):
            bucket(player)["forfeits"] += 1

    priced = input_price_per_mtok is not None and output_price_per_mtok is not None
    rows: list[dict[str, Any]] = []
    total_latency = 0.0
    for name in players:
        entry = buckets.get(name) or bucket(name)
        latencies = sorted(entry["latencies"])
        mean = round(sum(latencies) / len(latencies), 1) if latencies else None
        total_latency += sum(latencies)
        cost: float | None = None
        if priced:
            cost = round(
                (entry["inputTokens"] / 1_000_000) * float(input_price_per_mtok)
                + (entry["outputTokens"] / 1_000_000) * float(output_price_per_mtok),
                6,
            )
        rows.append(
            {
                "player": name,
                "turns": entry["applied"],
                "forfeits": entry["forfeits"],
                "rejected": entry["rejected"],
                "latencyMs": {
                    "p50": _percentile(latencies, 50),
                    "p95": _percentile(latencies, 95),
                    "mean": mean,
                    "samples": len(latencies),
                },
                "tokens": {
                    "input": entry["inputTokens"],
                    "output": entry["outputTokens"],
                    "total": entry["totalTokens"],
                },
                "requests": entry["requests"],
                "costUsd": cost,
                "costLabel": f"${cost:.4f}" if cost is not None else "n/a",
            }
        )

    rows.sort(key=lambda row: -row["tokens"]["total"])
    return {
        "roleStats": build_role_stats(events),
        "players": rows,
        "pricing": {
            "configured": priced,
            "inputPerMTok": input_price_per_mtok if priced else None,
            "outputPerMTok": output_price_per_mtok if priced else None,
            "currency": "USD" if priced else None,
        },
        "totals": {
            "turns": sum(row["turns"] for row in rows),
            "forfeits": sum(row["forfeits"] for row in rows),
            "tokens": sum(row["tokens"]["total"] for row in rows),
            "elapsedMs": round(total_latency, 1),
        },
    }
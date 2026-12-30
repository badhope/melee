"""Experimental bid-based speaking order inspired by Werewolf Arena.

Werewolf Arena (Apache-2.0) asks every eligible player for a numeric bid each
debate turn, keeps the highest bidders, and double-weights top bidders who were
mentioned in the previous dialogue before a random draw. This module mirrors
that rule deterministically with a seeded RNG so it can be evaluated without
changing the default TextArena Secret Mafia turn order or event contract.
"""

from __future__ import annotations

import random
from typing import Any


def _clean_bid(value: Any) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, number)


def choose_speaker(
    players: list[str],
    bids: dict[str, Any],
    *,
    seed: int = 0,
    previous_speaker: str | None = None,
    previous_dialogue: str = "",
) -> dict[str, Any]:
    """Pick the next speaker from bids; highest wins, mentions double tie weight."""
    roster = [str(player) for player in players]
    eligible = [player for player in roster if player != previous_speaker] or roster
    if not eligible:
        return {"speaker": None, "topBid": 0, "tied": [], "weights": {}, "eligible": []}
    clean = {player: _clean_bid(bids.get(player, 0)) for player in eligible}
    top_bid = max(clean.values())
    tied = [player for player in eligible if clean[player] == top_bid]
    dialogue = str(previous_dialogue or "")
    weights = {
        player: 2 if player and player in dialogue else 1
        for player in tied
    }
    total = sum(weights.values())
    rng = random.Random(f"{seed}:speaking-auction")
    pick = rng.randrange(total)
    chosen = tied[0]
    running = 0
    for player in tied:
        running += weights[player]
        if pick < running:
            chosen = player
            break
    return {
        "speaker": chosen,
        "topBid": top_bid,
        "tied": tied,
        "weights": weights,
        "eligible": eligible,
    }


def simulate_round(
    players: list[str],
    bids: dict[str, Any],
    *,
    seed: int = 0,
    previous_speaker: str | None = None,
    previous_dialogue: str = "",
) -> dict[str, Any]:
    """Convenience alias used by experiments/reports."""
    return choose_speaker(
        players,
        bids,
        seed=seed,
        previous_speaker=previous_speaker,
        previous_dialogue=previous_dialogue,
    )

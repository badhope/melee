"""Bargaining · 双人隐藏估值轮流报价引擎（Kaggle "Hide Your Values. Find the Deal." 的紧凑实现）。

规则：
- 4 件物品，双方各自持有由 seed 决定的私密估值（1–9，互不可见）。
- 座位 0 先报价：用 ``[offer 物品...]`` 把列出的物品分给对手，其余归自己；
  物品用 0–3 编号，``[offer]`` 表示四件全归自己。随后对手选择 ``[accept]`` 或 ``[reject]``。
- 接受则按双方真实估值结算：各自获得自己分到物品的估值之和，高者胜，相同判和。
- 拒绝则报价权交给对手；累计 6 次报价仍未成交则双方 0 分判和。

隐藏边界：``observe()`` 只返回自己的估值；公开状态在成交/终局前不泄露任何估值。
"""

from __future__ import annotations

import copy
import hashlib
from itertools import combinations
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result
from .seat_game import SeatGameMixin

ITEMS = 4
MAX_OFFERS = 6


def _values(seed: int, seat: int) -> list[int]:
    out = []
    for i in range(ITEMS):
        digest = hashlib.sha256(f"bargain:{seed}:{seat}:{i}".encode()).digest()
        out.append(1 + digest[0] % 9)
    return out


def _parse_offer(value: str) -> list[int] | None:
    text = str(value or "").strip().strip("[]").strip().replace(",", " ")
    parts = text.split()
    if parts and parts[0] == "offer":
        parts = parts[1:]
    if parts == ["none"] or not parts:
        return []
    try:
        items = [int(x) for x in parts]
    except ValueError:
        return None
    if any(x < 0 or x >= ITEMS for x in items) or len(set(items)) != len(items):
        return None
    return sorted(items)


def _render(state: dict[str, Any], seat: int) -> str:
    values = state["values"][seat]
    lines = ["Bargaining over 4 items (0-3). Your private values: " + ", ".join(f"item{i}={v}" for i, v in enumerate(values))]
    lines.append("Offer format: [offer 0 2] gives those items to the opponent; [offer] gives none. Reply [accept] or [reject].")
    lines.append(f"Offers made: {state['offersMade']}/{MAX_OFFERS}. You are seat {seat}.")
    return "\n".join(lines)


class Bargaining(SeatGameMixin):
    game_id = "bargaining"
    player_range = (2, 2)
    max_turns = 30
    label = "议价 Bargaining"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 2:
            raise ValueError("bargaining 需要两名选手")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "values": [_values(seed, 0), _values(seed, 1)],
            "proposerSeat": 0,
            "responderSeat": 1,
            "currentSeat": 0,
            "phase": "offer",
            "pendingOffer": None,
            "offersMade": 0,
            "payoffs": None,
            "lastMove": None,
            "history": [],
            "turnIndex": 0,
            "finished": False,
            "winner": None,
            "endReason": "",
        }

    def current_player(self, state: dict[str, Any]) -> PlayerId | None:
        if state["finished"]:
            return None
        return state["seats"][state["currentSeat"]]

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        if state["phase"] == "offer":
            moves = ["[offer]"]
            for size in range(1, ITEMS + 1):
                for combo in combinations(range(ITEMS), size):
                    moves.append(f"[offer {' '.join(str(x) for x in combo)}]")
            return moves
        return ["[accept]", "[reject]"]

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        public = self.public_state(state)
        return {
            "you": player,
            "opponent": next(p for p in state["players"] if p != player),
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "yourSeat": seat,
            "yourValues": list(state["values"][seat]),
            "gameState": public["gameState"],
            "history": [dict(item) for item in state["history"]],
            "observations": [_render(state, seat) + f"\nMove {state['turnIndex'] + 1}."],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        reveal = state["finished"]
        gs = {
            "rows": 1,
            "cols": ITEMS,
            "board": [[f"I{i}" for i in range(ITEMS)]],
            "phase": state["phase"],
            "proposerSeat": state["proposerSeat"],
            "responderSeat": state["responderSeat"],
            "pendingOffer": list(state["pendingOffer"]) if state["pendingOffer"] is not None else None,
            "offersMade": state["offersMade"],
            "values": [list(v) for v in state["values"]] if reveal else None,
            "payoffs": list(state["payoffs"]) if state["payoffs"] is not None else None,
            "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
            "moveCount": state["turnIndex"],
        }
        return {
            "gameState": gs,
            "finished": reveal,
            "winner": state["winner"],
            "endReason": state["endReason"],
            "seats": list(state["seats"]),
            "turnIndex": state["turnIndex"],
            "currentPlayer": self.current_player(state),
            "history": [dict(item) for item in state["history"]],
            "phase": "over" if reveal else state["phase"],
        }

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard
        if move.kind == "forfeit":
            return self._forfeit(state, player)
        text = str(move.value or "").strip()
        next_state = copy.deepcopy(state)
        seat = state["currentSeat"]
        if state["phase"] == "offer":
            if not text.startswith("[offer"):
                return MoveResult(legal=False, reason="请用 [offer 物品...] 报价", retryable=True)
            offered = _parse_offer(text)
            if offered is None:
                return MoveResult(legal=False, reason="物品必须是 0–3 的不重复编号", retryable=True)
            next_state["pendingOffer"] = offered
            next_state["phase"] = "respond"
            next_state["currentSeat"] = state["responderSeat"]
            next_state["history"].append({"by": player, "kind": "offer", "value": text, "seat": seat})
            next_state["lastMove"] = {"seat": seat, "action": text, "offer": offered}
            next_state["turnIndex"] += 1
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="action", detail={"action": text, "offer": offered})])
        # respond phase
        if text not in {"[accept]", "[reject]"}:
            return MoveResult(legal=False, reason="请回复 [accept] 或 [reject]", retryable=True)
        offered = state["pendingOffer"] or []
        proposer = state["proposerSeat"]
        responder = state["responderSeat"]
        if text == "[accept]":
            proposer_items = [i for i in range(ITEMS) if i not in offered]
            p_payoff = sum(state["values"][proposer][i] for i in proposer_items)
            r_payoff = sum(state["values"][responder][i] for i in offered)
            next_state["payoffs"] = [0, 0]
            next_state["payoffs"][proposer] = p_payoff
            next_state["payoffs"][responder] = r_payoff
            next_state["history"].append({"by": player, "kind": "accept", "value": "[accept]", "seat": seat, "payoffs": [p_payoff, r_payoff]})
            next_state["finished"] = True
            next_state["lastMove"] = {"seat": seat, "action": "[accept]", "payoffs": [p_payoff, r_payoff]}
            next_state["turnIndex"] += 1
            if p_payoff == r_payoff:
                next_state["winner"] = None
                next_state["endReason"] = f"成交，双方各得 {p_payoff}，判和"
            else:
                ws = proposer if p_payoff > r_payoff else responder
                next_state["winner"] = state["seats"][ws]
                next_state["endReason"] = f"成交，{state['seats'][proposer]} {p_payoff} 对 {state['seats'][responder]} {r_payoff}"
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="action", detail={"action": "[accept]", "payoffs": [p_payoff, r_payoff]})])
        next_state["offersMade"] = state["offersMade"] + 1
        next_state["pendingOffer"] = None
        next_state["history"].append({"by": player, "kind": "reject", "value": "[reject]", "seat": seat})
        next_state["lastMove"] = {"seat": seat, "action": "[reject]"}
        next_state["turnIndex"] += 1
        if next_state["offersMade"] >= MAX_OFFERS:
            next_state["finished"] = True
            next_state["winner"] = None
            next_state["payoffs"] = [0, 0]
            next_state["endReason"] = "六次报价均未成交，判和"
        else:
            next_state["proposerSeat"], next_state["responderSeat"] = responder, proposer
            next_state["currentSeat"] = responder
            next_state["phase"] = "offer"
        return legal_result(self.public_state, next_state, [AppliedEffect(kind="action", detail={"action": "[reject]", "offersMade": next_state["offersMade"]})])

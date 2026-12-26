"""Coup · 3–6 人隐藏身份 bluffing 桌游（标准规则，原生确定性引擎）。

每位玩家开局 2 金币 + 2 张隐藏身份牌（牌库 15 张：Duke / Assassin / Captain /
Ambassador / Contessa 各 3 张）。轮到你时必须执行一个动作：

- 收入 [income]：+1 金币（不可质疑/阻挡）
- 外援 [foreign_aid]：+2 金币（任意其他玩家可声称 Duke 阻挡）
- 政变 [coup 座位]：付 7 金币，目标失去 1 点影响力（不可质疑/阻挡；≥10 金币时必须政变）
- 征税 [tax]：声称 Duke，+3 金币（可被质疑）
- 刺杀 [assassinate 座位]：付 3 金币并声称 Assassin，目标可声称 Contessa 阻挡
- 抢劫 [steal 座位]：声称 Captain，偷目标至多 2 金币；目标可声称 Captain/Ambassador 阻挡
- 交换 [exchange]：声称 Ambassador，抽 2 张后从「原手牌+2 张」中保留与未翻开手牌数相同的牌

质疑：任何其他玩家在响应窗口选择 [challenge]（或 [pass]）。声称者若真有该身份，
质疑者失去 1 点影响力；若没有，声称者失去 1 点影响力且动作/阻挡失败。阻挡也可被质疑。
失去影响力时必须从自己的未翻开牌里选择 [reveal 索引] 翻开；两张都翻开即出局，
最后存活的玩家获胜。

状态完全公开的信息在 public_state；隐藏手牌/牌库只在 observe(自己) 里出现。
apply 不修改旧 state（纯函数），所有随机（洗牌/补牌）只由 seed 与计数器决定。
"""

from __future__ import annotations

import copy
import random
from collections import Counter
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result

ROLES = ("duke", "assassin", "captain", "ambassador", "contessa")
ROLE_COPIES = 3
START_COINS = 2
MAX_PLIES = 400
ROLE_LABELS_ZH = {
    "duke": "公爵",
    "assassin": "刺客",
    "captain": "队长",
    "ambassador": "大使",
    "contessa": "伯爵夫人",
}


def _seat_player(state: dict[str, Any], seat: int) -> str:
    return state["seats"][seat]


def _opponent_names(state: dict[str, Any], player: PlayerId) -> list[str]:
    return [p for p in state["players"] if p != player]


def _active_seats(state: dict[str, Any]) -> list[int]:
    return [seat for seat, alive in enumerate(state["alive"]) if alive]


def _active_others(state: dict[str, Any], seat: int) -> list[int]:
    return [s for s in _active_seats(state) if s != seat]


def _ordered_others(state: dict[str, Any], from_seat: int) -> list[int]:
    """按座位环顺序列出 from_seat 之后的所有存活玩家（不含自己）。"""
    n = len(state["seats"])
    out: list[int] = []
    for offset in range(1, n):
        seat = (from_seat + offset) % n
        if seat != from_seat and state["alive"][seat]:
            out.append(seat)
    return out


def _shuffle(state: dict[str, Any], cards: list[str]) -> list[str]:
    seed = state.get("seed", 0)
    counter = state.get("shuffleCount", 0)
    shuffled = list(cards)
    random.Random(f"{seed}:coup:{counter}").shuffle(shuffled)
    state["shuffleCount"] = counter + 1
    return shuffled


def _draw_cards(state: dict[str, Any], count: int) -> list[str]:
    drawn: list[str] = []
    for _ in range(count):
        if not state["deck"]:
            if state["discard"]:
                state["deck"] = _shuffle(state, state["discard"])
                state["discard"] = []
            else:
                break
        if state["deck"]:
            drawn.append(state["deck"].pop(0))
    return drawn


def _unrevealed(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [card for card in cards if not card["revealed"]]


def _has_unrevealed_role(cards: list[dict[str, Any]], role: str) -> bool:
    return any((not card["revealed"]) and card["role"] == role for card in cards)


def _parse_bracketed(value: str) -> list[str]:
    text = str(value or "").strip().strip("[]").strip().lower()
    return text.split() if text else []


def _legal_actions(state: dict[str, Any], seat: int) -> list[str]:
    if state["phase"] != "action" or state["turnSeat"] != seat:
        return []
    coins = state["coins"][seat]
    targets = _active_others(state, seat)
    out: list[str] = []
    if coins >= 10:
        # 强制政变：10 金币及以上时不能做别的动作。
        return [f"[coup {target}]" for target in targets]
    out.extend(["[income]", "[foreign_aid]", "[tax]", "[exchange]"])
    if coins >= 7:
        out.extend(f"[coup {target}]" for target in targets)
    if coins >= 3:
        out.extend(f"[assassinate {target}]" for target in targets)
    out.extend(f"[steal {target}]" for target in targets)
    return out


def _legal_moves_for_phase(state: dict[str, Any], seat: int) -> list[str]:
    if state["finished"]:
        return []
    phase = state["phase"]
    pending = state["pending"] or {}
    if phase == "action":
        return _legal_actions(state, seat)
    if phase == "challenge":
        responders = pending.get("responders") or []
        if not responders or responders[0] != seat:
            return []
        return ["[pass]", "[challenge]"]
    if phase == "block":
        blockers = pending.get("blockers") or []
        if not blockers or blockers[0] != seat:
            return []
        roles = pending.get("roles") or []
        return ["[pass]"] + [f"[block {role}]" for role in roles]
    if phase == "lose":
        if pending.get("loser") != seat:
            return []
        hand = state["hands"][seat]
        return [f"[reveal {index}]" for index, card in enumerate(hand) if not card["revealed"]]
    if phase == "exchange":
        if pending.get("actor") != seat:
            return []
        pool: list[str] = list(pending.get("pool") or [])
        keep_count = int(pending.get("keepCount") or 0)
        moves: list[str] = []
        if keep_count == 1:
            for role in ROLES:
                if pool.count(role) >= 1:
                    moves.append(f"[keep {role}]")
        else:
            for i, first in enumerate(ROLES):
                for second in ROLES[i:]:
                    need = Counter([first, second])
                    if all(pool.count(role) >= qty for role, qty in need.items()):
                        moves.append(f"[keep {first} {second}]")
        return moves
    return []


def _render_observation(state: dict[str, Any], seat: int) -> str:
    lines: list[str] = []
    lines.append(f"You are seat {seat} ({_seat_player(state, seat)}). Coins: {state['coins'][seat]}; alive: {state['alive'][seat]}.")
    hand = state["hands"][seat]
    hand_text = ", ".join(
        f"{ROLE_LABELS_ZH.get(card['role'], card['role'])} ({card['role']})" + (" [revealed]" if card["revealed"] else "")
        for card in hand
    )
    lines.append("Your hand: " + (hand_text or "(none)"))
    lines.append("Players (public info):")
    for s in range(len(state["seats"])):
        revealed = [c["role"] for c in state["hands"][s] if c["revealed"]]
        hidden = len([c for c in state["hands"][s] if not c["revealed"]])
        lines.append(
            f"  seat {s} {state['seats'][s]}: coins={state['coins'][s]}, alive={state['alive'][s]}, "
            f"revealed={revealed or []}, hiddenCards={hidden}"
        )
    lines.append(f"Phase: {state['phase']}; turnSeat={state['turnSeat']}; deckLeft={len(state['deck'])}")
    pending = state["pending"] or {}
    if pending:
        if pending.get("kind") == "challenge":
            lines.append(
                f"Pending: {pending.get('claimSeat')} claims {pending.get('claimRole')} "
                f"({pending.get('claimContext')}); responder={pending.get('responders', [None])[0]}"
            )
        elif pending.get("kind") == "block":
            action = pending.get("action") or {}
            lines.append(f"Pending: {action.get('kind')} by seat {action.get('actor')} vs seat {action.get('target')}; blockers={pending.get('blockers')}")
        elif pending.get("kind") == "lose":
            lines.append(f"Pending: seat {pending.get('loser')} must reveal one influence card")
        elif pending.get("kind") == "exchange":
            lines.append(f"Pending: seat {pending.get('actor')} may keep {pending.get('keepCount')} of {pending.get('pool')}")
    lines.append("Action formats: [income] [foreign_aid] [tax] [exchange] [coup T] [assassinate T] [steal T]; responses [pass], [challenge], [block ROLE]; [reveal idx]; [keep ROLE ...].")
    return "\n".join(lines)


class Coup:
    game_id = "coup"
    player_range = (3, 6)
    max_turns = MAX_PLIES
    label = "政变 Coup"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        low, high = self.player_range
        if not (low <= len(players) <= high):
            raise ValueError(f"coup 需要 {low}–{high} 名选手，收到 {len(players)}")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        deck = [role for role in ROLES for _ in range(ROLE_COPIES)]
        random.Random(f"{seed}:coup:init").shuffle(deck)
        hands: list[list[dict[str, Any]]] = []
        for _ in seats:
            hands.append(
                [
                    {"role": deck.pop(0), "revealed": False},
                    {"role": deck.pop(0), "revealed": False},
                ]
            )
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "coins": [START_COINS for _ in seats],
            "hands": hands,
            "deck": deck,
            "discard": [],
            "alive": [True for _ in seats],
            "turnSeat": 0,
            "phase": "action",
            "pending": None,
            "lastAction": None,
            "lastEvent": {"kind": "start"},
            "history": [],
            "turnIndex": 0,
            "shuffleCount": 0,
            "finished": False,
            "winner": None,
            "winnerSeat": None,
            "endReason": "",
        }

    # ---- 查询 ----

    def _pending_seat(self, state: dict[str, Any]) -> int | None:
        phase = state["phase"]
        pending = state["pending"] or {}
        if phase == "action":
            return state["turnSeat"]
        if phase == "challenge":
            responders = pending.get("responders") or []
            return responders[0] if responders else None
        if phase == "block":
            blockers = pending.get("blockers") or []
            return blockers[0] if blockers else None
        if phase == "lose":
            return pending.get("loser")
        if phase == "exchange":
            return pending.get("actor")
        return None

    def current_player(self, state: dict[str, Any]) -> PlayerId | None:
        if state["finished"]:
            return None
        seat = self._pending_seat(state)
        if seat is None or not (0 <= seat < len(state["seats"])):
            return None
        return _seat_player(state, seat)

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player not in state["players"]:
            return []
        seat = state["seats"].index(player)
        if self.current_player(state) != player:
            return []
        return _legal_moves_for_phase(state, seat)

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        return {
            "you": player,
            "opponent": _opponent_names(state, player),
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "history": [dict(item) for item in state["history"][-12:]],
            "yourSeat": seat,
            "phase": state["phase"],
            "yourCoins": state["coins"][seat],
            "yourHand": [
                {"role": card["role"], "revealed": card["revealed"]} for card in state["hands"][seat]
            ],
            "public": self.public_state(state)["gameState"],
            "pending": copy.deepcopy(state["pending"]),
            "observations": [_render_observation(state, seat)],
        }

    def thought_visibility(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any] | None:
        # 推理必然提到自己的隐藏身份牌，不能公开广播。
        return {"players": [player]}

    # ---- 公开状态 ----

    def _public_pending(self, state: dict[str, Any]) -> dict[str, Any] | None:
        pending = state["pending"]
        if not pending:
            return None
        kind = pending.get("kind")
        if kind == "challenge":
            responders = pending.get("responders") or []
            action = pending.get("action") or {}
            return {
                "kind": "challenge",
                "claimSeat": pending.get("claimSeat"),
                "claimRole": pending.get("claimRole"),
                "claimContext": pending.get("claimContext"),
                "responderSeat": responders[0] if responders else None,
                "actorSeat": action.get("actor"),
                "actionKind": action.get("kind"),
                "targetSeat": action.get("target"),
                "blockerSeat": (pending.get("block") or {}).get("blocker"),
            }
        if kind == "block":
            action = pending.get("action") or {}
            blockers = pending.get("blockers") or []
            return {
                "kind": "block",
                "actionKind": action.get("kind"),
                "actorSeat": action.get("actor"),
                "targetSeat": action.get("target"),
                "responderSeat": blockers[0] if blockers else None,
                "roles": list(pending.get("roles") or []),
            }
        if kind == "lose":
            return {"kind": "lose", "loserSeat": pending.get("loser")}
        if kind == "exchange":
            return {"kind": "exchange", "actorSeat": pending.get("actor"), "keepCount": pending.get("keepCount")}
        return {"kind": str(kind)}

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        revealed_done = bool(state["finished"])
        hands_public: list[list[dict[str, Any]]] = []
        for hand in state["hands"]:
            row = []
            for card in hand:
                visible = bool(card["revealed"]) or revealed_done
                row.append({"role": card["role"] if visible else None, "revealed": bool(card["revealed"])})
            hands_public.append(row)
        gs = {
            "playerCount": len(state["seats"]),
            "coins": list(state["coins"]),
            "hands": hands_public,
            "alive": list(state["alive"]),
            "deckCount": len(state["deck"]),
            "phase": state["phase"],
            "turnSeat": state["turnSeat"],
            "pending": self._public_pending(state),
            "lastAction": copy.deepcopy(state["lastAction"]),
            "lastEvent": copy.deepcopy(state["lastEvent"]),
            "revealedCounts": {
                role: sum(1 for hand in state["hands"] for card in hand if card["revealed"] and card["role"] == role)
                for role in ROLES
            },
        }
        return {
            "gameState": gs,
            "seats": list(state["seats"]),
            "players": list(state["players"]),
            "currentPlayer": self.current_player(state),
            "turnSeat": state["turnSeat"],
            "phase": state["phase"],
            "finished": state["finished"],
            "winner": state["winner"],
            "endReason": state["endReason"],
            "turnIndex": state["turnIndex"],
            "history": [dict(item) for item in state["history"]],
        }

    # ---- 结束 / 换手 ----

    def _finish_if_one_alive(self, state: dict[str, Any]) -> bool:
        alive = _active_seats(state)
        if len(alive) == 1:
            seat = alive[0]
            state["finished"] = True
            state["phase"] = "over"
            state["pending"] = None
            state["winnerSeat"] = seat
            state["winner"] = _seat_player(state, seat)
            state["endReason"] = "最后存活的玩家"
            return True
        if len(alive) == 0:
            state["finished"] = True
            state["phase"] = "over"
            state["pending"] = None
            state["winner"] = None
            state["winnerSeat"] = None
            state["endReason"] = "所有玩家出局，判和"
            return True
        return False

    def _end_turn(self, state: dict[str, Any]) -> None:
        if self._finish_if_one_alive(state):
            return
        if state["turnIndex"] >= MAX_PLIES:
            # 极端兜底：按存活影响力（未翻开牌数）与金币判胜。
            alive = _active_seats(state)
            best = max(
                alive,
                key=lambda s: (len(_unrevealed(state["hands"][s])), state["coins"][s], -s),
            )
            state["finished"] = True
            state["phase"] = "over"
            state["pending"] = None
            state["winnerSeat"] = best
            state["winner"] = _seat_player(state, best)
            state["endReason"] = "达到手数上限，按影响力与金币判定"
            return
        n = len(state["seats"])
        for offset in range(1, n + 1):
            nxt = (state["turnSeat"] + offset) % n
            if state["alive"][nxt]:
                state["turnSeat"] = nxt
                break
        state["phase"] = "action"
        state["pending"] = None

    def _begin_lose(self, state: dict[str, Any], loser: int, continuation: dict[str, Any]) -> None:
        state["phase"] = "lose"
        state["pending"] = {"kind": "lose", "loser": loser, "continuation": continuation}

    def _open_block(
        self, state: dict[str, Any], action: dict[str, Any], blockers: list[int], roles: list[str]
    ) -> None:
        state["phase"] = "block"
        state["pending"] = {
            "kind": "block",
            "action": copy.deepcopy(action),
            "blockers": list(blockers),
            "roles": list(roles),
        }

    def _open_challenge(
        self,
        state: dict[str, Any],
        action: dict[str, Any],
        claim_seat: int,
        claim_role: str,
        claim_context: str,
        block: dict[str, Any] | None = None,
    ) -> None:
        state["phase"] = "challenge"
        state["pending"] = {
            "kind": "challenge",
            "action": copy.deepcopy(action),
            "claimSeat": claim_seat,
            "claimRole": claim_role,
            "claimContext": claim_context,
            "block": copy.deepcopy(block) if block else None,
            "responders": _ordered_others(state, claim_seat),
        }

    # ---- 动作结算 ----

    def _action_succeeds(self, state: dict[str, Any], action: dict[str, Any]) -> None:
        kind = action["kind"]
        actor = int(action["actor"])
        target = action.get("target")
        if kind == "income":
            state["coins"][actor] += 1
            self._end_turn(state)
        elif kind == "foreign_aid":
            state["coins"][actor] += 2
            self._end_turn(state)
        elif kind == "tax":
            state["coins"][actor] += 3
            self._end_turn(state)
        elif kind == "coup":
            self._begin_lose(state, int(target), {"then": "end_turn"})
        elif kind == "assassinate":
            if target is not None and state["alive"][int(target)]:
                self._begin_lose(state, int(target), {"then": "end_turn"})
            else:
                self._end_turn(state)
        elif kind == "steal":
            if target is not None and state["alive"][int(target)]:
                amount = min(2, state["coins"][int(target)])
                state["coins"][actor] += amount
                state["coins"][int(target)] -= amount
            self._end_turn(state)
        elif kind == "exchange":
            drawn = _draw_cards(state, 2)
            hidden = _unrevealed(state["hands"][actor])
            pool = [card["role"] for card in hidden] + drawn
            state["phase"] = "exchange"
            state["pending"] = {
                "kind": "exchange",
                "actor": actor,
                "pool": pool,
                "keepCount": len(hidden),
            }
        else:
            self._end_turn(state)

    def _claim_succeeds(self, state: dict[str, Any], action: dict[str, Any], claim_context: str, block: dict[str, Any] | None) -> None:
        if claim_context == "block":
            # 阻挡成立：动作失败，直接结束回合（刺杀已付的 3 金币不退）。
            self._end_turn(state)
        else:
            kind = action["kind"]
            if kind in {"assassinate", "steal"}:
                target = int(action["target"])
                roles = ["contessa"] if kind == "assassinate" else ["captain", "ambassador"]
                if state["alive"][target]:
                    self._open_block(state, action, [target], roles)
                else:
                    self._end_turn(state)
            else:
                self._action_succeeds(state, action)

    def _claim_fails(self, state: dict[str, Any], action: dict[str, Any], claim_context: str) -> None:
        if claim_context == "block":
            # 阻挡被证伪：动作继续结算。
            self._action_succeeds(state, action)
        else:
            self._end_turn(state)

    def _continue_after_lose(self, state: dict[str, Any], continuation: dict[str, Any]) -> None:
        then = continuation.get("then")
        if then == "claim_succeeds":
            self._claim_succeeds(
                state, continuation["action"], continuation["claimContext"], continuation.get("block")
            )
        elif then == "claim_fails":
            self._claim_fails(state, continuation["action"], continuation["claimContext"])
        elif then == "end_turn":
            self._end_turn(state)
        else:
            self._end_turn(state)

    def _begin_action(self, state: dict[str, Any], seat: int, kind: str, target: int | None) -> None:
        claim_role = {
            "tax": "duke",
            "assassinate": "assassin",
            "steal": "captain",
            "exchange": "ambassador",
        }.get(kind)
        action: dict[str, Any] = {
            "kind": kind,
            "actor": seat,
            "target": target,
            "claim": claim_role,
        }
        if kind == "coup":
            state["coins"][seat] -= 7
        elif kind == "assassinate":
            state["coins"][seat] -= 3
        state["lastAction"] = {
            "kind": kind,
            "seat": seat,
            "target": target,
            "claim": claim_role,
        }
        state["lastEvent"] = {"kind": "action", "seat": seat, "action": kind, "target": target, "claim": claim_role}
        state["pending"] = {"kind": "action", "action": action}

        if kind == "income":
            self._action_succeeds(state, action)
            return
        if kind == "coup":
            target_seat = int(target)
            if state["alive"][target_seat]:
                self._begin_lose(state, target_seat, {"then": "end_turn"})
            else:
                self._end_turn(state)
            return
        if kind == "foreign_aid":
            blockers = _ordered_others(state, seat)
            self._open_block(state, action, blockers, ["duke"])
            return
        if claim_role:
            self._open_challenge(state, action, seat, claim_role, "action", None)
        else:
            self._end_turn(state)

    def _replace_proven_card(self, state: dict[str, Any], seat: int, role: str) -> None:
        hand = state["hands"][seat]
        index = next((i for i, card in enumerate(hand) if (not card["revealed"]) and card["role"] == role), None)
        if index is None:
            return
        proof_role = hand[index]["role"]
        replacement = _draw_cards(state, 1)
        if replacement:
            hand[index] = {"role": replacement[0], "revealed": False}
            state["deck"].append(proof_role)
        # 牌库无牌可补时保持原牌，不泄露也不丢牌。

    # ---- 动作入口 ----

    def _forfeit(self, state: dict[str, Any], player: PlayerId) -> MoveResult:
        next_state = copy.deepcopy(state)
        seat = self._seat_of(state, player)
        for card in next_state["hands"][seat]:
            if not card["revealed"]:
                card["revealed"] = True
                next_state["discard"].append(card["role"])
        next_state["alive"][seat] = False
        next_state["lastEvent"] = {"kind": "forfeit", "seat": seat}
        if not self._finish_if_one_alive(next_state):
            next_state["pending"] = None
            next_state["phase"] = "action"
            nxt = self._pending_next_alive(next_state, seat)
            next_state["turnSeat"] = nxt if nxt is not None else seat
        return legal_result(
            self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})]
        )

    def _pending_next_alive(self, state: dict[str, Any], from_seat: int) -> int | None:
        n = len(state["seats"])
        for offset in range(1, n + 1):
            seat = (from_seat + offset) % n
            if state["alive"][seat]:
                return seat
        return None

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard
        if move.kind == "forfeit":
            return self._forfeit(state, player)

        seat = self._seat_of(state, player)
        parts = _parse_bracketed(move.value)
        if not parts:
            return MoveResult(legal=False, reason="空动作", retryable=True)
        canonical = "[" + " ".join(parts) + "]"
        legal = set(_legal_moves_for_phase(state, seat))
        if canonical not in legal:
            return MoveResult(legal=False, reason="不是当前阶段允许的动作，请从合法列表里选择", retryable=True)

        next_state = copy.deepcopy(state)
        phase = state["phase"]
        pending = state["pending"] or {}

        if phase == "action":
            kind = parts[0]
            target: int | None = None
            if len(parts) == 2:
                try:
                    target = int(parts[1])
                except ValueError:
                    return MoveResult(legal=False, reason="目标座位号不合法", retryable=True)
            self._begin_action(next_state, seat, kind, target)
        elif phase == "challenge":
            if parts[0] == "pass":
                responders = list(pending.get("responders") or [])
                responders = responders[1:]
                if responders:
                    next_state["pending"]["responders"] = responders
                    next_state["lastEvent"] = {"kind": "pass", "seat": seat, "context": "challenge"}
                else:
                    action = pending["action"]
                    claim_context = pending["claimContext"]
                    block = pending.get("block")
                    next_state["pending"] = None
                    self._claim_succeeds(next_state, action, claim_context, block)
            else:  # challenge
                action = pending["action"]
                claim_seat = int(pending["claimSeat"])
                claim_role = pending["claimRole"]
                claim_context = pending["claimContext"]
                block = pending.get("block")
                next_state["lastEvent"] = {"kind": "challenge", "seat": seat, "claimSeat": claim_seat, "role": claim_role}
                if _has_unrevealed_role(state["hands"][claim_seat], claim_role):
                    self._replace_proven_card(next_state, claim_seat, claim_role)
                    continuation = {
                        "then": "claim_succeeds",
                        "action": action,
                        "claimContext": claim_context,
                        "block": block,
                    }
                    self._begin_lose(next_state, seat, continuation)
                else:
                    continuation = {
                        "then": "claim_fails",
                        "action": action,
                        "claimContext": claim_context,
                    }
                    self._begin_lose(next_state, claim_seat, continuation)
        elif phase == "block":
            action = pending["action"]
            if parts[0] == "pass":
                blockers = list(pending.get("blockers") or [])[1:]
                if blockers:
                    next_state["pending"]["blockers"] = blockers
                    next_state["lastEvent"] = {"kind": "pass", "seat": seat, "context": "block"}
                else:
                    next_state["pending"] = None
                    next_state["lastEvent"] = {"kind": "block_skipped", "seat": seat}
                    self._end_turn(next_state)
            else:  # block <role>
                blocker_role = parts[1] if len(parts) > 1 else ""
                block = {"blocker": seat, "role": blocker_role, "action": action}
                next_state["lastEvent"] = {"kind": "block", "seat": seat, "role": blocker_role}
                self._open_challenge(next_state, action, seat, blocker_role, "block", block)
        elif phase == "lose":
            loser = int(pending["loser"])
            hand = next_state["hands"][loser]
            try:
                index = int(parts[1])
            except (IndexError, ValueError):
                return MoveResult(legal=False, reason="请选择 [reveal 索引]", retryable=True)
            if not (0 <= index < len(hand)) or hand[index]["revealed"]:
                return MoveResult(legal=False, reason="这张牌已经翻开或不存在", retryable=True)
            hand[index]["revealed"] = True
            next_state["discard"].append(hand[index]["role"])
            next_state["lastEvent"] = {"kind": "reveal", "seat": loser, "role": hand[index]["role"]}
            if not _unrevealed(hand):
                next_state["alive"][loser] = False
            continuation = pending.get("continuation") or {"then": "end_turn"}
            next_state["pending"] = None
            if not self._finish_if_one_alive(next_state):
                self._continue_after_lose(next_state, continuation)
        elif phase == "exchange":
            actor = int(pending["actor"])
            pool = list(pending.get("pool") or [])
            keep_count = int(pending.get("keepCount") or 0)
            kept = parts[1:]
            if len(kept) != keep_count:
                return MoveResult(legal=False, reason="保留牌数不对", retryable=True)
            need = Counter(kept)
            if any(pool.count(role) < qty for role, qty in need.items()):
                return MoveResult(legal=False, reason="只能从抽到的牌池里保留", retryable=True)
            remaining = list(pool)
            for role in kept:
                remaining.remove(role)
            hand = next_state["hands"][actor]
            revealed_cards = [card for card in hand if card["revealed"]]
            hidden_new = [{"role": role, "revealed": False} for role in kept]
            next_state["hands"][actor] = revealed_cards + hidden_new
            next_state["deck"].extend(remaining)
            next_state["lastEvent"] = {"kind": "exchange", "seat": actor, "kept": kept}
            next_state["pending"] = None
            self._end_turn(next_state)
        else:
            return MoveResult(legal=False, reason="当前阶段不可行动", retryable=True)

        next_state["turnIndex"] += 1
        next_state["history"].append({"by": player, "kind": "move", "value": canonical, "seat": seat})
        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="action", detail={"action": canonical, "phase": next_state["phase"]})],
        )

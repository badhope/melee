"""Diplomacy · 2–4 人同时落子博弈引擎（紧凑 12 领地地图）。

规则：
- 固定 12 领地地图（A–L）与 10 个补给中心；2–4 名选手按 seed 排座，每人开局
  2 座补给中心 + 2 支军队（A/B、D/E、G/H、J/K 四组本土）。
- 每轮为同时指令阶段：系统按座位顺序逐支军队收集指令（``[hold A]`` /
  ``[move A C]`` / ``[support A C]``，A 必须是当前军队所在地，C 为相邻领地）。
  所有军队指令收齐后一次性结算：支援被攻击则失效；同目标多支军队按
  兵力（1 + 有效支援）比较，唯一最高且大于守军（1）才占领，否则对撞弹回。
- 军队进入敌方领地即占领该领地；补给中心数过半（≥6）立即获胜，10 轮后
  补给中心最多者胜，并列判和。

隐藏边界：``observe()`` 只显示自己的待结算指令与公开历史，不泄露对手本轮
已提交指令；结算后的战报与归属进入公开状态。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, legal_result

TERRITORIES = ("A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L")
ADJ: dict[str, tuple[str, ...]] = {
    "A": ("B", "C", "D"),
    "B": ("A", "C", "E"),
    "C": ("A", "B", "D", "F"),
    "D": ("A", "C", "G"),
    "E": ("B", "F", "H"),
    "F": ("C", "E", "G", "I"),
    "G": ("D", "F", "J"),
    "H": ("E", "I", "K"),
    "I": ("F", "H", "J", "L"),
    "J": ("G", "I", "K"),
    "K": ("H", "J", "L"),
    "L": ("I", "K"),
}
HOMES = (("A", "B"), ("D", "E"), ("G", "H"), ("J", "K"))
CENTERS = frozenset({"A", "B", "C", "D", "E", "G", "H", "J", "K", "L"})
MAX_ROUNDS = 10


def _row_of(territory: str) -> tuple[int, int]:
    idx = TERRITORIES.index(territory)
    return idx // 6, idx % 6


def _board(owners: dict[str, int | None], units: dict[str, int]) -> list[list[str]]:
    board = [["" for _ in range(6)] for _ in range(2)]
    for territory in TERRITORIES:
        r, c = _row_of(territory)
        owner = owners.get(territory)
        unit = units.get(territory)
        if unit is not None:
            board[r][c] = f"{'ABCD'[unit]}{territory}"
        elif owner is not None:
            board[r][c] = f"{'abcd'[owner]}{territory}"
    return board


def _render(state: dict[str, Any], seat: int) -> str:
    lines = ["Diplomacy compact map: territories A-L with adjacency: " + "; ".join(f"{t}->{','.join(ADJ[t])}" for t in TERRITORIES)]
    lines.append("Supply centers: " + ", ".join(sorted(CENTERS)))
    lines.append(f"You are seat {seat} ({state['seats'][seat]}). Order format: [hold T] [move T D] [support T D].")
    return "\n".join(lines)


class Diplomacy:
    game_id = "diplomacy"
    player_range = (2, 4)
    max_turns = 320
    label = "外交 Diplomacy"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if not (2 <= len(players) <= 4):
            raise ValueError("diplomacy 需要 2–4 名选手")
        n = len(players)
        seats = [players[(seed + index) % len(players)] for index in range(n)]
        owners: dict[str, int | None] = {t: None for t in TERRITORIES}
        units: dict[str, int] = {}
        for seat in range(n):
            for territory in HOMES[seat]:
                owners[territory] = seat
                units[territory] = seat
        # 中立补给中心 C/L 属于公共无主；其余未用中心也保留为无主。
        tasks = [[units[t], t] for t in sorted(units)]
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "owners": owners,
            "units": units,
            "orders": {},
            "round": 1,
            "tasks": tasks,
            "taskIndex": 0,
            "history": [],
            "battles": [],
            "turnIndex": 0,
            "finished": False,
            "winner": None,
            "winnerSeat": None,
            "endReason": "",
            "lastMove": None,
        }

    def current_player(self, state: dict[str, Any]) -> PlayerId | None:
        if state["finished"]:
            return None
        tasks = state["tasks"]
        if state["taskIndex"] >= len(tasks):
            return None
        return state["seats"][tasks[state["taskIndex"]][0]]

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        index = state["taskIndex"]
        seat, territory = state["tasks"][index]
        moves = [f"[hold {territory}]"]
        for dest in ADJ[territory]:
            moves.append(f"[move {territory} {dest}]")
            moves.append(f"[support {territory} {dest}]")
        return moves

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        public = self.public_state(state)
        own_pending = {
            t: dict(order) for t, order in state["orders"].items() if order["seat"] == seat
        }
        return {
            "you": player,
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "yourSeat": seat,
            "gameState": public["gameState"],
            "ownOrders": own_pending,
            "history": [dict(item) for item in state["history"]],
            "observations": [_render(state, seat) + f"\nRound {state['round']}, order {state['taskIndex'] + 1}/{len(state['tasks'])}."],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        centers = [0, 0, 0, 0]
        unit_counts = [0, 0, 0, 0]
        for territory, owner in state["owners"].items():
            if owner is not None and territory in CENTERS:
                centers[owner] += 1
        for owner in state["units"].values():
            unit_counts[owner] += 1
        gs = {
            "rows": 2,
            "cols": 6,
            "board": _board(state["owners"], state["units"]),
            "territories": {t: {"owner": state["owners"][t], "unit": state["units"].get(t)} for t in TERRITORIES},
            "centers": centers[: len(state["seats"])],
            "units": unit_counts[: len(state["seats"])],
            "round": state["round"],
            "ordersSubmitted": len(state["orders"]),
            "ordersTotal": len(state["tasks"]),
            "battles": copy.deepcopy(state["battles"]),
            "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
            "moveCount": state["turnIndex"],
        }
        return {
            "gameState": gs,
            "finished": state["finished"],
            "winner": state["winner"],
            "endReason": state["endReason"],
            "seats": list(state["seats"]),
            "turnIndex": state["turnIndex"],
            "currentPlayer": self.current_player(state),
            "history": [dict(item) for item in state["history"]],
            "phase": "over" if state["finished"] else "orders",
        }

    def _finish(self, state: dict[str, Any], winner_seat: int | None, reason: str) -> None:
        state["finished"] = True
        state["winnerSeat"] = winner_seat
        state["winner"] = state["seats"][winner_seat] if winner_seat is not None else None
        state["endReason"] = reason

    def _resolve(self, state: dict[str, Any]) -> None:
        n = len(state["seats"])
        orders = state["orders"]
        units = state["units"]
        # 支援是否被攻击：有敌军向支援者所在地移动即被切断。
        attacked = set()
        for order in orders.values():
            if order["type"] == "move":
                attacked.add(order["dst"])
        # 按目标收集移动。
        moves_by_dst: dict[str, list[tuple[str, int, int]]] = {}
        staying: dict[str, int] = {}
        for territory, order in orders.items():
            seat = order["seat"]
            if order["type"] == "move":
                strength = 1 + sum(
                    1 for t, o in orders.items()
                    if o["type"] == "support" and o["dst"] == order["dst"] and o["seat"] == seat and t not in attacked
                )
                moves_by_dst.setdefault(order["dst"], []).append((territory, seat, strength))
            else:
                staying[territory] = seat
        successful: dict[str, tuple[str, int]] = {}
        battles = []
        for dst, movers in moves_by_dst.items():
            top = max(m[2] for m in movers)
            winners = [m for m in movers if m[2] == top]
            defender = staying.get(dst)
            if len(winners) != 1:
                battles.append({"dst": dst, "result": "bounce", "movers": [list(m) for m in movers]})
                continue
            src, seat, strength = winners[0]
            # 守军若原地不动，需要严格大于 1 才能击退；若守军自己也移动走了则不占地。
            defender_stays = defender is not None
            need = 2 if defender_stays else 1
            if strength >= need:
                successful[dst] = (src, seat)
                if defender_stays and defender != seat:
                    battles.append({"dst": dst, "result": f"dislodged seat {defender}", "winner": seat})
                else:
                    battles.append({"dst": dst, "result": "captured", "winner": seat})
            else:
                battles.append({"dst": dst, "result": "repelled", "winner": defender})

        new_units = dict(staying)
        for src, seat in units.items():
            if src not in staying:
                new_units.setdefault(src, seat)
        # 成功移动者离开原地、进入目标；被击退的原地不动。
        new_units = {}
        for territory, seat in units.items():
            order = orders.get(territory)
            if order and order["type"] == "move":
                dst = order["dst"]
                if successful.get(dst) and successful[dst][0] == territory:
                    new_units[dst] = seat
                else:
                    new_units[territory] = seat
            else:
                new_units[territory] = seat
        # 被击退的守军：目标被占且守军留在原地 → 被消灭。
        for dst, (_src, seat) in successful.items():
            if dst in staying and staying[dst] != seat:
                new_units.pop(dst, None)
                new_units[dst] = seat
        # 目标格只能有一支军队；以成功占领者为准。
        for dst, (_src, seat) in successful.items():
            new_units[dst] = seat
        owners = dict(state["owners"])
        for dst, seat in new_units.items():
            owners[dst] = seat
        state["units"] = new_units
        state["owners"] = owners
        state["battles"] = battles
        resolved = [
            {"seat": o["seat"], "by": state["seats"][o["seat"]], "order": f"[{o['type']} {t}{(' ' + o['dst']) if o.get('dst') else ''}]"}
            for t, o in sorted(orders.items())
        ]
        state["history"].append({"round": state["round"], "orders": resolved, "battles": battles})
        state["orders"] = {}
        centers = [0] * n
        for t, owner in owners.items():
            if owner is not None and t in CENTERS:
                centers[owner] += 1
        if max(centers) >= 6:
            ws = centers.index(max(centers))
            self._finish(state, ws, f"控制 {centers[ws]} 个补给中心（过半）")
            return
        units_alive = [sum(1 for owner in new_units.values() if owner == s) for s in range(n)]
        if sum(1 for c in units_alive if c > 0) == 1:
            ws = next(s for s, c in enumerate(units_alive) if c > 0)
            self._finish(state, ws, "对手已无军队")
            return
        if state["round"] >= MAX_ROUNDS:
            best = max(centers)
            leaders = [s for s, c in enumerate(centers) if c == best]
            if len(leaders) == 1:
                self._finish(state, leaders[0], f"{MAX_ROUNDS} 轮后补给中心最多（{best}）")
            else:
                self._finish(state, None, f"{MAX_ROUNDS} 轮后补给中心并列（{best}）")
            return
        state["round"] += 1
        state["tasks"] = [[new_units[t], t] for t in sorted(new_units)]
        state["taskIndex"] = 0

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        if state["finished"]:
            return MoveResult(legal=False, reason="对局已结束", retryable=False)
        if player != self.current_player(state):
            return MoveResult(legal=False, reason=f"现在轮到 {self.current_player(state)}", retryable=False)
        seat = self._seat_of(state, player)
        if move.kind == "forfeit":
            next_state = copy.deepcopy(state)
            self._finish(next_state, (seat + 1) % len(state["seats"]), "弃权")
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})])
        task_seat, territory = state["tasks"][state["taskIndex"]]
        parts = str(move.value or "").strip().strip("[]").strip().replace(",", " ").split()
        if len(parts) < 2 or parts[0] not in {"hold", "move", "support"}:
            return MoveResult(legal=False, reason="指令格式：[hold T] / [move T D] / [support T D]", retryable=True)
        op = parts[0]
        if parts[1] != territory:
            return MoveResult(legal=False, reason=f"当前需要给 {territory} 的军队下指令", retryable=True)
        if op == "hold" and len(parts) == 2:
            order = {"type": "hold", "seat": task_seat, "src": territory, "dst": None}
            action = f"[hold {territory}]"
        elif op in {"move", "support"} and len(parts) == 3 and parts[2] in ADJ[territory]:
            order = {"type": op, "seat": task_seat, "src": territory, "dst": parts[2]}
            action = f"[{op} {territory} {parts[2]}]"
        else:
            return MoveResult(legal=False, reason="目标必须是相邻领地", retryable=True)
        next_state = copy.deepcopy(state)
        next_state["orders"][territory] = order
        next_state["taskIndex"] += 1
        next_state["turnIndex"] += 1
        next_state["lastMove"] = {"seat": task_seat, "action": action, "round": next_state["round"]}
        resolved_now = next_state["taskIndex"] >= len(next_state["tasks"])
        if resolved_now:
            self._resolve(next_state)
        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="action", detail={"action": action, "resolved": resolved_now, "seat": task_seat})],
        )

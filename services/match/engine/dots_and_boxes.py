"""点格棋（Dots and Boxes）· 双人确定性引擎。

规则（4×4 格默认，来自 Kaggle Game Arena / 经典组合博弈）：
- 点阵为 5×5，每两名相邻点之间有一条未画的边（横 20 + 竖 20 = 40 条）。
- 双方轮流画一条未画的边；如果一手补完了 1 或 2 个格子，画线者立即得分，
  并且**继续走下一手**（extra turn）。
- 所有边画完后，围成格子多者获胜；相同为平局。

动作格式：``[H r c]``（横边，(r,c)-(r,c+1)）或 ``[V r c]``（竖边，(r,c)-(r+1,c)）。
状态完全公开，无隐藏信息；apply 不修改旧 state（纯函数）。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result

DEFAULT_SIZE = 4
MAX_SIZE = 5


def _seat_player(state: dict[str, Any], seat: int) -> str:
    return state["seats"][seat]


def _opponent_name(state: dict[str, Any], player: PlayerId) -> str:
    return next((p for p in state["players"] if p != player), player)


def _edge_count(size: int) -> int:
    return 2 * size * (size + 1)


def _parse_move(value: str, size: int) -> tuple[str, int, int] | None:
    text = str(value or "").strip().strip("[]").strip()
    parts = text.split()
    if len(parts) != 3:
        return None
    direction = parts[0].upper()
    try:
        r, c = int(parts[1]), int(parts[2])
    except ValueError:
        return None
    if direction == "H" and 0 <= r <= size and 0 <= c < size:
        return direction, r, c
    if direction == "V" and 0 <= r < size and 0 <= c <= size:
        return direction, r, c
    return None


def _adjacent_boxes(size: int, direction: str, r: int, c: int) -> list[tuple[int, int]]:
    """一条边最多属于两个格子；返回它们在 boxes 里的 (row, col)。"""
    out: list[tuple[int, int]] = []
    if direction == "H":
        if r > 0:
            out.append((r - 1, c))
        if r < size:
            out.append((r, c))
    else:
        if c > 0:
            out.append((r, c - 1))
        if c < size:
            out.append((r, c))
    return out


def _box_complete(gs: dict[str, Any], size: int, row: int, col: int) -> bool:
    return (
        gs["h"][row][col] is not None
        and gs["h"][row + 1][col] is not None
        and gs["v"][row][col] is not None
        and gs["v"][row][col + 1] is not None
    )


def _render_board(gs: dict[str, Any]) -> str:
    """给 LLM / 日志看的纯文本点阵（不依赖语言）。"""
    size = int(gs["size"])
    lines = ["Dots and Boxes board (H=horizontal, V=vertical; . = open, 0/1 = seat):"]
    lines.append("H edges: r0..r" + str(size) + ", c0..c" + str(size - 1))
    for r in range(size + 1):
        lines.append(f"  H{r}: " + " ".join(str(x) if x is not None else "." for x in gs["h"][r]))
    lines.append("V edges: r0..r" + str(size - 1) + ", c0..c" + str(size))
    for r in range(size):
        marks = " ".join(str(x) if x is not None else "." for x in gs["v"][r])
        boxes = " ".join(str(x) if x is not None else "." for x in gs["boxes"][r])
        lines.append(f"  V{r}: {marks}   boxes{r}: {boxes}")
    lines.append(f"Scores: seat0={gs['scores'][0]} seat1={gs['scores'][1]}")
    return "\n".join(lines)


class DotsAndBoxes:
    game_id = "dots-and-boxes"
    player_range = (2, 2)
    max_turns = 120
    label = "点格棋"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 2:
            raise ValueError("dots-and-boxes 需要两名选手")
        requested = config.get("boardSize", DEFAULT_SIZE)
        try:
            size = int(requested)
        except (TypeError, ValueError):
            size = DEFAULT_SIZE
        if not (2 <= size <= MAX_SIZE):
            size = DEFAULT_SIZE
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "size": size,
            "h": [[None for _ in range(size)] for _ in range(size + 1)],
            "v": [[None for _ in range(size + 1)] for _ in range(size)],
            "boxes": [[None for _ in range(size)] for _ in range(size)],
            "scores": [0, 0],
            "currentSeat": 0,
            "lastEdge": None,
            "lastBoxes": [],
            "moveCount": 0,
            "totalEdges": _edge_count(size),
            "history": [],
            "turnIndex": 0,
            "finished": False,
            "winner": None,
            "winnerSeat": None,
            "endReason": "",
        }

    # ---- 查询 ----

    def current_player(self, state: dict[str, Any]) -> PlayerId | None:
        if state["finished"]:
            return None
        return _seat_player(state, state["currentSeat"])

    def _legal_for_seat(self, state: dict[str, Any], seat: int) -> list[str]:
        if state["finished"]:
            return []
        size = state["size"]
        out: list[str] = []
        for r in range(size + 1):
            for c in range(size):
                if state["h"][r][c] is None:
                    out.append(f"[H {r} {c}]")
        for r in range(size):
            for c in range(size + 1):
                if state["v"][r][c] is None:
                    out.append(f"[V {r} {c}]")
        return out

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        return self._legal_for_seat(state, state["currentSeat"])

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        gs = self.public_state(state)["gameState"]
        return {
            "you": player,
            "opponent": _opponent_name(state, player),
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "history": [dict(item) for item in state["history"]],
            "scores": list(state["scores"]),
            "yourSeat": self._seat_of(state, player),
            "gameState": gs,
            "observations": [_render_board({**gs, "size": state["size"]})],
        }

    # ---- 公开状态 ----

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        gs = {
            "size": state["size"],
            "h": [list(row) for row in state["h"]],
            "v": [list(row) for row in state["v"]],
            "boxes": [list(row) for row in state["boxes"]],
            "scores": list(state["scores"]),
            "lastEdge": dict(state["lastEdge"]) if state["lastEdge"] else None,
            "lastBoxes": [list(item) for item in state["lastBoxes"]],
            "movesLeft": state["totalEdges"] - state["moveCount"],
            "moveCount": state["moveCount"],
            "totalEdges": state["totalEdges"],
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
            "phase": "over" if state["finished"] else "claim",
        }

    # ---- 动作 ----

    def _forfeit(self, state: dict[str, Any], player: PlayerId) -> MoveResult:
        next_state = copy.deepcopy(state)
        seat = self._seat_of(state, player)
        next_state["finished"] = True
        next_state["winnerSeat"] = 1 - seat
        next_state["winner"] = _seat_player(state, 1 - seat)
        next_state["endReason"] = "弃权"
        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="forfeit", detail={"by": player})],
        )

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard
        if move.kind == "forfeit":
            return self._forfeit(state, player)
        parsed = _parse_move(move.value, state["size"])
        if parsed is None:
            return MoveResult(legal=False, reason="动作格式应为 [H r c] 或 [V r c]", retryable=True)
        direction, r, c = parsed
        if direction == "H" and state["h"][r][c] is not None:
            return MoveResult(legal=False, reason="这条横边已经画过了", retryable=True)
        if direction == "V" and state["v"][r][c] is not None:
            return MoveResult(legal=False, reason="这条竖边已经画过了", retryable=True)

        next_state = copy.deepcopy(state)
        seat = state["currentSeat"]
        size = state["size"]
        if direction == "H":
            next_state["h"][r][c] = seat
        else:
            next_state["v"][r][c] = seat

        boxed: list[list[int]] = []
        for row, col in _adjacent_boxes(size, direction, r, c):
            if next_state["boxes"][row][col] is None and _box_complete(next_state, size, row, col):
                next_state["boxes"][row][col] = seat
                next_state["scores"][seat] += 1
                boxed.append([row, col])

        next_state["moveCount"] += 1
        next_state["lastEdge"] = {"dir": direction, "r": r, "c": c, "seat": seat}
        next_state["lastBoxes"] = boxed
        next_state["turnIndex"] += 1
        next_state["history"].append(
            {
                "by": player,
                "kind": "move",
                "value": f"[{direction} {r} {c}]",
                "seat": seat,
                "boxes": len(boxed),
            }
        )

        # 补完格子的人继续走；否则换人。
        if boxed:
            pass
        else:
            next_state["currentSeat"] = 1 - seat

        if next_state["moveCount"] >= next_state["totalEdges"]:
            next_state["finished"] = True
            scores = next_state["scores"]
            if scores[0] == scores[1]:
                next_state["winner"] = None
                next_state["winnerSeat"] = None
                next_state["endReason"] = f"所有边画完，{scores[0]}–{scores[1]} 平局"
            else:
                winner_seat = 0 if scores[0] > scores[1] else 1
                next_state["winnerSeat"] = winner_seat
                next_state["winner"] = _seat_player(state, winner_seat)
                next_state["endReason"] = f"格子数 {scores[0]}–{scores[1]}"

        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="action", detail={"action": f"[{direction} {r} {c}]", "boxes": len(boxed)})],
        )

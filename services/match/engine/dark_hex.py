"""Dark Hex · 7×7 不完全信息连接棋（Kaggle Game Arena 的同机制紧凑实现）。

规则：
- 7×7 六边形拓扑（轴向坐标的 6 邻接）；座位 0 执 X，目标是连通上下两边；
  座位 1 执 O，目标是连通左右两边。
- 每手尝试在 ``[r c]`` 落子；双方都看不见对方棋子。
- 若目标格已被对方占据，本次尝试被挡下（探明该格有子）并交出回合；
  若该格是自己的棋子则非法；否则落子成功。
- 棋盘落满仍无人连通则按双方棋子数定胜负（相等判和）；达到上限同样结算。

隐藏边界：``observe()`` 只展示己方棋子、己方探明过的格子与自己/被挡的历史；
``public_state`` 在终局前用 ``?`` 遮住所有未公开的棋子，终局才摊牌。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result

ROWS = 7
COLS = 7
MAX_PLIES = ROWS * COLS + 20
_NEIGHBORS = ((1, 0), (-1, 0), (0, 1), (0, -1), (-1, 1), (1, -1))


def _mark(seat: int) -> str:
    return "X" if seat == 0 else "O"


def _parse_point(value: str) -> tuple[int, int] | None:
    text = str(value or "").strip().strip("[]").strip().replace(",", " ")
    parts = text.split()
    if len(parts) != 2:
        return None
    try:
        r, c = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if not (0 <= r < ROWS and 0 <= c < COLS):
        return None
    return r, c


def _occupied(state: dict[str, Any]) -> dict[tuple[int, int], int]:
    cells: dict[tuple[int, int], int] = {}
    for seat in (0, 1):
        for r, c in state["stones"][seat]:
            cells[(int(r), int(c))] = seat
    return cells


def _connected(state: dict[str, Any], seat: int) -> bool:
    own = {(int(r), int(c)) for r, c in state["stones"][seat]}
    starts = [(r, c) for r, c in own if (r == 0 if seat == 0 else c == 0)]
    goal = (lambda r, _c: r == ROWS - 1) if seat == 0 else (lambda _r, c: c == COLS - 1)
    stack = list(starts)
    seen = set(starts)
    while stack:
        r, c = stack.pop()
        if goal(r, c):
            return True
        for dr, dc in _NEIGHBORS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < ROWS and 0 <= nc < COLS and (nr, nc) in own and (nr, nc) not in seen:
                seen.add((nr, nc))
                stack.append((nr, nc))
    return False


def _owner_at(state: dict[str, Any], r: int, c: int) -> int | None:
    for seat in (0, 1):
        if [r, c] in state["stones"][seat]:
            return seat
    return None


def _masked_board(state: dict[str, Any], *, reveal: bool, viewer_seat: int | None = None) -> list[list[str]]:
    board = [["" for _ in range(COLS)] for _ in range(ROWS)]
    known = set()
    if viewer_seat is not None:
        known = {(int(r), int(c)) for r, c in state["known"][viewer_seat]}
    public_known = {(int(r), int(c)) for r, c in state.get("publicKnown", [])}
    for seat in (0, 1):
        for r, c in state["stones"][seat]:
            r, c = int(r), int(c)
            if reveal or (viewer_seat == seat):
                board[r][c] = _mark(seat)
            elif viewer_seat is not None:
                if (r, c) in known:
                    board[r][c] = _mark(seat)
            elif (r, c) in public_known:
                board[r][c] = "?"
            else:
                board[r][c] = ""
    return board


def _render_view(board: list[list[str]], seat: int) -> str:
    lines = ["Dark Hex 7x7 board (X=seat 0 connects top-bottom, O=seat 1 connects left-right, ?=known enemy stone, .=unknown/empty):"]
    for r, row in enumerate(board):
        lines.append(f"r{r}: " + " ".join(cell or "." for cell in row))
    lines.append(f"You are seat {seat} ({_mark(seat)}). Try [row col]; probing an occupied cell reveals it and ends your turn.")
    return "\n".join(lines)


class DarkHex:
    game_id = "dark-hex"
    player_range = (2, 2)
    max_turns = MAX_PLIES
    label = "Dark Hex"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 2:
            raise ValueError("dark-hex 需要两名选手")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "stones": [[], []],
            "known": [[], []],
            "publicKnown": [],
            "currentSeat": 0,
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

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        seat = state["currentSeat"]
        own = {(int(r), int(c)) for r, c in state["stones"][seat]}
        return [f"[{r} {c}]" for r in range(ROWS) for c in range(COLS) if (r, c) not in own]

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        board = _masked_board(state, reveal=state["finished"], viewer_seat=seat)
        visible_history = []
        for item in state["history"]:
            if item["seat"] == seat or item.get("blocked"):
                visible_history.append(dict(item))
            else:
                visible_history.append({"by": item["by"], "kind": "move", "value": "[hidden]", "seat": item["seat"]})
        return {
            "you": player,
            "opponent": next(p for p in state["players"] if p != player),
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "yourSeat": seat,
            "yourMark": _mark(seat),
            "gameState": {
                "rows": ROWS,
                "cols": COLS,
                "board": board,
                "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
                "stoneCounts": [len(state["stones"][0]), len(state["stones"][1])],
            },
            "history": visible_history,
            "observations": [_render_view(board, seat) + f"\nMove {state['turnIndex'] + 1}."],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        reveal = state["finished"]
        gs = {
            "rows": ROWS,
            "cols": COLS,
            "board": _masked_board(state, reveal=reveal),
            "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
            "stoneCounts": [len(state["stones"][0]), len(state["stones"][1])],
            "revealed": [list(cell) for cell in state["publicKnown"]],
            "winLine": _win_cells(state, state.get("winnerSeat")) if reveal and state.get("winnerSeat") is not None else [],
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
            "phase": "over" if reveal else "probe",
        }

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard
        if move.kind == "forfeit":
            next_state = copy.deepcopy(state)
            seat = self._seat_of(state, player)
            next_state["finished"] = True
            next_state["winner"] = state["seats"][1 - seat]
            next_state["winnerSeat"] = 1 - seat
            next_state["endReason"] = "弃权"
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})])
        point = _parse_point(move.value)
        if point is None:
            return MoveResult(legal=False, reason="动作格式应为 [r c]（0–6）", retryable=True)
        r, c = point
        seat = state["currentSeat"]
        opponent = 1 - seat
        owner = _owner_at(state, r, c)
        next_state = copy.deepcopy(state)
        blocked = owner == opponent
        if owner == seat:
            return MoveResult(legal=False, reason="这里已经有你的棋子了", retryable=True)
        action = f"[{r} {c}]"
        if blocked:
            if [r, c] not in next_state["known"][seat]:
                next_state["known"][seat].append([r, c])
            if [r, c] not in next_state["publicKnown"]:
                next_state["publicKnown"].append([r, c])
            next_state["lastMove"] = {"seat": seat, "to": [r, c], "blocked": True}
            next_state["history"].append({"by": player, "kind": "move", "value": action, "seat": seat, "blocked": True})
        else:
            next_state["stones"][seat].append([r, c])
            next_state["lastMove"] = {"seat": seat, "to": [r, c], "blocked": False}
            next_state["history"].append({"by": player, "kind": "move", "value": action, "seat": seat, "blocked": False})
        next_state["turnIndex"] += 1

        won = (not blocked) and _connected(next_state, seat)
        if won:
            next_state["finished"] = True
            next_state["winner"] = player
            next_state["winnerSeat"] = seat
            next_state["endReason"] = "连通己方两条边"
        elif next_state["turnIndex"] >= MAX_PLIES or all(
            len(next_state["stones"][s]) + len(next_state["stones"][1 - s]) >= ROWS * COLS for s in (0,)
        ):
            counts = [len(next_state["stones"][0]), len(next_state["stones"][1])]
            next_state["finished"] = True
            if counts[0] == counts[1]:
                next_state["winner"] = None
                next_state["winnerSeat"] = None
                next_state["endReason"] = "棋盘落满，棋子数相同判和"
            else:
                winner_seat = 0 if counts[0] > counts[1] else 1
                next_state["winner"] = state["seats"][winner_seat]
                next_state["winnerSeat"] = winner_seat
                next_state["endReason"] = f"棋盘落满，棋子数 {counts[0]}:{counts[1]}"
        else:
            next_state["currentSeat"] = opponent
        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="action", detail={"action": action, "blocked": blocked, "win": bool(won)})],
        )


def _win_cells(state: dict[str, Any], seat: int | None) -> list[list[int]]:
    if seat is None:
        return []
    return [[int(r), int(c)] for r, c in state["stones"][seat]]

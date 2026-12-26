"""Five in a Row · 10×9 双人确定性引擎（Kaggle Game Arena 的 90 格五连棋）。

规则：
- 10 行 × 9 列（90 个交叉点），双方轮流在空格落子；座位 0 执 X 先手，座位 1 执 O。
- 任意方向（横、竖、两条对角线）连续 **五枚或更多** 己方棋子即胜。
- 棋盘落满仍无五连判和。

动作格式：``[r c]``（0 起始，r 0–9，c 0–8）。
状态完全公开，无隐藏信息；apply 不修改旧 state。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result

ROWS = 10
COLS = 9
WIN_LENGTH = 5
MAX_PLIES = ROWS * COLS
_DIRS = ((0, 1), (1, 0), (1, 1), (1, -1))


def _mark(seat: int) -> str:
    return "X" if seat == 0 else "O"


def _seat_player(state: dict[str, Any], seat: int) -> str:
    return state["seats"][seat]


def _opponent_name(state: dict[str, Any], player: PlayerId) -> str:
    return next((p for p in state["players"] if p != player), player)


def _empty_board() -> list[list[str]]:
    return [["" for _ in range(COLS)] for _ in range(ROWS)]


def _winning_line(board: list[list[str]], r: int, c: int, seat: int) -> list[list[int]]:
    """返回经过 (r,c) 的至少 5 连的一整条线；没有返回 []。"""
    mark = _mark(seat)
    for dr, dc in _DIRS:
        backward: list[list[int]] = []
        nr, nc = r - dr, c - dc
        while 0 <= nr < ROWS and 0 <= nc < COLS and board[nr][nc] == mark:
            backward.append([nr, nc])
            nr -= dr
            nc -= dc
        forward: list[list[int]] = []
        nr, nc = r + dr, c + dc
        while 0 <= nr < ROWS and 0 <= nc < COLS and board[nr][nc] == mark:
            forward.append([nr, nc])
            nr += dr
            nc += dc
        cells = list(reversed(backward)) + [[r, c]] + forward
        if len(cells) >= WIN_LENGTH:
            return cells
    return []


def _parse_move(value: str) -> tuple[int, int] | None:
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


def _render_board(board: list[list[str]]) -> str:
    lines = ["Five in a Row 10-row x 9-column board (X=seat 0, O=seat 1, . = empty):"]
    lines.append("     " + " ".join(str(c) for c in range(COLS)))
    for r, row in enumerate(board):
        lines.append(f"  r{r}: " + " ".join(cell or "." for cell in row))
    lines.append("Legal move format: [row col], e.g. [4 4]. Align five or more in a row to win.")
    return "\n".join(lines)


class FiveInARow:
    game_id = "five-in-a-row"
    player_range = (2, 2)
    max_turns = MAX_PLIES
    label = "五子连珠"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 2:
            raise ValueError("five-in-a-row 需要两名选手")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "board": _empty_board(),
            "currentSeat": 0,
            "lastMove": None,
            "winLine": [],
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

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        return [f"[{r} {c}]" for r in range(ROWS) for c in range(COLS) if not state["board"][r][c]]

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        return {
            "you": player,
            "opponent": _opponent_name(state, player),
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "history": [dict(item) for item in state["history"]],
            "yourSeat": seat,
            "yourMark": _mark(seat),
            "gameState": self.public_state(state)["gameState"],
            "observations": [
                _render_board(state["board"])
                + f"\nYou are seat {seat} ({_mark(seat)}). Move {state['turnIndex'] + 1}."
            ],
        }

    # ---- 公开状态 ----

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        occupied = sum(1 for row in state["board"] for cell in row if cell)
        gs = {
            "rows": ROWS,
            "cols": COLS,
            "board": [list(row) for row in state["board"]],
            "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
            "winLine": [list(cell) for cell in state["winLine"]],
            "moveCount": state["turnIndex"],
            "emptyLeft": ROWS * COLS - occupied,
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
            "phase": "over" if state["finished"] else "place",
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
            self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})]
        )

    def _finish_winner(self, state: dict[str, Any], winner_seat: int, reason: str) -> None:
        state["finished"] = True
        state["winnerSeat"] = winner_seat
        state["winner"] = _seat_player(state, winner_seat)
        state["endReason"] = reason

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard
        if move.kind == "forfeit":
            return self._forfeit(state, player)
        parsed = _parse_move(move.value)
        if parsed is None:
            return MoveResult(legal=False, reason="动作格式应为 [r c]，例如 [4 4]", retryable=True)
        r, c = parsed
        if state["board"][r][c]:
            return MoveResult(legal=False, reason="这个格子已经有棋子了", retryable=True)

        next_state = copy.deepcopy(state)
        seat = state["currentSeat"]
        board = next_state["board"]
        board[r][c] = _mark(seat)
        next_state["lastMove"] = {"seat": seat, "to": [r, c], "mark": _mark(seat)}
        next_state["history"].append({"by": player, "kind": "move", "value": f"[{r} {c}]", "seat": seat})
        next_state["turnIndex"] += 1

        line = _winning_line(board, r, c, seat)
        if line:
            next_state["winLine"] = line
            self._finish_winner(next_state, seat, f"五子连珠（{len(line)} 连）")
        elif next_state["turnIndex"] >= MAX_PLIES:
            next_state["finished"] = True
            next_state["winner"] = None
            next_state["endReason"] = "棋盘落满，判和"
        else:
            next_state["currentSeat"] = 1 - seat

        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="action", detail={"action": f"[{r} {c}]", "win": bool(line)})],
        )

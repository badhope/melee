"""Clobber · 5×6 双人确定性引擎（Kaggle Game Arena 规则）。

规则：
- 5 列 × 6 行棋盘，开局 30 格全部摆满交错棋子：白方（座位 0，标记 X）15 枚，
  黑方（座位 1，标记 O）15 枚；白方先手（座位顺序仍由 seed 决定）。
- 每一手只能 **吃子**：把己方一枚棋子走到上下左右相邻的对方棋子上，
  被吃的棋子移除，起点变空；不能走到空格、己方棋子或斜向移动。
- 没有可吃子的那一方在轮到时判负（无和棋；每步少一枚棋子，最多 29 手）。

动作格式：``[r1 c1 r2 c2]``（起点与终点，0 起始，r 为行 0–5，c 为列 0–4）。
状态完全公开，无隐藏信息；apply 不修改旧 state。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result

ROWS = 6
COLS = 5
MAX_PLIES = 60
_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _mark(seat: int) -> str:
    return "X" if seat == 0 else "O"


def _seat_player(state: dict[str, Any], seat: int) -> str:
    return state["seats"][seat]


def _opponent_name(state: dict[str, Any], player: PlayerId) -> str:
    return next((p for p in state["players"] if p != player), player)


def _initial_board() -> list[list[str]]:
    board: list[list[str]] = []
    for r in range(ROWS):
        row: list[str] = []
        for c in range(COLS):
            row.append("X" if (r + c) % 2 == 0 else "O")
        board.append(row)
    return board


def _moves_for_board(board: list[list[str]], seat: int) -> list[str]:
    own = _mark(seat)
    out: list[str] = []
    for r in range(ROWS):
        for c in range(COLS):
            if board[r][c] != own:
                continue
            for dr, dc in _DIRS:
                nr, nc = r + dr, c + dc
                if 0 <= nr < ROWS and 0 <= nc < COLS and board[nr][nc] not in ("", own):
                    out.append(f"[{r} {c} {nr} {nc}]")
    return out


def _counts(board: list[list[str]]) -> list[int]:
    flat = [cell for row in board for cell in row]
    return [flat.count("X"), flat.count("O")]


def _parse_move(value: str) -> tuple[int, int, int, int] | None:
    text = str(value or "").strip().strip("[]").strip().replace(",", " ")
    parts = text.split()
    if len(parts) != 4:
        return None
    try:
        r1, c1, r2, c2 = (int(x) for x in parts)
    except ValueError:
        return None
    if not (0 <= r1 < ROWS and 0 <= c1 < COLS and 0 <= r2 < ROWS and 0 <= c2 < COLS):
        return None
    return r1, c1, r2, c2


def _render_board(board: list[list[str]]) -> str:
    lines = ["Clobber 5-column x 6-row board (X=seat 0, O=seat 1, . = empty):"]
    for r, row in enumerate(board):
        lines.append(f"  r{r}: " + " ".join(cell or "." for cell in row))
    lines.append("A move is [r1 c1 r2 c2]: move an X/O onto an orthogonally adjacent enemy stone.")
    return "\n".join(lines)


class Clobber:
    game_id = "clobber"
    player_range = (2, 2)
    max_turns = MAX_PLIES
    label = "Clobber"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 2:
            raise ValueError("clobber 需要两名选手")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "board": _initial_board(),
            "currentSeat": 0,
            "lastMove": None,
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
        return _moves_for_board(state["board"], state["currentSeat"])

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        counts = _counts(state["board"])
        return {
            "you": player,
            "opponent": _opponent_name(state, player),
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "history": [dict(item) for item in state["history"]],
            "yourSeat": seat,
            "yourMark": _mark(seat),
            "pieces": counts,
            "gameState": self.public_state(state)["gameState"],
            "observations": [
                _render_board(state["board"])
                + f"\nYou are seat {seat} ({_mark(seat)}); X={counts[0]} O={counts[1]} on board."
            ],
        }

    # ---- 公开状态 ----

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        counts = _counts(state["board"])
        gs = {
            "rows": ROWS,
            "cols": COLS,
            "board": [list(row) for row in state["board"]],
            "pieces": counts,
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
            "phase": "over" if state["finished"] else "capture",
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
            return MoveResult(legal=False, reason="动作格式应为 [r1 c1 r2 c2]", retryable=True)
        r1, c1, r2, c2 = parsed
        seat = state["currentSeat"]
        canonical = f"[{r1} {c1} {r2} {c2}]"
        if canonical not in set(_moves_for_board(state["board"], seat)):
            return MoveResult(legal=False, reason="只能把己方棋子走到上下左右相邻的对方棋子上", retryable=True)

        next_state = copy.deepcopy(state)
        board = next_state["board"]
        captured = board[r2][c2]
        board[r2][c2] = board[r1][c1]
        board[r1][c1] = ""
        next_state["lastMove"] = {"seat": seat, "from": [r1, c1], "to": [r2, c2], "captured": captured}
        next_state["history"].append({"by": player, "kind": "move", "value": canonical, "seat": seat})
        next_state["turnIndex"] += 1

        next_seat = 1 - seat
        next_state["currentSeat"] = next_seat
        if not _moves_for_board(board, next_seat):
            self._finish_winner(next_state, seat, "对手没有可吃的棋子")
        elif next_state["turnIndex"] >= MAX_PLIES:
            # 每步必少一枚棋子，正常不会走到这里；仅作规则兜底。
            counts = _counts(board)
            if counts[0] == counts[1]:
                next_state["finished"] = True
                next_state["winner"] = None
                next_state["endReason"] = "达到手数上限，判和"
            else:
                self._finish_winner(next_state, 0 if counts[0] > counts[1] else 1, "达到手数上限，按盘面棋子数判定")

        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="action", detail={"action": canonical, "captured": captured})],
        )

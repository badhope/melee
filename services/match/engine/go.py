"""Go · 9×9 双人确定性引擎（中国规则数子 + 贴目，简化的劫争/提子规则）。

规则：
- 9×9 棋盘，座位 0 执黑先手、座位 1 执白；黑贴 5.5 目（贴目避免和棋）。
- 每手在空点落子，动作 ``[r c]``（0 起始）或 ``[pass]``。
- 落子后先提掉气为 0 的对方棋块；若己方棋块也无气则禁入点（自杀）。
- 简单劫：不能立即把局面还原成自己上一手之前的棋盘。
- 连续两次 pass 或达到 162 手时按中国规则数子：己方棋子 + 只被己方围住的空点；
  白方加 5.5 贴目，高者胜。

apply 不读时钟、不联网、不用随机数，不修改旧 state。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result
from .seat_game import SeatGameMixin

ROWS = 9
COLS = 9
KOMI = 5.5
MAX_PLIES = ROWS * COLS * 2
_ORTHO = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _color(seat: int) -> str:
    return "B" if seat == 0 else "W"


def _other(color: str) -> str:
    return "W" if color == "B" else "B"


def _empty_board() -> list[list[str]]:
    return [["" for _ in range(COLS)] for _ in range(ROWS)]


def _group_and_liberties(board: list[list[str]], r: int, c: int) -> tuple[list[tuple[int, int]], set[tuple[int, int]]]:
    color = board[r][c]
    stack = [(r, c)]
    seen = {(r, c)}
    group: list[tuple[int, int]] = []
    liberties: set[tuple[int, int]] = set()
    while stack:
        cr, cc = stack.pop()
        group.append((cr, cc))
        for dr, dc in _ORTHO:
            nr, nc = cr + dr, cc + dc
            if not (0 <= nr < ROWS and 0 <= nc < COLS):
                continue
            if board[nr][nc] == "":
                liberties.add((nr, nc))
            elif board[nr][nc] == color and (nr, nc) not in seen:
                seen.add((nr, nc))
                stack.append((nr, nc))
    return group, liberties


def _simulate(board: list[list[str]], r: int, c: int, color: str) -> tuple[list[list[str]], int] | None:
    """在副本上落子并提子；自杀或占用返回 None。"""
    if board[r][c]:
        return None
    candidate = [list(row) for row in board]
    candidate[r][c] = color
    enemy = _other(color)
    captured = 0
    for dr, dc in _ORTHO:
        nr, nc = r + dr, c + dc
        if 0 <= nr < ROWS and 0 <= nc < COLS and candidate[nr][nc] == enemy:
            group, liberties = _group_and_liberties(candidate, nr, nc)
            if not liberties:
                for gr, gc in group:
                    candidate[gr][gc] = ""
                captured += len(group)
    _, own_liberties = _group_and_liberties(candidate, r, c)
    if not own_liberties:
        return None
    return candidate, captured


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


def _area_score(board: list[list[str]], komi: float = KOMI) -> dict[str, float | int]:
    """中国规则数子：棋子 + 被单一颜色完全围住的空域。"""
    black = sum(1 for row in board for cell in row if cell == "B")
    white = sum(1 for row in board for cell in row if cell == "W")
    seen: set[tuple[int, int]] = set()
    for r in range(ROWS):
        for c in range(COLS):
            if board[r][c] != "" or (r, c) in seen:
                continue
            stack = [(r, c)]
            seen.add((r, c))
            region: list[tuple[int, int]] = []
            borders: set[str] = set()
            while stack:
                cr, cc = stack.pop()
                region.append((cr, cc))
                for dr, dc in _ORTHO:
                    nr, nc = cr + dr, cc + dc
                    if not (0 <= nr < ROWS and 0 <= nc < COLS):
                        continue
                    if board[nr][nc] == "" and (nr, nc) not in seen:
                        seen.add((nr, nc))
                        stack.append((nr, nc))
                    elif board[nr][nc]:
                        borders.add(board[nr][nc])
            if borders == {"B"}:
                black += len(region)
            elif borders == {"W"}:
                white += len(region)
    return {"black": black, "white": white, "komi": komi, "whiteTotal": white + komi}


def _render_board(board: list[list[str]]) -> str:
    lines = ["Go 9x9 board (B=black/seat 0, W=white/seat 1, .=empty):"]
    lines.append("    " + " ".join(str(c) for c in range(COLS)))
    for r, row in enumerate(board):
        lines.append(f"r{r}: " + " ".join(cell or "." for cell in row))
    lines.append("Move format: [row col] or [pass]. Capture groups with no liberties; ko forbids immediate recapture.")
    return "\n".join(lines)


class Go(SeatGameMixin):
    game_id = "go"
    player_range = (2, 2)
    max_turns = MAX_PLIES
    label = "围棋"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 2:
            raise ValueError("go 需要两名选手")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "board": _empty_board(),
            "currentSeat": 0,
            "lastMove": None,
            "history": [],
            "turnIndex": 0,
            "passes": 0,
            "captures": [0, 0],
            "previousPosition": None,
            "finished": False,
            "winner": None,
            "winnerSeat": None,
            "endReason": "",
        }

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        color = _color(state["currentSeat"])
        moves: list[str] = []
        for r in range(ROWS):
            for c in range(COLS):
                if state["board"][r][c]:
                    continue
                simulated = _simulate(state["board"], r, c, color)
                if simulated is None:
                    continue
                if state["previousPosition"] is not None and simulated[0] == state["previousPosition"]:
                    continue
                moves.append(f"[{r} {c}]")
        moves.append("[pass]")
        return moves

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
            "yourColor": _color(seat),
            "gameState": public["gameState"],
            "history": [dict(item) for item in state["history"]],
            "observations": [
                _render_board(state["board"])
                + f"\nYou are seat {seat} ({'black' if seat == 0 else 'white'}). Move {state['turnIndex'] + 1}. Komi 5.5."
            ],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        score = _area_score(state["board"])
        gs = {
            "rows": ROWS,
            "cols": COLS,
            "board": [list(row) for row in state["board"]],
            "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
            "captures": list(state["captures"]),
            "passes": state["passes"],
            "komi": KOMI,
            "score": score if state["finished"] else None,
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
            "phase": "over" if state["finished"] else "play",
        }

    def _finish_score(self, state: dict[str, Any], reason: str) -> None:
        score = _area_score(state["board"])
        black_wins = score["black"] > score["whiteTotal"]
        state["finished"] = True
        state["winnerSeat"] = 0 if black_wins else 1
        state["winner"] = state["seats"][state["winnerSeat"]]
        state["endReason"] = f"{reason}；黑 {score['black']} 对白 {score['whiteTotal']}（含贴目 {KOMI}）"

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard
        if move.kind == "forfeit":
            return self._forfeit(state, player)
        seat = state["currentSeat"]
        color = _color(seat)
        raw = str(move.value or "").strip()
        if raw == "[pass]":
            next_state = copy.deepcopy(state)
            next_state["passes"] += 1
            next_state["previousPosition"] = None
            next_state["lastMove"] = {"seat": seat, "pass": True}
            next_state["history"].append({"by": player, "kind": "move", "value": "[pass]", "seat": seat})
            next_state["turnIndex"] += 1
            if next_state["passes"] >= 2 or next_state["turnIndex"] >= MAX_PLIES:
                self._finish_score(next_state, "双方连续停着" if next_state["passes"] >= 2 else "达到手数上限")
            else:
                next_state["currentSeat"] = 1 - seat
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="action", detail={"action": "[pass]", "pass": True})])

        point = _parse_point(raw)
        if point is None:
            return MoveResult(legal=False, reason="动作格式应为 [r c]（0–8）或 [pass]", retryable=True)
        r, c = point
        if state["board"][r][c]:
            return MoveResult(legal=False, reason="这个交叉点已经有棋子了", retryable=True)
        simulated = _simulate(state["board"], r, c, color)
        if simulated is None:
            return MoveResult(legal=False, reason="禁入点：落子后己方棋块没有气（自杀）", retryable=True)
        new_board, captured = simulated
        if state["previousPosition"] is not None and new_board == state["previousPosition"]:
            return MoveResult(legal=False, reason="劫争：不能立即还原上一手之前的局面", retryable=True)
        next_state = copy.deepcopy(state)
        next_state["previousPosition"] = [list(row) for row in state["board"]]
        next_state["board"] = new_board
        next_state["captures"][seat] += captured
        next_state["passes"] = 0
        next_state["lastMove"] = {"seat": seat, "to": [r, c], "color": color, "captured": captured}
        next_state["history"].append({"by": player, "kind": "move", "value": f"[{r} {c}]", "seat": seat})
        next_state["turnIndex"] += 1
        if next_state["turnIndex"] >= MAX_PLIES:
            self._finish_score(next_state, "达到手数上限")
        else:
            next_state["currentSeat"] = 1 - seat
        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="action", detail={"action": f"[{r} {c}]", "captured": captured})],
        )

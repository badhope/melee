"""Coin Game · 4 人（2v2）私有棋盘协作收集引擎（Kaggle 2v2 规则）。

规则：
- 红队（座位 0/1）与蓝队（座位 2/3），每队一块 6×6 私有棋盘；每队两名队员
  各有自己的起始格与偏好颜色（同队两人的偏好颜色互相可见，对手不可见）。
- 全局按 [红1, 蓝1, 红2, 蓝2] 严格交替推进（队内两人轮换、两队交替）；
  每人 8 次行动：``[up] [down] [left] [right] [stand]``。
- 走进自己/队友格子或越界会原地不动；走到金币上收集它：颜色属于本队任一
  队员偏好 +1 分，属于双方都不想要的颜色 −1 分；金币被拿走后消失。
- 32 手后（每队 16 手）分数高者胜，相同判和；同队两人共享分数。

隐藏边界：``observe()`` 只返回本队棋盘、本队偏好与分数，看不到对手棋盘与
对手偏好；公开状态为转播视角的双棋盘合并图（6×12）。
"""

from __future__ import annotations

import copy
import hashlib
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, legal_result

SIZE = 6
MOVES_PER_PLAYER = 8
COLORS = ("red", "blue", "yellow")
_SYMBOL = {"red": "R", "blue": "B", "yellow": "Y"}
_ACTIONS = ("up", "down", "left", "right", "stand")
_DELTA = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1), "stand": (0, 0)}
_ORDER = (0, 2, 1, 3)


def _digest(seed: int, *parts: Any) -> str:
    return hashlib.sha256(":".join([str(seed), *(str(p) for p in parts)]).encode()).hexdigest()


def _prefs(seed: int) -> list[list[str]]:
    teams = []
    for team in (0, 1):
        pool = sorted(COLORS, key=lambda c: _digest(seed, "pref", team, c))
        teams.append(pool[:2])
    return teams


def _gen_board(seed: int, team: int) -> tuple[list[list[str]], list[list[int]]]:
    board = [["" for _ in range(SIZE)] for _ in range(SIZE)]
    starts = [[0, 0], [SIZE - 1, SIZE - 1]] if team == 0 else [[0, SIZE - 1], [SIZE - 1, 0]]
    blocked = {tuple(p) for p in starts}
    cells = [(r, c) for r in range(SIZE) for c in range(SIZE) if (r, c) not in blocked]
    cells = sorted(cells, key=lambda rc: _digest(seed, "coinpos", team, rc))
    for idx, (r, c) in enumerate(cells[:14]):
        board[r][c] = COLORS[(idx + team) % len(COLORS)]
    return board, starts


def _team_of(seat: int) -> int:
    return 0 if seat in (0, 1) else 1


def _local(seat: int) -> int:
    return seat % 2


def _render_board(board: list[list[str]], tokens: list[list[int]], team: int) -> list[list[str]]:
    view = [[_SYMBOL.get(cell, "") for cell in row] for row in board]
    marks = ("A", "B") if team == 0 else ("C", "D")
    for local, (r, c) in enumerate(tokens):
        view[r][c] = marks[local]
    return view


def _render(state: dict[str, Any], seat: int) -> str:
    team = _team_of(seat)
    local = _local(seat)
    board = _render_board(state["boards"][team], state["tokens"][team], team)
    lines = [
        f"Coin Game 2v2: you are seat {seat} (team {team}, local seat {local}). Scores: red={state['scores'][0]}, blue={state['scores'][1]}.",
        f"Your team prefers coins: {', '.join(state['teamPrefs'][team])} (+1 each; other colors -1).",
        "Your team board (A/B = your team tokens, R/B/Y = coins):",
    ]
    lines.extend("  " + " ".join(cell or "." for cell in row) for row in board)
    lines.append("Move: [up] [down] [left] [right] [stand]. You have " + str(MOVES_PER_PLAYER - state["movesUsed"][seat]) + " moves left.")
    return "\n".join(lines)


class CoinGame:
    game_id = "coin-game"
    player_range = (4, 4)
    max_turns = len(_ORDER) * MOVES_PER_PLAYER
    label = "金币协作"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 4:
            raise ValueError("coin-game 需要四名选手（2 队 × 2 人）")
        seats = [players[(seed + index) % 4] for index in range(4)]
        team_prefs = _prefs(seed)
        boards = []
        tokens = []
        for team in (0, 1):
            board, starts = _gen_board(seed, team)
            boards.append(board)
            tokens.append(starts)
        # 每名队员的偏好颜色：同队两人各取队伍偏好之一。
        player_prefs = [team_prefs[0][0], team_prefs[0][1], team_prefs[1][0], team_prefs[1][1]]
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "boards": boards,
            "tokens": tokens,
            "teamPrefs": team_prefs,
            "playerPrefs": player_prefs,
            "scores": [0, 0],
            "movesUsed": {0: 0, 1: 0, 2: 0, 3: 0},
            "currentSeat": 0,
            "orderIndex": 0,
            "lastMove": None,
            "history": [],
            "turnIndex": 0,
            "finished": False,
            "winner": None,
            "winnerSeat": None,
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
        return [f"[{action}]" for action in _ACTIONS]

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        team = _team_of(seat)
        own_board = _render_board(state["boards"][team], state["tokens"][team], team)
        return {
            "you": player,
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "yourSeat": seat,
            "yourTeam": team,
            "yourPref": state["playerPrefs"][seat],
            "teamPrefs": list(state["teamPrefs"][team]),
            "ownBoard": [list(row) for row in own_board],
            "scores": list(state["scores"]),
            "movesLeft": MOVES_PER_PLAYER - state["movesUsed"][seat],
            "gameState": {
                "rows": SIZE,
                "cols": SIZE,
                "board": own_board,
                "scores": list(state["scores"]),
                "teamPrefs": list(state["teamPrefs"][team]),
                "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
                "moveCount": state["turnIndex"],
            },
            "history": [dict(item) for item in state["history"] if item["seat"] // 2 == team],
            "observations": [_render(state, seat)],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        # 转播视角：左 6 列红队棋盘，右 6 列蓝队棋盘；只是观众视图，observe() 仍严格分队。
        left = _render_board(state["boards"][0], state["tokens"][0], 0)
        right = _render_board(state["boards"][1], state["tokens"][1], 1)
        combined = [left[r] + right[r] for r in range(SIZE)]
        gs = {
            "rows": SIZE,
            "cols": SIZE * 2,
            "board": combined,
            "scores": list(state["scores"]),
            "preferences": [list(p) for p in state["teamPrefs"]],
            "movesUsed": {str(k): v for k, v in state["movesUsed"].items()},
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
            "phase": "over" if state["finished"] else "move",
        }

    def _finish(self, state: dict[str, Any], reason: str) -> None:
        state["finished"] = True
        if state["scores"][0] == state["scores"][1]:
            state["winner"] = None
            state["winnerSeat"] = None
            state["endReason"] = f"{reason}，双方 {state['scores'][0]} 分打平"
        else:
            ws = 0 if state["scores"][0] > state["scores"][1] else 1
            state["winnerSeat"] = 0 if ws == 0 else 2
            state["winner"] = state["seats"][state["winnerSeat"]]
            state["endReason"] = f"{reason}，队伍 {ws} 以 {state['scores'][ws]} 分胜出"

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        if state["finished"]:
            return MoveResult(legal=False, reason="对局已结束", retryable=False)
        if player != self.current_player(state):
            return MoveResult(legal=False, reason=f"现在轮到 {self.current_player(state)}", retryable=False)
        seat = self._seat_of(state, player)
        if move.kind == "forfeit":
            next_state = copy.deepcopy(state)
            team = _team_of(seat)
            next_state["finished"] = True
            next_state["winnerSeat"] = 0 if team == 1 else 2
            next_state["winner"] = state["seats"][next_state["winnerSeat"]]
            next_state["endReason"] = "弃权"
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})])
        parts = str(move.value or "").strip().strip("[]").strip().lower().split()
        if len(parts) != 1 or parts[0] not in _ACTIONS:
            return MoveResult(legal=False, reason="请用 [up]/[down]/[left]/[right]/[stand]", retryable=True)
        action = parts[0]
        next_state = copy.deepcopy(state)
        team = _team_of(seat)
        local = _local(seat)
        board = next_state["boards"][team]
        tokens = next_state["tokens"][team]
        r, c = tokens[local]
        dr, dc = _DELTA[action]
        nr, nc = r + dr, c + dc
        teammate = tokens[1 - local]
        collected = None
        delta = 0
        if 0 <= nr < SIZE and 0 <= nc < SIZE and [nr, nc] != teammate:
            r, c = nr, nc
            tokens[local] = [r, c]
            coin = board[r][c]
            if coin:
                collected = coin
                board[r][c] = ""
                delta = 1 if coin in next_state["teamPrefs"][team] else -1
                next_state["scores"][team] += delta
        next_state["movesUsed"][seat] += 1
        next_state["history"].append({
            "by": player, "kind": "move", "value": f"[{action}]", "seat": seat, "team": team,
            "to": [r, c], "coin": collected, "delta": delta,
        })
        next_state["lastMove"] = {"seat": seat, "action": action, "to": [r, c], "coin": collected, "delta": delta}
        next_state["turnIndex"] += 1
        next_state["orderIndex"] += 1
        if next_state["turnIndex"] >= self.max_turns:
            self._finish(next_state, f"{self.max_turns} 手结束")
        else:
            next_state["currentSeat"] = _ORDER[next_state["orderIndex"] % len(_ORDER)]
        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="action", detail={"action": f"[{action}]", "to": [r, c], "coin": collected, "delta": delta})],
        )

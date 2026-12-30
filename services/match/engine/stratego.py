"""Stratego · 10×10 双人隐藏布阵与战斗引擎（标准 40 子配置的紧凑实现）。

规则：
- 每方 40 枚棋子：元帅 10、将军 9、上校 8×2、少校 7×3、上尉 6×4、中尉 5×4、
  少尉 4×4、工兵 3×5、侦察兵 2×8、间谍 1、炸弹 6、军旗 1；固定阵型由 seed 决定镜像与座位。
- 每手移动一枚可动棋子（炸弹与军旗不可动），动作 ``[r1 c1 r2 c2]``；普通棋子一步正交，
  侦察兵可沿横竖直线走任意格（不能越子）。
- 战斗：高阶胜；同阶同归于尽；工兵拆炸弹；炸弹炸死除工兵外任何进攻者；
  间谍进攻元帅时获胜（元帅进攻间谍则元帅胜）；军旗被吃立即判负。
- 吃掉军旗、对手无可动棋子、或达到 300 手按剩余战力结算。

隐藏边界：棋子具体身份只有己方可见；战斗过的棋子公开身份；终局摊牌。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result

ROWS = 10
COLS = 10
MAX_PLIES = 300
_ORTHO = ((1, 0), (-1, 0), (0, 1), (0, -1))

_FORMATION = [
    ["F", "B", "B", "B", "B", "B", "B", "01", "10", "09"],
    ["08", "08", "07", "07", "07", "06", "06", "06", "06", "05"],
    ["05", "05", "05", "04", "04", "04", "04", "03", "03", "03"],
    ["03", "03", "02", "02", "02", "02", "02", "02", "02", "02"],
]
_VALUES = {"10": 10, "09": 9, "08": 8, "07": 7, "06": 6, "05": 5, "04": 4, "03": 3, "02": 2, "01": 1, "B": 4, "F": 0}
_NAMES = {"10": "元帅", "09": "将军", "08": "上校", "07": "少校", "06": "上尉", "05": "中尉", "04": "少尉",
          "03": "工兵", "02": "侦察兵", "01": "间谍", "B": "炸弹", "F": "军旗"}


def _key(r: int, c: int) -> str:
    return f"{r},{c}"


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


def _initial_pieces() -> dict[str, dict[str, Any]]:
    pieces: dict[str, dict[str, Any]] = {}
    for r, row in enumerate(_FORMATION):
        for c, rank in enumerate(row):
            pieces[_key(r, c)] = {"seat": 0, "rank": rank, "revealed": False}
            rr, cc = ROWS - 1 - r, COLS - 1 - c
            pieces[_key(rr, cc)] = {"seat": 1, "rank": rank, "revealed": False}
    return pieces


def _moves_for(pieces: dict[str, dict[str, Any]], seat: int) -> list[str]:
    out: list[str] = []
    for key, piece in pieces.items():
        if piece["seat"] != seat or piece["rank"] in {"B", "F"}:
            continue
        r, c = (int(x) for x in key.split(","))
        if piece["rank"] == "02":
            for dr, dc in _ORTHO:
                nr, nc = r + dr, c + dc
                while 0 <= nr < ROWS and 0 <= nc < COLS:
                    target = pieces.get(_key(nr, nc))
                    if target is not None and target["seat"] == seat:
                        break
                    out.append(f"[{r} {c} {nr} {nc}]")
                    if target is not None:
                        break
                    nr += dr
                    nc += dc
        else:
            for dr, dc in _ORTHO:
                nr, nc = r + dr, c + dc
                if 0 <= nr < ROWS and 0 <= nc < COLS:
                    target = pieces.get(_key(nr, nc))
                    if target is None or target["seat"] != seat:
                        out.append(f"[{r} {c} {nr} {nc}]")
    return out


def _board_view(pieces: dict[str, dict[str, Any]], *, seat: int | None, reveal: bool) -> list[list[str]]:
    board = [["" for _ in range(COLS)] for _ in range(ROWS)]
    for key, piece in pieces.items():
        r, c = (int(x) for x in key.split(","))
        own = seat is not None and piece["seat"] == seat
        if reveal or own or piece["revealed"]:
            tag = "X" if piece["seat"] == 0 else "O"
            board[r][c] = f"{tag}{piece['rank']}"
        else:
            board[r][c] = "?" if seat is None else "?"
    return board


def _combat(attacker: str, defender: str) -> str:
    """返回 'attacker' / 'defender' / 'both'。"""
    if defender == "F":
        return "attacker"
    if attacker == "01" and defender == "10":
        return "attacker"
    if defender == "B":
        return "attacker" if attacker == "03" else "defender"
    if attacker == "B":
        return "defender"
    if attacker == defender:
        return "both"
    return "attacker" if _VALUES.get(attacker, 0) > _VALUES.get(defender, 0) else "defender"


def _render_board(board: list[list[str]]) -> str:
    lines = ["Stratego 10x10 board (Xn=seat 0 piece, On=seat 1 piece, ?=hidden, .=empty):"]
    for r, row in enumerate(board):
        lines.append(f"r{r}: " + " ".join(cell or "." for cell in row))
    lines.append("Move [r1 c1 r2 c2]; non-scouts move 1 step orthogonally, scouts slide along a clear row/column.")
    lines.append("Ranks: 10 Marshal, 09 General, 08 Colonel, 07 Major, 06 Captain, 05 Lieutenant, 04 Sergeant, 03 Miner, 02 Scout, 01 Spy, B Bomb, F Flag.")
    return "\n".join(lines)


class Stratego:
    game_id = "stratego"
    player_range = (2, 2)
    max_turns = MAX_PLIES
    label = "Stratego"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 2:
            raise ValueError("stratego 需要两名选手")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        pieces = _initial_pieces()
        if seed % 2:
            # 奇偶种子镜像一侧阵型，避免所有对局完全同形（仍然确定性）。
            for key in list(pieces):
                r, c = (int(x) for x in key.split(","))
                if pieces[key]["seat"] == 1:
                    old = pieces.pop(key)
                    pieces[_key(r, COLS - 1 - c)] = old
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "pieces": pieces,
            "currentSeat": 0,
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
        return _moves_for(state["pieces"], state["currentSeat"])

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        board = _board_view(state["pieces"], seat=seat, reveal=state["finished"])
        return {
            "you": player,
            "opponent": next(p for p in state["players"] if p != player),
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "yourSeat": seat,
            "gameState": {
                "rows": ROWS,
                "cols": COLS,
                "board": board,
                "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
                "moveCount": state["turnIndex"],
            },
            "history": [dict(item) for item in state["history"]],
            "observations": [_render_board(board) + f"\nYou are seat {seat}. Move {state['turnIndex'] + 1}."],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        reveal = state["finished"]
        gs = {
            "rows": ROWS,
            "cols": COLS,
            "board": _board_view(state["pieces"], seat=None, reveal=reveal),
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
            "phase": "over" if reveal else "battle",
        }

    def _finish(self, state: dict[str, Any], winner_seat: int | None, reason: str) -> None:
        state["finished"] = True
        state["winnerSeat"] = winner_seat
        state["winner"] = state["seats"][winner_seat] if winner_seat is not None else None
        state["endReason"] = reason

    def _has_flag(self, state: dict[str, Any], seat: int) -> bool:
        return any(p["seat"] == seat and p["rank"] == "F" for p in state["pieces"].values())

    def _has_movable(self, state: dict[str, Any], seat: int) -> bool:
        return bool(_moves_for(state["pieces"], seat))

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard
        if move.kind == "forfeit":
            next_state = copy.deepcopy(state)
            seat = self._seat_of(state, player)
            self._finish(next_state, 1 - seat, "弃权")
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})])
        parsed = _parse_move(move.value)
        if parsed is None:
            return MoveResult(legal=False, reason="动作格式应为 [r1 c1 r2 c2]（0–9）", retryable=True)
        r1, c1, r2, c2 = parsed
        src = _key(r1, c1)
        dst = _key(r2, c2)
        seat = state["currentSeat"]
        piece = state["pieces"].get(src)
        if piece is None or piece["seat"] != seat:
            return MoveResult(legal=False, reason="起点不是你的棋子", retryable=True)
        if piece["rank"] in {"B", "F"}:
            return MoveResult(legal=False, reason="炸弹和军旗不能移动", retryable=True)
        if f"[{r1} {c1} {r2} {c2}]" not in set(_moves_for(state["pieces"], seat)):
            return MoveResult(legal=False, reason="目标不可达（不能越子或吃己方棋子）", retryable=True)
        next_state = copy.deepcopy(state)
        attacker = next_state["pieces"].pop(src)
        defender = next_state["pieces"].get(dst)
        detail: dict[str, Any] = {"action": f"[{r1} {c1} {r2} {c2}]", "from": [r1, c1], "to": [r2, c2]}
        captured_flag = False
        if defender is None:
            next_state["pieces"][dst] = attacker
            next_state["lastMove"] = {"seat": seat, "from": [r1, c1], "to": [r2, c2], "combat": None}
        else:
            a_rank, d_rank = attacker["rank"], defender["rank"]
            outcome = _combat(a_rank, d_rank)
            attacker["revealed"] = True
            defender["revealed"] = True
            if outcome == "attacker":
                next_state["pieces"][dst] = attacker
                captured_flag = d_rank == "F"
            elif outcome == "defender":
                next_state["pieces"][dst] = defender
            else:
                next_state["pieces"].pop(dst, None)
            detail["combat"] = {"attacker": a_rank, "defender": d_rank, "result": outcome}
            next_state["lastMove"] = {"seat": seat, "from": [r1, c1], "to": [r2, c2], "combat": detail["combat"]}
        next_state["history"].append({"by": player, "kind": "move", "value": detail["action"], "seat": seat, "combat": detail.get("combat")})
        next_state["turnIndex"] += 1

        if captured_flag or not self._has_flag(next_state, 1 - seat):
            self._finish(next_state, seat, "夺取对手军旗")
        elif not self._has_movable(next_state, 1 - seat):
            self._finish(next_state, seat, "对手没有可移动棋子")
        elif next_state["turnIndex"] >= MAX_PLIES:
            scores = [sum(_VALUES.get(p["rank"], 0) for p in next_state["pieces"].values() if p["seat"] == s) for s in (0, 1)]
            if scores[0] == scores[1]:
                self._finish(next_state, None, f"达到手数上限，剩余战力 {scores[0]}:{scores[1]}，判和")
            else:
                ws = 0 if scores[0] > scores[1] else 1
                self._finish(next_state, ws, f"达到手数上限，剩余战力 {scores[0]}:{scores[1]}")
        else:
            next_state["currentSeat"] = 1 - seat
        return legal_result(self.public_state, next_state, [AppliedEffect(kind="action", detail=detail)])

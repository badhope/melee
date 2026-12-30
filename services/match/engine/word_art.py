"""Word Art · 4 人（2 队）ASCII 画猜词引擎（Kaggle "Draw and Guess ASCII Art" 的离散画板实现）。

规则：
- 红队座位 0/1、蓝队 2/3；3 回合，每回合每队各做一次「作画 + 猜词」。
- 作画者看到目标词，从 10 张预置 ASCII 图案里选一张（``[draw 1]``…``[draw 10]``）；
  猜题者看到图案与 4 个候选词，最多猜 3 次（``[guess <word>]``），
  第 1/2/3 次猜中得 3/2/1 分，三次不中得 0 分。
- 每回合两队都完成后进入下一回合，作画者/猜题者每回合交换；共 3 回合，
  总分高者胜，平分判和。图案与候选词完全确定性生成。

隐藏边界：``observe()`` 只让作画者看到目标词；猜题者与公开状态在终局前
只看到画板、候选与已公开结果。
"""

from __future__ import annotations

import copy
import hashlib
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, legal_result

MOTIFS = ("sun", "cat", "tree", "house", "star", "boat", "smile", "arrow", "wave", "mountain")
_RAW_ART = [
    ("     \\ | /   ", "   -- ( ) -- ", "     / | \\   ", "             ", "             ", "             "),
    ("  /\\_/\\      ", " ( o.o )     ", "  > ^ <      ", " /|   |\\     ", "  |___|      ", "             "),
    ("    /\\       ", "   /  \\      ", "  /    \\     ", " /______\\    ", "    ||       ", "    ||       "),
    ("   /\\        ", "  /  \\       ", " /____\\      ", " | [] |      ", " |____|      ", "  /  \\       "),
    ("      *      ", "     ***     ", "  *********  ", "     ***     ", "      *      ", "             "),
    ("     ||      ", "    /  \\     ", "   /____\\    ", "   \\    /    ", "    \\__/     ", "  ~~~~~~~    "),
    ("  _______    ", " /       \\   ", " | ^   ^ |   ", " |   -   |   ", " |  ___  |   ", "  \\_____/    "),
    ("      /|     ", "     / |     ", "    /  |     ", "   /   |     ", "  /    |     ", " /_____|     "),
    ("   ~~~~~~    ", "  ~~    ~~   ", " ~~      ~~  ", "  ~~    ~~   ", "   ~~~~~~    ", "             "),
    ("      /\\     ", "     /  \\    ", "    /    \\   ", "   / /\\ \\ \\  ", "  / /  \\ \\ \\ ", " /_/    \\_\\  "),
]
ART: dict[str, list[list[str]]] = {}
for _name, _rows in zip(MOTIFS, _RAW_ART, strict=True):
    ART[_name] = [list((row + " " * 12)[:12]) for row in _rows]

ROUNDS = 3
MAX_ATTEMPTS = 3
POINTS = (3, 2, 1)


def _digest(*parts: Any) -> str:
    return hashlib.sha256(":".join(str(p) for p in parts).encode()).hexdigest()


def _setup_round(state: dict[str, Any], team: int) -> None:
    order = sorted(MOTIFS, key=lambda m: _digest(state["seed"], state["round"], team, "target", m))
    target = order[0]
    others = order[1:4]
    candidates = [target] + others
    candidates = sorted(candidates, key=lambda m: _digest(state["seed"], state["round"], team, "order", m))
    state["target"] = target
    state["candidates"] = candidates
    state["art"] = None
    state["attempts"] = []


def _draw_seat(state: dict[str, Any]) -> int:
    return state["activeTeam"] * 2 + ((state["round"] - 1) % 2)


def _guess_seat(state: dict[str, Any]) -> int:
    return state["activeTeam"] * 2 + (1 - (state["round"] - 1) % 2)


def _blank_art() -> list[list[str]]:
    return [[" " for _ in range(12)] for _ in range(6)]


def _render(state: dict[str, Any], seat: int) -> str:
    lines = [
        f"Word Art, round {state['round']}/3, active team {state['activeTeam']} (you are seat {seat}, team {seat // 2}).",
        f"Scores: team0={state['scores'][0]}, team1={state['scores'][1]}.",
        "Motifs: " + ", ".join(f"{i + 1}={m}" for i, m in enumerate(MOTIFS)),
    ]
    if state["art"] is not None:
        lines.append("Current ASCII art:")
        lines.extend("  " + "".join(row) for row in state["art"])
        lines.append("Candidates: " + ", ".join(state["candidates"]))
    return "\n".join(lines)


class WordArt:
    game_id = "word-art"
    player_range = (4, 4)
    max_turns = 80
    label = "ASCII 画猜"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 4:
            raise ValueError("word-art 需要四名选手（2 队 × 2 人）")
        seats = [players[(seed + index) % 4] for index in range(4)]
        state = {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "scores": [0, 0],
            "round": 1,
            "activeTeam": 0,
            "phase": "draw",
            "target": None,
            "candidates": [],
            "art": None,
            "attempts": [],
            "history": [],
            "roundResults": [],
            "turnIndex": 0,
            "finished": False,
            "winner": None,
            "endReason": "",
            "lastMove": None,
        }
        _setup_round(state, 0)
        return state

    def current_player(self, state: dict[str, Any]) -> PlayerId | None:
        if state["finished"]:
            return None
        seat = _draw_seat(state) if state["phase"] == "draw" else _guess_seat(state)
        return state["seats"][seat]

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        if state["phase"] == "draw":
            return [f"[draw {i + 1}]" for i in range(len(MOTIFS))]
        return [f"[guess {word}]" for word in state["candidates"]]

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        public = self.public_state(state)
        is_artist = state["phase"] == "draw" and seat == _draw_seat(state)
        return {
            "you": player,
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "yourSeat": seat,
            "yourTeam": seat // 2,
            "isArtist": is_artist,
            "target": state["target"] if is_artist else None,
            "motifs": list(MOTIFS),
            "gameState": public["gameState"],
            "history": [dict(item) for item in state["history"]],
            "observations": [
                _render(state, seat)
                + (f"\nYour secret word: {state['target']}. Choose the matching ASCII motif with [draw N]." if is_artist and state.get("target") else "")
            ],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        reveal = state["finished"]
        art = state["art"] if state["art"] is not None else _blank_art()
        gs = {
            "rows": 6,
            "cols": 12,
            "board": [list(row) for row in art],
            "round": state["round"],
            "activeTeam": state["activeTeam"],
            "candidates": list(state["candidates"]),
            "attempts": list(state["attempts"]),
            "scores": list(state["scores"]),
            "target": state["target"] if reveal else None,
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

    def _finish_team_round(self, state: dict[str, Any], team: int, points: int, reason: str) -> None:
        state["scores"][team] += points
        state["roundResults"].append({"round": state["round"], "team": team, "target": state["target"], "points": points, "reason": reason})
        state["history"].append({"round": state["round"], "team": team, "event": "round_done", "target": state["target"], "points": points})
        if state["activeTeam"] == 0:
            state["activeTeam"] = 1
            state["phase"] = "draw"
            _setup_round(state, 1)
            return
        if state["round"] >= ROUNDS:
            state["finished"] = True
            if state["scores"][0] == state["scores"][1]:
                state["winner"] = None
                state["endReason"] = f"三回合结束，双方 {state['scores'][0]} 分打平"
            else:
                ws = 0 if state["scores"][0] > state["scores"][1] else 1
                state["winner"] = state["seats"][ws * 2]
                state["endReason"] = f"三回合结束，队伍 {ws} 以 {state['scores'][ws]} 分胜出"
            return
        state["round"] += 1
        state["activeTeam"] = 0
        state["phase"] = "draw"
        _setup_round(state, 0)

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        if state["finished"]:
            return MoveResult(legal=False, reason="对局已结束", retryable=False)
        if player != self.current_player(state):
            return MoveResult(legal=False, reason=f"现在轮到 {self.current_player(state)}", retryable=False)
        seat = self._seat_of(state, player)
        if move.kind == "forfeit":
            next_state = copy.deepcopy(state)
            team = seat // 2
            next_state["finished"] = True
            next_state["winner"] = state["seats"][(1 - team) * 2]
            next_state["endReason"] = "弃权"
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})])
        parts = str(move.value or "").strip().strip("[]").strip().replace(",", " ").split()
        if not parts:
            return MoveResult(legal=False, reason="动作不能为空", retryable=True)
        op = parts[0]
        next_state = copy.deepcopy(state)
        detail: dict[str, Any] = {"action": str(move.value)}
        if next_state["phase"] == "draw":
            if op != "draw" or len(parts) != 2 or not parts[1].isdigit():
                return MoveResult(legal=False, reason="请用 [draw N] 选择 1–10 号 ASCII 图案", retryable=True)
            idx = int(parts[1])
            if not (1 <= idx <= len(MOTIFS)):
                return MoveResult(legal=False, reason="图案编号必须在 1–10 之间", retryable=True)
            motif = MOTIFS[idx - 1]
            next_state["art"] = [list(row) for row in ART[motif]]
            next_state["phase"] = "guess"
            next_state["attempts"] = []
            next_state["history"].append({"by": player, "kind": "draw", "value": motif, "seat": seat, "round": next_state["round"]})
            detail["motif"] = motif
        elif next_state["phase"] == "guess":
            if op != "guess" or len(parts) != 2:
                return MoveResult(legal=False, reason="请用 [guess 候选词] 猜词", retryable=True)
            word = parts[1].lower()
            if word not in next_state["candidates"]:
                return MoveResult(legal=False, reason="只能从候选词里猜", retryable=True)
            next_state["attempts"].append(word)
            attempt = len(next_state["attempts"])
            correct = word == next_state["target"]
            next_state["history"].append({"by": player, "kind": "guess", "value": word, "seat": seat, "attempt": attempt, "correct": correct})
            detail.update({"guess": word, "correct": correct, "attempt": attempt})
            if correct:
                points = POINTS[min(attempt, len(POINTS)) - 1]
                self._finish_team_round(next_state, next_state["activeTeam"], points, f"第 {attempt} 次猜中")
            elif attempt >= MAX_ATTEMPTS:
                self._finish_team_round(next_state, next_state["activeTeam"], 0, "三次未猜中")
        else:
            return MoveResult(legal=False, reason="未知阶段", retryable=True)
        next_state["turnIndex"] += 1
        next_state["lastMove"] = {"seat": seat, "action": str(move.value)}
        return legal_result(self.public_state, next_state, [AppliedEffect(kind="action", detail=detail)])

"""Word Association · 4 人（2 队）语义线索猜词引擎。

规则：
- 红队座位 0/1，蓝队座位 2/3；每回合每队轮流做一次「出题 + 猜词」。
- 出题者看到目标词，从固定语义线索词中选一个（``[clue fruit]`` 等 6 类）；
  猜题者看到线索与 4 个候选词（每类各取一个，目标词在其中），最多猜 3 次：
  ``[guess <word>]``；第 1/2/3 次猜中分别得 3/2/1 分，三次未中得 0 分。
- 每回合两队都完成后进入下一回合，共 4 回合；出题者与猜题者每回合交换。
- 总分高者胜，平分判和；题库、候选与目标词全部由 seed 确定性生成。

隐藏边界：``observe()`` 只让出题者看到目标词；猜题者与公开状态在终局前
只能看到候选、线索与已公开的猜测结果。
"""

from __future__ import annotations

import copy
import hashlib
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, legal_result

WORD_BANK: dict[str, tuple[str, ...]] = {
    "fruit": ("apple", "banana", "grape", "orange"),
    "animal": ("tiger", "lion", "eagle", "shark"),
    "nature": ("river", "mountain", "forest", "ocean"),
    "music": ("piano", "guitar", "violin", "drum"),
    "color": ("red", "blue", "green", "yellow"),
    "travel": ("train", "plane", "bicycle", "ship"),
}
CATEGORIES = tuple(sorted(WORD_BANK))
ROUNDS = 4
MAX_ATTEMPTS = 3
POINTS = (3, 2, 1)


def _digest(*parts: Any) -> str:
    return hashlib.sha256(":".join(str(p) for p in parts).encode()).hexdigest()


def _cat_of(word: str) -> str:
    for cat, words in WORD_BANK.items():
        if word in words:
            return cat
    raise KeyError(word)


def _board(candidates: list[str], clue: str | None, attempts: list[str], active_team: int) -> list[list[str]]:
    cell = []
    for word in candidates:
        cell.append(word)
    return [cell]


def _render(state: dict[str, Any], seat: int) -> str:
    team = seat // 2
    lines = [
        f"Word Association, round {state['round']}/4, active team {state['activeTeam']} (you are seat {seat}, team {team}).",
        f"Scores: team0={state['scores'][0]}, team1={state['scores'][1]}.",
    ]
    if state["clue"]:
        lines.append(f"Current clue: {state['clue']}; guesses used: {len(state['attempts'])}/{MAX_ATTEMPTS}.")
        lines.append("Candidates: " + ", ".join(state["candidates"]))
    return "\n".join(lines)


class WordAssociation:
    game_id = "word-association"
    player_range = (4, 4)
    max_turns = 80
    label = "联想词"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 4:
            raise ValueError("word-association 需要四名选手（2 队 × 2 人）")
        seats = [players[(seed + index) % 4] for index in range(4)]
        state = {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "scores": [0, 0],
            "round": 1,
            "activeTeam": 0,
            "phase": "clue",
            "target": None,
            "candidates": [],
            "clue": None,
            "attempts": [],
            "history": [],
            "roundResults": [],
            "turnIndex": 0,
            "finished": False,
            "winner": None,
            "endReason": "",
            "lastMove": None,
        }
        self._setup_round_word(state, 0)
        return state

    def _setup_round_word(self, state: dict[str, Any], team: int) -> None:
        cat = sorted(WORD_BANK, key=lambda c: _digest(state["seed"], state["round"], team, c))[0]
        target = sorted(WORD_BANK[cat], key=lambda w: _digest(state["seed"], state["round"], team, "target", w))[0]
        candidates = [target]
        for other in CATEGORIES:
            if other == cat:
                continue
            candidates.append(sorted(WORD_BANK[other], key=lambda w: _digest(state["seed"], state["round"], team, "pick", w))[0])
        candidates = sorted(set(candidates), key=lambda w: _digest(state["seed"], state["round"], team, "order", w))
        state["target"] = target
        state["candidates"] = candidates
        state["clue"] = None
        state["attempts"] = []

    def _clue_seat(self, state: dict[str, Any]) -> int:
        return state["activeTeam"] * 2 + ((state["round"] - 1) % 2)

    def _guess_seat(self, state: dict[str, Any]) -> int:
        return state["activeTeam"] * 2 + (1 - (state["round"] - 1) % 2)

    def current_player(self, state: dict[str, Any]) -> PlayerId | None:
        if state["finished"]:
            return None
        seat = self._clue_seat(state) if state["phase"] == "clue" else self._guess_seat(state)
        return state["seats"][seat]

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        if state["phase"] == "clue":
            return [f"[clue {cat}]" for cat in CATEGORIES]
        return [f"[guess {word}]" for word in state["candidates"]]

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        public = self.public_state(state)
        is_clue_giver = state["phase"] == "clue" and seat == self._clue_seat(state)
        return {
            "you": player,
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "yourSeat": seat,
            "yourTeam": seat // 2,
            "isClueGiver": is_clue_giver,
            "target": state["target"] if is_clue_giver else None,
            "targetCategory": _cat_of(state["target"]) if (is_clue_giver and state.get("target")) else None,
            "gameState": public["gameState"],
            "history": [dict(item) for item in state["history"]],
            "observations": [
                _render(state, seat)
                + (f"\nYour secret target: {state['target']} (category {_cat_of(state['target'])})." if is_clue_giver and state.get("target") else "")
            ],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        reveal = state["finished"]
        gs = {
            "rows": 1,
            "cols": max(1, len(state["candidates"])),
            "board": _board(state["candidates"], state["clue"], state["attempts"], state["activeTeam"]),
            "round": state["round"],
            "activeTeam": state["activeTeam"],
            "clue": state["clue"],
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

    def _finish_round_for_team(self, state: dict[str, Any], team: int, points: int, reason: str) -> None:
        state["scores"][team] += points
        state["roundResults"].append({"round": state["round"], "team": team, "target": state["target"], "points": points, "reason": reason})
        state["history"].append({"round": state["round"], "team": team, "event": "round_done", "target": state["target"], "points": points})
        if state["activeTeam"] == 0:
            state["activeTeam"] = 1
            state["phase"] = "clue"
            self._setup_round_word(state, 1)
            return
        if state["round"] >= ROUNDS:
            state["finished"] = True
            if state["scores"][0] == state["scores"][1]:
                state["winner"] = None
                state["endReason"] = f"四回合结束，双方 {state['scores'][0]} 分打平"
            else:
                ws = 0 if state["scores"][0] > state["scores"][1] else 1
                state["winner"] = state["seats"][ws * 2]
                state["endReason"] = f"四回合结束，队伍 {ws} 以 {state['scores'][ws]} 分胜出"
            return
        state["round"] += 1
        state["activeTeam"] = 0
        state["phase"] = "clue"
        self._setup_round_word(state, 0)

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
        if next_state["phase"] == "clue":
            if len(parts) != 2 or op != "clue" or parts[1] not in CATEGORIES:
                return MoveResult(legal=False, reason="请用 [clue 类别] 给线索（" + "/".join(CATEGORIES) + "）", retryable=True)
            next_state["clue"] = parts[1]
            next_state["phase"] = "guess"
            next_state["attempts"] = []
            next_state["history"].append({"by": player, "kind": "clue", "value": parts[1], "seat": seat, "round": next_state["round"]})
            detail["clue"] = parts[1]
        elif next_state["phase"] == "guess":
            if len(parts) != 2 or op != "guess":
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
                self._finish_round_for_team(next_state, next_state["activeTeam"], points, f"第 {attempt} 次猜中")
            elif attempt >= MAX_ATTEMPTS:
                self._finish_round_for_team(next_state, next_state["activeTeam"], 0, "三次未猜中")
        else:
            return MoveResult(legal=False, reason="未知阶段", retryable=True)
        next_state["turnIndex"] += 1
        next_state["lastMove"] = {"seat": seat, "action": str(move.value)}
        return legal_result(self.public_state, next_state, [AppliedEffect(kind="action", detail=detail)])

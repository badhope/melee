"""Avalon / The Resistance · 5–6 人隐藏阵营任务推理引擎。

规则：
- 5 人：仁方（Merlin、Percival、Loyal）对影方（Assassin、Morgana）；
  6 人：仁方多一名 Loyal（Merlin、Percival、Loyal×2）对同两名影方。
- 共 5 次任务（5 人规模 2/3/2/3/3；6 人 2/3/4/3/4），队长轮换：
  1. 队长提案 ``[team 座位...]``（座位从 0 起，人数必须等于任务规模）；
  2. 全体按座位顺序投票 ``[approve]`` / ``[reject]``，严格过半通过；
     连续 5 次否决影方直接获胜；
  3. 任务成员依次执行 ``[success]`` / ``[fail]``（仁方只能 success，影方两者皆可），
     任一 fail 即任务失败；
- 3 次任务成功后进入刺杀阶段：Assassin 用 ``[assassinate 座位]`` 猜 Merlin，
  猜中影方胜，否则仁方胜；3 次任务失败影方立即获胜。

隐藏边界：``observe()`` 只包含自己的角色与角色允许知道的信息（Merlin 看见影方，
Percival 看见 Merlin/Morgana，影方互认）；公开状态在终局前不泄露任何身份。
"""

from __future__ import annotations

import copy
from itertools import combinations
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, legal_result

ROLE_LABELS = {
    "merlin": "梅林", "percival": "派西维尔", "loyal": "忠臣",
    "assassin": "刺客", "morgana": "莫甘娜",
}
EVIL_ROLES = {"assassin", "morgana"}
SIZES = {5: [2, 3, 2, 3, 3], 6: [2, 3, 4, 3, 4]}
MAX_TURNS = 220


def _roles_for(n: int, seed: int) -> list[str]:
    base = ["merlin", "percival", "loyal"] if n == 5 else ["merlin", "percival", "loyal", "loyal"]
    evil = ["assassin", "morgana"]
    roles = base + evil
    # seed 只决定发牌顺序（座位固定按 0..n-1）。
    shift = seed % len(roles)
    return roles[shift:] + roles[:shift]


def _render(state: dict[str, Any], seat: int) -> str:
    lines = [f"Avalon {len(state['seats'])} players; mission sizes {SIZES[len(state['seats'])]}; round {state['round']} (phase {state['phase']})."]
    lines.append("History: " + "; ".join(
        f"R{h['round']} team={h.get('team')} result={h.get('result') or h.get('event')}" for h in state["history"][-6:]
    ))
    lines.append(f"You are seat {seat} ({state['seats'][seat]}), role: {state['roles'][seat]}.")
    return "\n".join(lines)


class Avalon:
    game_id = "avalon"
    player_range = (5, 6)
    max_turns = MAX_TURNS
    label = "阿瓦隆"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        n = len(players)
        if n not in (5, 6):
            raise ValueError("avalon 需要 5–6 名选手")
        seats = [players[(seed + index) % n] for index in range(n)]
        roles = _roles_for(n, seed)
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "roles": roles,
            "leader": 0,
            "round": 1,
            "rejectCount": 0,
            "phase": "propose",
            "pending": {"team": [], "votes": {}, "voteIndex": 0, "mission": {}, "missionIndex": 0},
            "missionResults": [],
            "history": [],
            "turnIndex": 0,
            "finished": False,
            "winner": None,
            "endReason": "",
            "lastMove": None,
        }

    def _active_players(self, state: dict[str, Any]) -> list[int]:
        if state["phase"] == "propose":
            return [state["leader"]]
        if state["phase"] == "vote":
            return [state["pending"]["voteIndex"]]
        if state["phase"] == "mission":
            team = state["pending"]["team"]
            idx = state["pending"]["missionIndex"]
            return [team[idx]] if idx < len(team) else []
        if state["phase"] == "assassinate":
            return [state["roles"].index("assassin")]
        return []

    def current_player(self, state: dict[str, Any]) -> PlayerId | None:
        if state["finished"]:
            return None
        active = self._active_players(state)
        return state["seats"][active[0]] if active else None

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        seat = self._seat_of(state, player)
        phase = state["phase"]
        n = len(state["seats"])
        if phase == "propose":
            size = SIZES[n][state["round"] - 1]
            return [f"[team {' '.join(str(x) for x in combo)}]" for combo in combinations(range(n), size)]
        if phase == "vote":
            return ["[approve]", "[reject]"]
        if phase == "mission":
            moves = ["[success]"]
            if state["roles"][seat] in EVIL_ROLES:
                moves.append("[fail]")
            return moves
        if phase == "assassinate":
            return [f"[assassinate {x}]" for x in range(n) if x != seat]
        return []

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        role = state["roles"][seat]
        evil_seats = [i for i, r in enumerate(state["roles"]) if r in EVIL_ROLES]
        knowledge: list[int] = []
        if role == "merlin":
            knowledge = evil_seats
        elif role == "percival":
            knowledge = [i for i, r in enumerate(state["roles"]) if r in {"merlin", "morgana"}]
        elif role in EVIL_ROLES:
            knowledge = [i for i in evil_seats if i != seat]
        public = self.public_state(state)
        return {
            "you": player,
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "yourSeat": seat,
            "yourRole": role,
            "roleLabel": ROLE_LABELS.get(role, role),
            "knownSeats": knowledge,
            "gameState": public["gameState"],
            "history": [dict(item) for item in state["history"]],
            "observations": [
                _render(state, seat) + f" You know seats: {knowledge}."
            ],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        reveal = state["finished"]
        n = len(state["seats"])
        gs = {
            "rows": 1,
            "cols": n,
            "board": [[f"{i + 1}" for i in range(n)]],
            "leader": state["leader"],
            "round": state["round"],
            "rejectCount": state["rejectCount"],
            "proposedTeam": list(state["pending"]["team"]),
            "votes": dict(state["pending"]["votes"]),
            "missionResults": list(state["missionResults"]),
            "roles": dict(enumerate(state["roles"])) if reveal else None,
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

    def _finish(self, state: dict[str, Any], team: str, reason: str) -> None:
        state["finished"] = True
        state["winner"] = team
        state["endReason"] = reason

    def _next_leader(self, state: dict[str, Any]) -> None:
        state["leader"] = (state["leader"] + 1) % len(state["seats"])

    def _reset_pending(self, state: dict[str, Any]) -> None:
        state["pending"] = {"team": [], "votes": {}, "voteIndex": 0, "mission": {}, "missionIndex": 0}

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        if state["finished"]:
            return MoveResult(legal=False, reason="对局已结束", retryable=False)
        if player != self.current_player(state):
            return MoveResult(legal=False, reason=f"现在轮到 {self.current_player(state)}", retryable=False)
        seat = self._seat_of(state, player)
        if move.kind == "forfeit":
            next_state = copy.deepcopy(state)
            team = "evil" if state["roles"][seat] not in EVIL_ROLES else "good"
            self._finish(next_state, team, f"{player} 弃权")
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})])
        parts = str(move.value or "").strip().strip("[]").strip().replace(",", " ").split()
        if not parts:
            return MoveResult(legal=False, reason="动作不能为空", retryable=True)
        op = parts[0]
        n = len(state["seats"])
        phase = state["phase"]
        next_state = copy.deepcopy(state)
        detail: dict[str, Any] = {"action": str(move.value)}

        if phase == "propose":
            if op != "team":
                return MoveResult(legal=False, reason="请用 [team 座位...] 提案", retryable=True)
            try:
                team = sorted(int(x) for x in parts[1:])
            except ValueError:
                return MoveResult(legal=False, reason="座位必须是数字", retryable=True)
            size = SIZES[n][next_state["round"] - 1]
            if len(team) != size or len(set(team)) != size or any(x < 0 or x >= n for x in team):
                return MoveResult(legal=False, reason=f"本轮需要 {size} 名不重复的队员", retryable=True)
            next_state["pending"] = {"team": team, "votes": {}, "voteIndex": 0, "mission": {}, "missionIndex": 0}
            next_state["phase"] = "vote"
            detail.update({"team": team})
        elif phase == "vote":
            if len(parts) != 1 or op not in {"approve", "reject"}:
                return MoveResult(legal=False, reason="请投票 [approve] 或 [reject]", retryable=True)
            next_state["pending"]["votes"][str(seat)] = op
            next_state["pending"]["voteIndex"] += 1
            detail["vote"] = op
            if next_state["pending"]["voteIndex"] >= n:
                votes = next_state["pending"]["votes"]
                approve = sum(1 for v in votes.values() if v == "approve")
                reject = n - approve
                team = next_state["pending"]["team"]
                if approve > reject:
                    next_state["rejectCount"] = 0
                    next_state["phase"] = "mission"
                    next_state["pending"]["missionIndex"] = 0
                    next_state["pending"]["mission"] = {}
                    next_state["history"].append({"round": next_state["round"], "event": "approved", "team": list(team), "votes": dict(votes)})
                else:
                    next_state["rejectCount"] += 1
                    next_state["history"].append({"round": next_state["round"], "event": "rejected", "team": list(team), "votes": dict(votes)})
                    if next_state["rejectCount"] >= 5:
                        self._finish(next_state, "evil", "连续 5 次提案被否决")
                    else:
                        self._next_leader(next_state)
                        next_state["phase"] = "propose"
                        self._reset_pending(next_state)
        elif phase == "mission":
            if len(parts) != 1 or op not in {"success", "fail"}:
                return MoveResult(legal=False, reason="任务成员请用 [success] 或 [fail]", retryable=True)
            if op == "fail" and next_state["roles"][seat] not in EVIL_ROLES:
                return MoveResult(legal=False, reason="仁方成员只能执行 success", retryable=True)
            next_state["pending"]["mission"][str(seat)] = op
            next_state["pending"]["missionIndex"] += 1
            detail["mission"] = op
            team = next_state["pending"]["team"]
            if next_state["pending"]["missionIndex"] >= len(team):
                fail_count = sum(1 for v in next_state["pending"]["mission"].values() if v == "fail")
                failed = fail_count > 0
                next_state["missionResults"].append("fail" if failed else "success")
                next_state["history"].append({"round": next_state["round"], "event": "mission", "team": list(team), "result": "fail" if failed else "success", "fails": fail_count})
                successes = next_state["missionResults"].count("success")
                fails = next_state["missionResults"].count("fail")
                self._reset_pending(next_state)
                if fails >= 3:
                    self._finish(next_state, "evil", "三次任务失败")
                elif successes >= 3:
                    next_state["phase"] = "assassinate"
                else:
                    next_state["round"] += 1
                    self._next_leader(next_state)
                    next_state["phase"] = "propose"
        elif phase == "assassinate":
            if op != "assassinate" or len(parts) != 2 or not parts[1].isdigit():
                return MoveResult(legal=False, reason="请用 [assassinate 座位] 猜测梅林", retryable=True)
            target = int(parts[1])
            if target == seat or not (0 <= target < n):
                return MoveResult(legal=False, reason="目标必须是其它玩家座位", retryable=True)
            detail["target"] = target
            next_state["history"].append({"round": next_state["round"], "event": "assassinate", "target": target})
            if next_state["roles"][target] == "merlin":
                self._finish(next_state, "evil", f"刺客猜中梅林（{next_state['seats'][target]}）")
            else:
                self._finish(next_state, "good", "刺客没有猜中梅林")
        else:
            return MoveResult(legal=False, reason="未知阶段", retryable=True)
        next_state["turnIndex"] += 1
        next_state["lastMove"] = {"seat": seat, "action": str(move.value), "phase": phase}
        return legal_result(self.public_state, next_state, [AppliedEffect(kind="action", detail=detail)])

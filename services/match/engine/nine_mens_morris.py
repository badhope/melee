"""直棋（Nine Men's Morris）· 双人确定性引擎。

Kaggle Game Arena 的经典棋类项目，24 个点位、三阶段：
- **布子**：双方各有 9 枚棋子，轮流放到空点；每次落子若三子成线（mill），
  下一步必须吃掉对方一枚棋子（对方成三的棋子不能吃，除非对方所有棋子都在三连里）。
- **走子**：棋子放完后轮流把己方棋子沿连线走到相邻空点；成三同样触发吃子。
- **飞子**：一方只剩 3 枚棋子后，该方可以把棋子飞到任意空点。
- 一方棋子少于 3 枚，或轮到走时无路可走，判负；连续 60 个走子回合（双方各 30 步）
  没有吃子判和；总手数上限 240 手兜底判和。

动作格式：``[place a1]`` / ``[move a1 a4]`` / ``[capture d1]``。
状态完全公开，无隐藏信息；apply 不修改旧 state。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result

# 7×7 网里的 24 个合法点位（行 0 在最上方，列 0 在最左侧）。
_POINTS: list[tuple[str, int, int]] = [
    ("a1", 0, 0), ("d1", 0, 3), ("g1", 0, 6),
    ("b2", 1, 1), ("d2", 1, 3), ("f2", 1, 5),
    ("c3", 2, 2), ("d3", 2, 3), ("e3", 2, 4),
    ("a4", 3, 0), ("b4", 3, 1), ("c4", 3, 2),
    ("e4", 3, 4), ("f4", 3, 5), ("g4", 3, 6),
    ("c5", 4, 2), ("d5", 4, 3), ("e5", 4, 4),
    ("b6", 5, 1), ("d6", 5, 3), ("f6", 5, 5),
    ("a7", 6, 0), ("d7", 6, 3), ("g7", 6, 6),
]
_IDS = [p[0] for p in _POINTS]
_POINT_SET = set(_IDS)

# 16 条三连线（8 横 + 8 竖）；相邻点位由每条线的连续两点导出。
_LINES: list[tuple[str, str, str]] = [
    ("a1", "d1", "g1"), ("b2", "d2", "f2"), ("c3", "d3", "e3"),
    ("a4", "b4", "c4"), ("e4", "f4", "g4"), ("c5", "d5", "e5"),
    ("b6", "d6", "f6"), ("a7", "d7", "g7"),
    ("a1", "a4", "a7"), ("b2", "b4", "b6"), ("c3", "c4", "c5"),
    ("d1", "d2", "d3"), ("d5", "d6", "d7"), ("e3", "e4", "e5"),
    ("f2", "f4", "f6"), ("g1", "g4", "g7"),
]
_MILLS_BY_POINT: dict[str, list[tuple[str, str, str]]] = {pid: [] for pid in _IDS}
for line in _LINES:
    for pid in line:
        _MILLS_BY_POINT[pid].append(line)


def _build_adjacency() -> dict[str, list[str]]:
    adj: dict[str, list[str]] = {pid: [] for pid in _IDS}
    for line in _LINES:
        for a, b in zip(line, line[1:], strict=False):
            if b not in adj[a]:
                adj[a].append(b)
            if a not in adj[b]:
                adj[b].append(a)
    for pid in adj:
        adj[pid].sort(key=_IDS.index)
    return adj


_ADJ = _build_adjacency()
_EDGES: list[list[str]] = []
for _pid in _IDS:
    for _q in _ADJ[_pid]:
        if _IDS.index(_pid) < _IDS.index(_q):
            _EDGES.append([_pid, _q])

STONES_PER_PLAYER = 9
FLY_THRESHOLD = 3
QUIET_DRAW_PLIES = 60
MAX_PLIES = 240


def _seat_player(state: dict[str, Any], seat: int) -> str:
    return state["seats"][seat]


def _on_board(board: dict[str, Any], seat: int) -> int:
    return sum(1 for value in board.values() if value == seat)


def _opponent_name(state: dict[str, Any], player: PlayerId) -> str:
    return next((p for p in state["players"] if p != player), player)


def _parse_move(value: str, board: dict[str, Any], pending: bool) -> tuple[str, tuple[str, ...]] | None:
    text = str(value or "").strip().strip("[]").strip().lower()
    parts = text.split()
    if pending:
        if len(parts) == 2 and parts[0] == "capture" and parts[1] in _POINT_SET:
            return "capture", (parts[1],)
        return None
    if len(parts) == 2 and parts[0] == "place" and parts[1] in _POINT_SET:
        return "place", (parts[1],)
    if len(parts) == 3 and parts[0] == "move" and parts[1] in _POINT_SET and parts[2] in _POINT_SET:
        return "move", (parts[1], parts[2])
    return None


def _mill_at(board: dict[str, Any], point: str, seat: int) -> bool:
    return any(all(board[q] == seat for q in line) for line in _MILLS_BY_POINT[point])


def _capture_targets(board: dict[str, Any], victim: int) -> list[str]:
    pieces = [p for p in _IDS if board[p] == victim]
    if not pieces:
        return []
    in_mill: set[str] = set()
    for line in _LINES:
        if all(board[q] == victim for q in line):
            in_mill.update(line)
    if all(p in in_mill for p in pieces):
        return pieces
    return [p for p in pieces if p not in in_mill]


def _legal_for_board(
    board: dict[str, Any],
    stock: list[int],
    current_seat: int,
    pending_capture: bool,
    phase: str,
) -> list[str]:
    if pending_capture:
        victim = 1 - current_seat
        return [f"[capture {p}]" for p in _capture_targets(board, victim)]

    empty = [p for p in _IDS if board[p] is None]
    if phase == "placing":
        if stock[current_seat] <= 0:
            return []
        return [f"[place {p}]" for p in empty]

    own = [p for p in _IDS if board[p] == current_seat]
    if len(own) <= FLY_THRESHOLD:
        # 飞子阶段：可落到任意空点（标准规则：恰好 3 枚及以下时；少于 3 已判负）。
        return [f"[move {p} {q}]" for p in own for q in empty]
    out: list[str] = []
    for p in own:
        for q in _ADJ[p]:
            if board[q] is None:
                out.append(f"[move {p} {q}]")
    return out


def _render_board(board: dict[str, Any], stock: list[int], seats: list[str]) -> str:
    """用 7×7 字符画给 LLM/日志一个直观局面（O=座位0，X=座位1，·=空）。"""
    grid = [[" " for _ in range(7)] for _ in range(7)]
    for pid, r, c in _POINTS:
        value = board.get(pid)
        grid[r][c] = "." if value is None else ("O" if value == 0 else "X")
    lines = ["Nine Men's Morris board (O=seat 0, X=seat 1; lines connect ring / spokes):"]
    for row in grid:
        lines.append(" ".join(row))
    lines.append(f"Stock: seat0={stock[0]} seat1={stock[1]} | Seats: 0={seats[0]}, 1={seats[1]}")
    return "\n".join(lines)


class NineMensMorris:
    game_id = "nine-mens-morris"
    player_range = (2, 2)
    max_turns = MAX_PLIES
    label = "直棋"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 2:
            raise ValueError("nine-mens-morris 需要两名选手")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "board": {pid: None for pid in _IDS},
            "stock": [STONES_PER_PLAYER, STONES_PER_PLAYER],
            "phase": "placing",
            "currentSeat": 0,
            "pendingCapture": False,
            "lastMove": None,
            "quietPlies": 0,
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

    def _legal(self, state: dict[str, Any]) -> list[str]:
        if state["finished"]:
            return []
        return _legal_for_board(
            state["board"], state["stock"], state["currentSeat"], state["pendingCapture"], state["phase"]
        )

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        return self._legal(state)

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        public = self.public_state(state)
        gs = public["gameState"]
        return {
            "you": player,
            "opponent": _opponent_name(state, player),
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "history": [dict(item) for item in state["history"]],
            "yourSeat": seat,
            "phase": state["phase"],
            "yourStock": state["stock"][seat],
            "yourOnBoard": _on_board(state["board"], seat),
            "pendingCapture": state["pendingCapture"],
            "observations": [
                _render_board(state["board"], state["stock"], state["seats"])
                + f"\nPhase: {state['phase']}"
                + (" — you must capture an opponent piece." if state["pendingCapture"] else "")
            ],
            "gameState": gs,
        }

    # ---- 公开状态 ----

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        flying = [
            state["stock"][seat] == 0 and _on_board(state["board"], seat) <= FLY_THRESHOLD
            for seat in (0, 1)
        ]
        gs = {
            "points": [{"id": pid, "row": r, "col": c} for pid, r, c in _POINTS],
            "board": {pid: state["board"][pid] for pid in _IDS},
            "edges": [list(edge) for edge in _EDGES],
            "mills": [list(line) for line in _LINES],
            "phase": state["phase"],
            "pendingCapture": bool(state["pendingCapture"]),
            "stock": list(state["stock"]),
            "onBoard": [_on_board(state["board"], 0), _on_board(state["board"], 1)],
            "flying": flying,
            "lastMove": dict(state["lastMove"]) if state["lastMove"] else None,
            "quietPlies": state["quietPlies"],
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
            "phase": state["phase"],
        }

    # ---- 动作 ----

    def _forfeit(self, state: dict[str, Any], player: PlayerId) -> MoveResult:
        next_state = copy.deepcopy(state)
        seat = self._seat_of(state, player)
        next_state["finished"] = True
        next_state["phase"] = "over"
        next_state["winnerSeat"] = 1 - seat
        next_state["winner"] = _seat_player(state, 1 - seat)
        next_state["endReason"] = "弃权"
        return legal_result(
            self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})]
        )

    def _finish_winner(self, state: dict[str, Any], winner_seat: int, reason: str) -> None:
        state["finished"] = True
        state["phase"] = "over"
        state["pendingCapture"] = False
        state["winnerSeat"] = winner_seat
        state["winner"] = _seat_player(state, winner_seat)
        state["endReason"] = reason

    def _finish_draw(self, state: dict[str, Any], reason: str) -> None:
        state["finished"] = True
        state["phase"] = "over"
        state["pendingCapture"] = False
        state["winnerSeat"] = None
        state["winner"] = None
        state["endReason"] = reason

    def _after_turn_resolution(self, state: dict[str, Any], moved_seat: int) -> None:
        """换成对方行动前，统一下判负/换阶段/无路可走/和棋。"""
        # 一方棋子耗尽（只在布子结束后才按 <3 判负）：在布子阶段有棋子库存就不算。
        for seat in (0, 1):
            if state["stock"][seat] == 0 and _on_board(state["board"], seat) < FLY_THRESHOLD:
                self._finish_winner(state, 1 - seat, f"座位 {seat} 棋子不足 3 枚")
                return
        if state["stock"][0] == 0 and state["stock"][1] == 0 and state["phase"] == "placing":
            state["phase"] = "moving"
            state["quietPlies"] = 0
        if state["turnIndex"] >= MAX_PLIES:
            self._finish_draw(state, "达到手数上限，判和")
            return
        next_seat = state["currentSeat"]
        if state["phase"] == "moving" and state["quietPlies"] >= QUIET_DRAW_PLIES:
            self._finish_draw(state, "连续 60 个走子回合无吃子，判和")
            return
        if not _legal_for_board(state["board"], state["stock"], next_seat, False, state["phase"]):
            self._finish_winner(state, 1 - next_seat, f"座位 {next_seat} 无路可走")

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard
        if move.kind == "forfeit":
            return self._forfeit(state, player)

        parsed = _parse_move(move.value, state["board"], state["pendingCapture"])
        if parsed is None:
            hint = "[capture a1]" if state["pendingCapture"] else "[place a1] / [move a1 a4]"
            return MoveResult(legal=False, reason=f"动作格式应为 {hint}", retryable=True)
        action, args = parsed
        seat = state["currentSeat"]
        if f"[{action} {' '.join(args)}]" not in set(self._legal(state)):
            return MoveResult(legal=False, reason="这一步不合法（位置被占、不相邻或不能吃该子）", retryable=True)

        next_state = copy.deepcopy(state)
        board = next_state["board"]
        history_item: dict[str, Any] = {"by": player, "kind": "move", "value": f"[{action} {' '.join(args)}]", "seat": seat}
        captured: str | None = None
        mill = False

        if action == "place":
            point = args[0]
            board[point] = seat
            next_state["stock"][seat] -= 1
            mill = _mill_at(board, point, seat)
            next_state["lastMove"] = {"seat": seat, "action": "place", "point": point, "from": None, "to": point, "captured": None, "mill": mill}
        elif action == "move":
            src, dst = args
            board[dst] = seat
            board[src] = None
            mill = _mill_at(board, dst, seat)
            next_state["lastMove"] = {"seat": seat, "action": "move", "point": dst, "from": src, "to": dst, "captured": None, "mill": mill}
        else:  # capture
            target = args[0]
            captured = target
            board[target] = None
            next_state["pendingCapture"] = False
            last = next_state["lastMove"] or {"seat": seat}
            last = {**last, "seat": seat, "captured": target}
            next_state["lastMove"] = last

        if action == "capture":
            # 吃完才真正换手；吃子重置静默计数。
            next_state["quietPlies"] = 0
            next_state["currentSeat"] = 1 - seat
            history_item["captured"] = captured
            next_state["history"].append(history_item)
            next_state["turnIndex"] += 1
            self._after_turn_resolution(next_state, seat)
            return legal_result(
                self.public_state,
                next_state,
                [AppliedEffect(kind="action", detail={"action": history_item["value"], "captured": captured})],
            )

        if mill:
            next_state["pendingCapture"] = True
            next_state["phase"] = "capturing"
            next_state["history"].append(history_item)
            next_state["turnIndex"] += 1
            if next_state["turnIndex"] >= MAX_PLIES:
                self._finish_draw(next_state, "达到手数上限，判和")
            # 成三后同一位选手继续走吃子手，不换座位。
            return legal_result(
                self.public_state,
                next_state,
                [AppliedEffect(kind="action", detail={"action": history_item["value"], "mill": True})],
            )

        # 未成三：换人。布子阶段结束会切到走子阶段。
        if action == "move" and next_state["phase"] == "moving":
            next_state["quietPlies"] += 1
        next_state["phase"] = "moving" if next_state["stock"][0] == 0 and next_state["stock"][1] == 0 else "placing"
        next_state["currentSeat"] = 1 - seat
        next_state["history"].append(history_item)
        next_state["turnIndex"] += 1
        self._after_turn_resolution(next_state, seat)
        return legal_result(
            self.public_state,
            next_state,
            [AppliedEffect(kind="action", detail={"action": history_item["value"]})],
        )

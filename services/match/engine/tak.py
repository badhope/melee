"""Tak · 4×4 双人确定性引擎（对标 TextArena Tak-v0 的官方参数）。

TextArena 上游 ``Tak-v0`` 在胜局调用 ``set_winner(player_ids=…)`` 时抛
TypeError，且 ``_is_valid_movement`` 没校验直线/堆叠上限/顺序，不能直接接。
这里按标准 Tak 4×4 规则重写一份纯函数引擎：

- 4×4 棋盘，每位选手 15 枚平石（可平放 F 或立成墙 W）+ 1 枚顶石 C。
- 每手可 **放置** 一枚棋子到空格（F/W 消耗 1 枚平石，C 消耗 1 枚顶石），
  或从己方顶子所在的格 **搬运** 顶部连续若干子（≤4 枚，堆高上限 4）沿
  一条直线走 1–4 格，每格至少放下 1 枚，依次分堆。
- 搬运时经过/落到的格子顶子不能是墙 W 或顶石 C；例外：最后一步只放下
  1 枚己方顶石 C 时可以压在墙 W 上，把墙压平（变成墙主人的平石 F）。
- 道路：己方顶子为 F 或 C 的格子四邻接连通上下两条对边或左右两条对边即胜。
  若一步让双方都出现道路，按"走子方先达成"判走子方胜。

动作格式：``[place r c F|W|C]`` / ``[move r c D n1 n2 …]``（D ∈ N/S/E/W）。
状态完全公开，无隐藏信息；apply 不修改旧 state。
"""

from __future__ import annotations

import copy
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result

BOARD_SIZE = 4
STONES = 15
CAPSTONES = 1
STACK_LIMIT = 4
CARRY_LIMIT = 4
MAX_PLIES = 160
DIRS: dict[str, tuple[int, int]] = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}

_COMPOSITIONS: dict[tuple[int, int], list[tuple[int, ...]]] = {}


def _compositions(total: int, parts: int) -> list[tuple[int, ...]]:
    """正整数有序拆分：total 拆成 parts 个 ≥1 的整数（结果缓存）。"""
    key = (total, parts)
    if key in _COMPOSITIONS:
        return _COMPOSITIONS[key]
    out: list[tuple[int, ...]] = []

    def walk(remain: int, left: int, prefix: tuple[int, ...]) -> None:
        if left == 1:
            if remain >= 1:
                out.append(prefix + (remain,))
            return
        for take in range(1, remain - left + 2):
            walk(remain - take, left - 1, prefix + (take,))

    walk(total, parts, ())
    _COMPOSITIONS[key] = out
    return out


def _seat_player(state: dict[str, Any], seat: int) -> str:
    return state["seats"][seat]


def _opponent_name(state: dict[str, Any], player: PlayerId) -> str:
    return next((p for p in state["players"] if p != player), player)


def _top_owner(piece: str) -> int:
    return int(piece[-1])


def _top_type(piece: str) -> str:
    return piece[0]


def _path(size: int, r: int, c: int, direction: str) -> list[tuple[int, int]]:
    dr, dc = DIRS[direction]
    out: list[tuple[int, int]] = []
    cr, cc = r + dr, c + dc
    while 0 <= cr < size and 0 <= cc < size:
        out.append((cr, cc))
        cr += dr
        cc += dc
    return out


def _validate_move_tail(
    board: list[list[list[str]]],
    path: list[tuple[int, int]],
    carried: list[str],
    counts: tuple[int, ...],
) -> bool:
    """校验一串分堆是否可落在 path[0..k-1]（carried 为自底向上的被搬子）。"""
    if sum(counts) != len(carried) or any(n < 1 for n in counts):
        return False
    remaining = list(carried)
    last_index = len(counts) - 1
    for index, (r, c) in enumerate(path[: len(counts)]):
        drop_count = counts[index]
        group = remaining[:drop_count]
        remaining = remaining[drop_count:]
        dest = board[r][c]
        height = len(dest)
        if dest:
            top = dest[-1]
            top_type = _top_type(top)
            if top_type == "C":
                return False
            if top_type == "W":
                # 只有最后一步、只落一枚顶石，才能压平墙。
                if index != last_index or drop_count != 1 or _top_type(group[0]) != "C":
                    return False
            if height + drop_count > STACK_LIMIT:
                return False
        elif drop_count > STACK_LIMIT:
            return False
    return True


def _legal_for_state(state: dict[str, Any]) -> list[str]:
    if state["finished"]:
        return []
    seat = state["currentSeat"]
    size = state["size"]
    board = state["board"]
    reserve = state["reserves"][seat]
    out: list[str] = []

    # 1) 放置
    for r in range(size):
        for c in range(size):
            if board[r][c]:
                continue
            if reserve["stones"] > 0:
                out.append(f"[place {r} {c} F]")
                out.append(f"[place {r} {c} W]")
            if reserve["capstones"] > 0:
                out.append(f"[place {r} {c} C]")

    # 2) 搬运：只从顶子是己方棋子的格子出发
    for sr in range(size):
        for sc in range(size):
            stack = board[sr][sc]
            if not stack or _top_owner(stack[-1]) != seat:
                continue
            for direction in "NSEW":
                path = _path(size, sr, sc, direction)
                if not path:
                    continue
                max_total = min(len(stack), CARRY_LIMIT, len(path))
                for total in range(1, max_total + 1):
                    carried = stack[-total:]
                    for parts in range(1, min(total, len(path)) + 1):
                        for counts in _compositions(total, parts):
                            if not _validate_move_tail(board, path, carried, counts):
                                continue
                            tail = " ".join(str(n) for n in counts)
                            out.append(f"[move {sr} {sc} {direction} {tail}]")
    return out


def _has_road(board: list[list[list[str]]], seat: int, size: int) -> list[list[int]]:
    """返回一条道路的格子坐标列表（找不到返回 []）。先查上下对边，再查左右对边。"""
    def owned(r: int, c: int) -> bool:
        cell = board[r][c]
        return bool(cell) and _top_owner(cell[-1]) == seat and _top_type(cell[-1]) in {"F", "C"}

    def bfs(starts: list[tuple[int, int]], goal) -> list[list[int]]:
        from collections import deque

        queue: deque[tuple[int, int]] = deque()
        parent: dict[tuple[int, int], tuple[int, int] | None] = {}
        for start in starts:
            if owned(*start):
                queue.append(start)
                parent[start] = None
        goal_cell: tuple[int, int] | None = None
        while queue:
            r, c = queue.popleft()
            if goal(r, c):
                goal_cell = (r, c)
                break
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < size and 0 <= nc < size and (nr, nc) not in parent and owned(nr, nc):
                    parent[(nr, nc)] = (r, c)
                    queue.append((nr, nc))
        if goal_cell is None:
            return []
        path_out: list[list[int]] = []
        cursor: tuple[int, int] | None = goal_cell
        while cursor is not None:
            path_out.append([cursor[0], cursor[1]])
            cursor = parent[cursor]
        path_out.reverse()
        return path_out

    vertical = bfs([(0, c) for c in range(size)], lambda r, c: r == size - 1)
    if vertical:
        return vertical
    return bfs([(r, 0) for r in range(size)], lambda r, c: c == size - 1)


def _render_board(state: dict[str, Any]) -> str:
    size = state["size"]
    lines = ["Tak 4x4 board (stacks listed bottom->top; F=flat, W=wall, C=capstone; last digit=seat):"]
    for r in range(size):
        cells = []
        for c in range(size):
            stack = state["board"][r][c]
            cells.append("/".join(stack) if stack else ".")
        lines.append(f"  r{r}: " + " | ".join(f"{cell:<15}" for cell in cells))
    for seat in (0, 1):
        res = state["reserves"][seat]
        lines.append(f"Seat {seat} ({state['seats'][seat]}): stones={res['stones']} capstones={res['capstones']}")
    return "\n".join(lines)


def _parse_canonical(value: str, size: int) -> tuple[str, tuple[Any, ...]] | None:
    text = str(value or "").strip().strip("[]").strip()
    parts = text.split()
    if not parts:
        return None
    kind = parts[0].lower()
    if kind == "place":
        if len(parts) != 4:
            return None
        try:
            r, c = int(parts[1]), int(parts[2])
        except ValueError:
            return None
        piece = parts[3].upper()
        if piece not in {"F", "W", "C"} or not (0 <= r < size and 0 <= c < size):
            return None
        return "place", (r, c, piece)
    if kind == "move":
        if len(parts) < 5:
            return None
        try:
            sr, sc = int(parts[1]), int(parts[2])
            counts = tuple(int(x) for x in parts[4:])
        except ValueError:
            return None
        direction = parts[3].upper()
        if direction not in DIRS or not (0 <= sr < size and 0 <= sc < size):
            return None
        if any(n < 1 for n in counts):
            return None
        return "move", (sr, sc, direction, counts)
    return None


def _canonical(kind: str, args: tuple[Any, ...]) -> str:
    if kind == "place":
        r, c, piece = args
        return f"[place {r} {c} {piece}]"
    sr, sc, direction, counts = args
    return f"[move {sr} {sc} {direction} {' '.join(str(n) for n in counts)}]"


class Tak:
    game_id = "tak"
    player_range = (2, 2)
    max_turns = MAX_PLIES
    label = "Tak"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if len(players) != 2:
            raise ValueError("tak 需要两名选手")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        size = BOARD_SIZE
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "size": size,
            "board": [[[] for _ in range(size)] for _ in range(size)],
            "reserves": [
                {"stones": STONES, "capstones": CAPSTONES},
                {"stones": STONES, "capstones": CAPSTONES},
            ],
            "currentSeat": 0,
            "lastMove": None,
            "winningRoad": [],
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
        return _legal_for_state(state)

    def _seat_of(self, state: dict[str, Any], player: PlayerId) -> int:
        return state["seats"].index(player)

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        res = state["reserves"][seat]
        return {
            "you": player,
            "opponent": _opponent_name(state, player),
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "history": [dict(item) for item in state["history"]],
            "yourSeat": seat,
            "yourStones": res["stones"],
            "yourCapstones": res["capstones"],
            "gameState": self.public_state(state)["gameState"],
            "observations": [
                _render_board(state)
                + f"\nYou are seat {seat}; reserve stones={res['stones']} capstones={res['capstones']}."
            ],
        }

    # ---- 公开状态 ----

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        size = state["size"]
        gs = {
            "size": size,
            "board": [[list(state["board"][r][c]) for c in range(size)] for r in range(size)],
            "reserves": [
                {"stones": state["reserves"][s]["stones"], "capstones": state["reserves"][s]["capstones"]}
                for s in (0, 1)
            ],
            "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
            "winningRoad": [list(cell) for cell in state["winningRoad"]],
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

    def _finish_winner(self, state: dict[str, Any], winner_seat: int, reason: str, road: list[list[int]] | None = None) -> None:
        state["finished"] = True
        state["winnerSeat"] = winner_seat
        state["winner"] = _seat_player(state, winner_seat)
        state["endReason"] = reason
        if road is not None:
            state["winningRoad"] = [list(cell) for cell in road]

    def _finish_draw(self, state: dict[str, Any], reason: str) -> None:
        state["finished"] = True
        state["winnerSeat"] = None
        state["winner"] = None
        state["endReason"] = reason

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard
        if move.kind == "forfeit":
            return self._forfeit(state, player)

        parsed = _parse_canonical(move.value, state["size"])
        if parsed is None:
            return MoveResult(
                legal=False,
                reason="动作格式应为 [place r c F|W|C] 或 [move r c N|S|E|W n1 …]",
                retryable=True,
            )
        kind, args = parsed
        value = _canonical(kind, args)
        if value not in set(_legal_for_state(state)):
            return MoveResult(legal=False, reason="这一步不合法（占位、库存、邻接/直线、堆高或压墙条件不符）", retryable=True)

        next_state = copy.deepcopy(state)
        seat = state["currentSeat"]
        size = state["size"]
        board = next_state["board"]

        if kind == "place":
            r, c, piece = args
            board[r][c].append(f"{piece}{seat}")
            if piece == "C":
                next_state["reserves"][seat]["capstones"] -= 1
            else:
                next_state["reserves"][seat]["stones"] -= 1
            next_state["lastMove"] = {
                "seat": seat, "kind": "place", "piece": piece,
                "from": None, "to": [[r, c]], "counts": [],
            }
        else:
            sr, sc, direction, counts = args
            stack = board[sr][sc]
            total = sum(counts)
            carried = stack[-total:]
            board[sr][sc] = stack[:-total]
            path = _path(size, sr, sc, direction)
            destinations: list[list[int]] = []
            remaining = list(carried)
            for index, drop_count in enumerate(counts):
                r, c = path[index]
                group = remaining[:drop_count]
                remaining = remaining[drop_count:]
                dest = board[r][c]
                if dest and _top_type(dest[-1]) == "W" and drop_count == 1 and _top_type(group[0]) == "C":
                    # 顶石压平墙：墙变回墙主人的平石，顶石落在其上。
                    dest[-1] = "F" + dest[-1][-1]
                dest.extend(group)
                destinations.append([r, c])
            top_piece = _top_type(board[destinations[-1][0]][destinations[-1][1]][-1])
            next_state["lastMove"] = {
                "seat": seat, "kind": "move", "piece": top_piece,
                "from": [sr, sc], "to": destinations, "counts": list(counts),
            }

        next_state["turnIndex"] += 1
        next_state["history"].append(
            {"by": player, "kind": "move", "value": value, "seat": seat}
        )

        mover_road = _has_road(board, seat, size)
        opp_road = _has_road(board, 1 - seat, size)
        if mover_road or opp_road:
            winner_seat = seat if mover_road else 1 - seat
            road = mover_road or opp_road
            self._finish_winner(
                next_state, winner_seat,
                "连成道路" if winner_seat == seat else "走子后对手连成道路",
                road,
            )
            return legal_result(
                self.public_state, next_state,
                [AppliedEffect(kind="action", detail={"action": value, "road": True})],
            )

        if next_state["turnIndex"] >= MAX_PLIES:
            self._finish_draw(next_state, "达到手数上限，判和")
            return legal_result(
                self.public_state, next_state,
                [AppliedEffect(kind="action", detail={"action": value})],
            )

        next_state["currentSeat"] = 1 - seat
        if not _legal_for_state(next_state):
            self._finish_winner(next_state, seat, "对手无合法动作")
        return legal_result(
            self.public_state, next_state,
            [AppliedEffect(kind="action", detail={"action": value})],
        )

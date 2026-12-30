"""Settlers of Catan · 2–4 人紧凑确定性引擎（19 格标准岛）。

规则：
- 19 个六边形地形（森林/牧场/麦田/丘陵/山地/沙漠），数字 token 由 seed 确定；
  2–4 名选手按 seed 排座。
- 开局蛇形布点：每人依次建 1 个定居点（``[settle 顶点]``）和 1 条相邻道路
  （``[road 边]``），共两轮；定居点遵守距离规则，第二个定居点立刻获得相邻资源。
- 主回合：``[roll]`` 掷两枚确定性骰子（由 seed 与回合数哈希得出，非随机状态）；
  非 7 点时相邻定居点/城市产出资源（城市双倍），7 点时当前玩家用 ``[robber 地形]``
  移动强盗并封锁该地形。
- 行动阶段可 ``[road 边]``（木材+砖）、``[settle 顶点]``（木砖麦羊）、
  ``[city 顶点]``（麦×2+矿，定居点升级）、``[bank 给出 获得]``（4:1 银行兑换）、``[end]``。
- 先到 10 胜利点（定居点 1、城市 2）获胜；达到 160 回合上限按胜利点数结算。

动作里的顶点/边编号来自公开状态 ``vertices`` / ``edges``；apply 不使用随机数。
"""

from __future__ import annotations

import copy
import hashlib
from typing import Any

from .base import AppliedEffect, Move, MoveResult, PlayerId, legal_result

TERRAINS = ("forest", "pasture", "fields", "hills", "mountains", "desert")
RESOURCE_OF = {"forest": "wood", "pasture": "wool", "fields": "grain", "hills": "brick", "mountains": "ore"}
RESOURCES = ("wood", "brick", "wool", "grain", "ore")
_COSTS = {
    "road": {"wood": 1, "brick": 1},
    "settle": {"wood": 1, "brick": 1, "wool": 1, "grain": 1},
    "city": {"grain": 2, "ore": 3},
}
_TERRAIN_LABELS = {"forest": "F", "pasture": "P", "fields": "G", "hills": "H", "mountains": "M", "desert": "D"}
_TILE_COUNTS = [("forest", 4), ("pasture", 4), ("fields", 4), ("hills", 3), ("mountains", 3), ("desert", 1)]
_NUMBERS = [2, 3, 3, 4, 4, 5, 5, 6, 6, 8, 8, 9, 9, 10, 10, 11, 11, 12]
_DIRS = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))
MAX_ROUNDS = 160


def _coords() -> list[tuple[int, int]]:
    out = []
    for q in range(-2, 3):
        lo = max(-2, -q - 2)
        hi = min(2, -q + 2)
        for r in range(lo, hi + 1):
            out.append((q, r))
    return out


def _build_topology() -> dict[str, Any]:
    coords = _coords()
    index = {coord: i for i, coord in enumerate(coords)}
    # 顶点用「三个相邻六边形轴坐标」的规范三元组作键（边界角也带虚拟邻格，
    # 因此同一个角从相邻真实六边形计算会得到完全相同的键），标准 19 格岛得到 54 顶点。
    corner_keys: list[list[tuple[int, ...]]] = []
    vertex_map: dict[tuple[tuple[int, int], ...], int] = {}
    vertex_hexes: list[list[int]] = []
    for q, r in coords:
        corners = []
        for side in range(6):
            triple = [(q, r)]
            for d in (side, (side + 1) % 6):
                nq, nr = q + _DIRS[d][0], r + _DIRS[d][1]
                triple.append((nq, nr))
            key = tuple(sorted(triple))
            if key not in vertex_map:
                vertex_map[key] = len(vertex_map)
                vertex_hexes.append(sorted(index[c] for c in key if c in index))
            corners.append(vertex_map[key])
        corner_keys.append(corners)
    vertices = [
        {"id": i, "hexes": vertex_hexes[i], "adjacent": []}
        for i in range(len(vertex_map))
    ]
    edge_map: dict[tuple[int, int], int] = {}
    edges: list[dict[str, Any]] = []
    for h in range(len(coords)):
        for side in range(6):
            a = corner_keys[h][(side - 1) % 6]
            b = corner_keys[h][side]
            key = (min(a, b), max(a, b))
            if key not in edge_map:
                edge_map[key] = len(edges)
                edges.append({"id": edge_map[key], "v": [key[0], key[1]]})
    for edge in edges:
        a, b = edge["v"]
        vertices[a]["adjacent"].append(b)
        vertices[b]["adjacent"].append(a)
    for vertex in vertices:
        vertex["adjacent"].sort()
    hex_corners = corner_keys
    hex_edges = [[edge_map[(min(corner_keys[h][(s - 1) % 6], corner_keys[h][s]), max(corner_keys[h][(s - 1) % 6], corner_keys[h][s]))] for s in range(6)] for h in range(len(coords))]
    return {
        "coords": coords,
        "hex_corners": hex_corners,
        "hex_edges": hex_edges,
        "vertices": vertices,
        "edges": edges,
        "vertex_edges": [sorted(e["id"] for e in edges if v["id"] in e["v"]) for v in vertices],
    }


_TOPO = _build_topology()
HEX_COUNT = len(_TOPO["coords"])
VERTEX_COUNT = len(_TOPO["vertices"])
EDGE_COUNT = len(_TOPO["edges"])
_HEX_CORNERS = _TOPO["hex_corners"]
_HEX_EDGES = _TOPO["hex_edges"]
_VERTICES = _TOPO["vertices"]
_EDGES = _TOPO["edges"]
_VERTEX_EDGES = _TOPO["vertex_edges"]


def _dice(seed: int, turn: int) -> tuple[int, int]:
    digest = hashlib.sha256(f"catan:{seed}:{turn}".encode()).digest()
    return digest[0] % 6 + 1, digest[1] % 6 + 1


def _shuffled(items: list[Any], seed: int, tag: str) -> list[Any]:
    # 不用全局/实例 random，保证 init 完全确定且互不影响；按哈希键排序。
    return sorted(items, key=lambda item: hashlib.sha256(f"{tag}:{seed}:{item}".encode()).hexdigest())


def _parse(value: str) -> list[str]:
    return str(value or "").strip().strip("[]").strip().replace(",", " ").split()


def _board_tokens(state: dict[str, Any]) -> list[list[str]]:
    # 3/4/5/4/3 行铺成 5×5（首尾补空），给通用 2D/3D 网格一个直观的岛屿视图。
    rows = [3, 4, 5, 4, 3]
    cells = []
    h = 0
    for count in rows:
        row = []
        for _ in range(count):
            hex_ = state["hexes"][h]
            label = _TERRAIN_LABELS[hex_["terrain"]]
            token = f"{label}{hex_['number']}" if hex_["number"] else label
            if hex_["robber"]:
                token = f"*{token}"
            row.append(token)
            h += 1
        cells.append(row)
    for r, row in enumerate(cells):
        pad = rows[r]
        cells[r] = [""] * ((5 - pad) // 2) + row + [""] * (5 - pad - (5 - pad) // 2)
    return cells


def _render(state: dict[str, Any], seat: int) -> str:
    lines = ["Settlers of Catan 19-hex board (F=forest wood, P=pasture wool, G=fields grain, H=hills brick, M=mountains ore, D=desert, * = robber):"]
    for row in _board_tokens(state):
        lines.append("  " + " ".join(cell or " . " for cell in row))
    me = state["playerStates"][seat]
    gift = ", ".join(f"{k}={me['resources'][k]}" for k in RESOURCES)
    lines.append(f"You are seat {seat} ({state['seats'][seat]}), VP={me['vp']}, resources: {gift}.")
    lines.append("Setup: [settle vertex] then [road edge]. Main: [roll], [robber hex], [road edge], [settle vertex], [city vertex], [bank give get], [end].")
    return "\n".join(lines)


class Catan:
    game_id = "catan"
    player_range = (2, 4)
    max_turns = 400
    label = "卡坦岛"

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        if not (2 <= len(players) <= 4):
            raise ValueError("catan 需要 2–4 名选手")
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]
        terrain_pool: list[str] = []
        for terrain, count in _TILE_COUNTS:
            terrain_pool.extend([terrain] * count)
        terrain_pool = _shuffled(terrain_pool, seed, "terrain")
        numbers = _shuffled(list(_NUMBERS), seed, "numbers")
        hexes = []
        number_index = 0
        for i, terrain in enumerate(terrain_pool):
            number = 0
            if terrain != "desert":
                number = numbers[number_index]
                number_index += 1
            hexes.append({"id": i, "coord": list(_TOPO["coords"][i]), "terrain": terrain, "number": number, "robber": terrain == "desert"})
        queue = []
        n = len(seats)
        for rnd in range(2):
            order = list(range(n)) if rnd == 0 else list(reversed(range(n)))
            queue.extend(order)
        return {
            "game_id": self.game_id,
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "hexes": hexes,
            "playerStates": [
                {"seat": s, "player": seats[s], "resources": {k: 0 for k in RESOURCES}, "roads": [], "settlements": [], "cities": [], "vp": 0}
                for s in range(n)
            ],
            "currentSeat": 0,
            "setupQueue": queue,
            "setupRoad": False,
            "phase": "setup",
            "dice": None,
            "turnIndex": 0,
            "round": 0,
            "lastMove": None,
            "history": [],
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

    # ---- 规则查询 ----

    def _valid_settle_vertices(self, state: dict[str, Any], seat: int) -> list[int]:
        owned = set()
        for p in state["playerStates"]:
            owned.update(p["settlements"])
            owned.update(p["cities"])
        out = []
        for vertex in _VERTICES:
            vid = vertex["id"]
            if vid in owned:
                continue
            if any(n in owned for n in vertex["adjacent"]):
                continue
            out.append(vid)
        return out

    def _valid_road_edges(self, state: dict[str, Any], seat: int, *, must_touch: set[int] | None = None) -> list[int]:
        used = {e for p in state["playerStates"] for e in p["roads"]}
        me = state["playerStates"][seat]
        anchors = set(me["settlements"]) | set(me["cities"]) | {v for e in me["roads"] for v in _EDGES[e]["v"]}
        if must_touch is not None:
            anchors &= must_touch
        out = []
        for edge in _EDGES:
            eid = edge["id"]
            if eid in used:
                continue
            if any(v in anchors for v in edge["v"]):
                out.append(eid)
        return out

    def _valid_cities(self, state: dict[str, Any], seat: int) -> list[int]:
        return list(state["playerStates"][seat]["settlements"])

    def _can_pay(self, state: dict[str, Any], seat: int, cost: dict[str, int]) -> bool:
        res = state["playerStates"][seat]["resources"]
        return all(res[k] >= amount for k, amount in cost.items())

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        if state["finished"] or player != self.current_player(state):
            return []
        seat = state["currentSeat"]
        me = state["playerStates"][seat]
        if state["phase"] == "setup":
            if state["setupRoad"]:
                last = state.get("lastSettlement")
                edges = self._valid_road_edges(state, seat, must_touch={last} if last is not None else set())
                return [f"[road {e}]" for e in edges]
            return [f"[settle {v}]" for v in self._valid_settle_vertices(state, seat)]
        if state["phase"] == "roll":
            return ["[roll]"]
        if state["phase"] == "robber":
            return [f"[robber {h['id']}]" for h in state["hexes"] if not h["robber"]]
        moves: list[str] = []
        if self._can_pay(state, seat, _COSTS["road"]):
            moves.extend(f"[road {e}]" for e in self._valid_road_edges(state, seat))
        if self._can_pay(state, seat, _COSTS["settle"]):
            network = set(me["settlements"]) | set(me["cities"]) | {v for e in me["roads"] for v in _EDGES[e]["v"]}
            moves.extend(f"[settle {v}]" for v in self._valid_settle_vertices(state, seat) if v in network)
        if self._can_pay(state, seat, _COSTS["city"]):
            moves.extend(f"[city {v}]" for v in self._valid_cities(state, seat))
        for give in RESOURCES:
            if me["resources"][give] >= 4:
                for get in RESOURCES:
                    if get != give:
                        moves.append(f"[bank {give} {get}]")
        moves.append("[end]")
        return moves

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        if player not in state["players"]:
            raise KeyError(f"unknown player {player}")
        seat = self._seat_of(state, player)
        public = self.public_state(state)
        return {
            "you": player,
            "isYourTurn": self.current_player(state) == player,
            "turnIndex": state["turnIndex"],
            "yourSeat": seat,
            "gameState": public["gameState"],
            "players": copy.deepcopy(public["players"]),
            "history": [dict(item) for item in state["history"]],
            "observations": [_render(state, seat) + f"\nMove {state['turnIndex'] + 1}."],
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        gs = {
            "rows": 5,
            "cols": 5,
            "board": _board_tokens(state),
            "hexes": copy.deepcopy(state["hexes"]),
            "vertices": [{"id": v["id"], "hexes": v["hexes"], "adjacent": v["adjacent"]} for v in _VERTICES],
            "edges": [{"id": e["id"], "v": e["v"]} for e in _EDGES],
            "robber": next((h["id"] for h in state["hexes"] if h["robber"]), None),
            "dice": list(state["dice"]) if state["dice"] else None,
            "lastMove": copy.deepcopy(state["lastMove"]) if state["lastMove"] else None,
            "moveCount": state["turnIndex"],
        }
        return {
            "gameState": gs,
            "players": [
                {
                    "seat": p["seat"],
                    "player": p["player"],
                    "resources": dict(p["resources"]),
                    "roads": list(p["roads"]),
                    "settlements": list(p["settlements"]),
                    "cities": list(p["cities"]),
                    "vp": p["vp"],
                }
                for p in state["playerStates"]
            ],
            "finished": state["finished"],
            "winner": state["winner"],
            "endReason": state["endReason"],
            "seats": list(state["seats"]),
            "turnIndex": state["turnIndex"],
            "currentPlayer": self.current_player(state),
            "history": [dict(item) for item in state["history"]],
            "phase": state["phase"],
        }

    def _produce(self, state: dict[str, Any], number: int) -> None:
        for hex_ in state["hexes"]:
            if hex_["robber"] or hex_["number"] != number:
                continue
            resource = RESOURCE_OF[hex_["terrain"]]
            for p in state["playerStates"]:
                if any(v in _HEX_CORNERS[hex_["id"]] for v in p["settlements"]):
                    p["resources"][resource] += 1
                if any(v in _HEX_CORNERS[hex_["id"]] for v in p["cities"]):
                    p["resources"][resource] += 2

    def _grant_initial(self, state: dict[str, Any], seat: int, vertex: int) -> None:
        res = state["playerStates"][seat]["resources"]
        for h in _VERTICES[vertex]["hexes"]:
            terrain = state["hexes"][h]["terrain"]
            if terrain != "desert":
                res[RESOURCE_OF[terrain]] += 1

    def _finish(self, state: dict[str, Any], winner_seat: int | None, reason: str) -> None:
        state["finished"] = True
        state["winnerSeat"] = winner_seat
        state["winner"] = state["seats"][winner_seat] if winner_seat is not None else None
        state["endReason"] = reason

    def _after_action(self, next_state: dict[str, Any], seat: int, action: str, detail: dict[str, Any]) -> MoveResult:
        next_state["lastMove"] = {"seat": seat, "action": action}
        next_state["history"].append({"by": next_state["seats"][seat], "kind": "action", "value": action, "seat": seat})
        next_state["turnIndex"] += 1
        if next_state["playerStates"][seat]["vp"] >= 10:
            self._finish(next_state, seat, "率先达到 10 胜利点")
        elif next_state["round"] >= MAX_ROUNDS or next_state["turnIndex"] >= self.max_turns:
            best = max(p["vp"] for p in next_state["playerStates"])
            leaders = [p["seat"] for p in next_state["playerStates"] if p["vp"] == best]
            if len(leaders) == 1:
                self._finish(next_state, leaders[0], f"达到回合上限，胜利点 {best} 最高")
            else:
                self._finish(next_state, None, f"达到回合上限，胜利点并列 {best}")
        return legal_result(self.public_state, next_state, [AppliedEffect(kind="action", detail={"action": action, **detail})])

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        seat = self._seat_of(state, player) if player in state["players"] else -1
        if state["finished"]:
            return MoveResult(legal=False, reason="对局已结束", retryable=False)
        if player != self.current_player(state):
            return MoveResult(legal=False, reason=f"现在轮到 {self.current_player(state)}", retryable=False)
        if move.kind == "forfeit":
            next_state = copy.deepcopy(state)
            self._finish(next_state, (seat + 1) % len(state["seats"]), "弃权")
            return legal_result(self.public_state, next_state, [AppliedEffect(kind="forfeit", detail={"by": player})])
        parts = _parse(move.value)
        if not parts:
            return MoveResult(legal=False, reason="动作不能为空", retryable=True)
        op = parts[0]
        next_state = copy.deepcopy(state)

        if state["phase"] == "setup":
            if op == "settle" and not state["setupRoad"] and len(parts) == 2 and parts[1].isdigit():
                vertex = int(parts[1])
                if vertex not in self._valid_settle_vertices(state, seat):
                    return MoveResult(legal=False, reason="该顶点不符合距离规则或已被占用", retryable=True)
                me = next_state["playerStates"][seat]
                me["settlements"].append(vertex)
                me["vp"] += 1
                self._grant_initial(next_state, seat, vertex)
                next_state["setupRoad"] = True
                next_state["lastSettlement"] = vertex
                return self._after_action(next_state, seat, f"[settle {vertex}]", {"vp": me["vp"]})
            if op == "road" and state["setupRoad"] and len(parts) == 2 and parts[1].isdigit():
                edge = int(parts[1])
                allowed = self._valid_road_edges(state, seat, must_touch={state.get("lastSettlement")})
                if edge not in allowed:
                    return MoveResult(legal=False, reason="道路必须紧邻刚建好的定居点", retryable=True)
                next_state["playerStates"][seat]["roads"].append(edge)
                next_state["setupRoad"] = False
                next_state["lastSettlement"] = None
                queue = next_state["setupQueue"][1:]
                next_state["setupQueue"] = queue
                if not queue:
                    next_state["phase"] = "roll"
                    next_state["currentSeat"] = 0
                else:
                    next_state["currentSeat"] = queue[0]
                return self._after_action(next_state, seat, f"[road {edge}]", {})
            return MoveResult(legal=False, reason="开局阶段请先 [settle 顶点] 再 [road 边]", retryable=True)

        if state["phase"] == "roll":
            if op != "roll" or len(parts) != 1:
                return MoveResult(legal=False, reason="行动阶段请先 [roll]", retryable=True)
            d1, d2 = _dice(state["seed"], state["turnIndex"])
            total = d1 + d2
            next_state["dice"] = [d1, d2]
            if total == 7:
                next_state["phase"] = "robber"
                return self._after_action(next_state, seat, "[roll]", {"dice": [d1, d2], "total": total})
            self._produce(next_state, total)
            next_state["phase"] = "action"
            return self._after_action(next_state, seat, "[roll]", {"dice": [d1, d2], "total": total})

        if state["phase"] == "robber":
            if op != "robber" or len(parts) != 2 or not parts[1].isdigit():
                return MoveResult(legal=False, reason="掷出 7 后请用 [robber 地形] 移动强盗", retryable=True)
            hid = int(parts[1])
            if not (0 <= hid < HEX_COUNT) or next_state["hexes"][hid]["robber"]:
                return MoveResult(legal=False, reason="强盗必须移动到另一个地形", retryable=True)
            for hex_ in next_state["hexes"]:
                hex_["robber"] = hex_["id"] == hid
            next_state["phase"] = "action"
            return self._after_action(next_state, seat, f"[robber {hid}]", {"robber": hid})

        if op == "end" and len(parts) == 1:
            next_state["phase"] = "roll"
            next_state["dice"] = None
            next_state["currentSeat"] = (seat + 1) % len(state["seats"])
            if next_state["currentSeat"] == 0:
                next_state["round"] += 1
            return self._after_action(next_state, seat, "[end]", {})

        me = next_state["playerStates"][seat]
        if op == "road" and len(parts) == 2 and parts[1].isdigit() and self._can_pay(state, seat, _COSTS["road"]):
            edge = int(parts[1])
            if edge not in self._valid_road_edges(state, seat):
                return MoveResult(legal=False, reason="道路必须接在己方道路/定居点旁且该边为空", retryable=True)
            for k, amount in _COSTS["road"].items():
                me["resources"][k] -= amount
            me["roads"].append(edge)
            return self._after_action(next_state, seat, f"[road {edge}]", {})
        if op == "settle" and len(parts) == 2 and parts[1].isdigit() and self._can_pay(state, seat, _COSTS["settle"]):
            vertex = int(parts[1])
            if vertex not in self._valid_settle_vertices(state, seat):
                return MoveResult(legal=False, reason="该顶点不符合距离规则或已被占用", retryable=True)
            # 必须与己方网络相连：顶点出现在己方道路端点或己方定居点。
            network = set(me["settlements"]) | set(me["cities"]) | {v for e in me["roads"] for v in _EDGES[e]["v"]}
            if vertex not in network:
                return MoveResult(legal=False, reason="定居点必须建在己方道路网上", retryable=True)
            for k, amount in _COSTS["settle"].items():
                me["resources"][k] -= amount
            me["settlements"].append(vertex)
            me["vp"] += 1
            return self._after_action(next_state, seat, f"[settle {vertex}]", {"vp": me["vp"]})
        if op == "city" and len(parts) == 2 and parts[1].isdigit() and self._can_pay(state, seat, _COSTS["city"]):
            vertex = int(parts[1])
            if vertex not in me["settlements"]:
                return MoveResult(legal=False, reason="只能升级自己的定居点", retryable=True)
            for k, amount in _COSTS["city"].items():
                me["resources"][k] -= amount
            me["settlements"].remove(vertex)
            me["cities"].append(vertex)
            me["vp"] += 1
            return self._after_action(next_state, seat, f"[city {vertex}]", {"vp": me["vp"]})
        if op == "bank" and len(parts) == 3 and parts[1] in RESOURCES and parts[2] in RESOURCES and parts[1] != parts[2]:
            give, get = parts[1], parts[2]
            if me["resources"][give] < 4:
                return MoveResult(legal=False, reason="银行兑换需要 4 个同类资源", retryable=True)
            me["resources"][give] -= 4
            me["resources"][get] += 1
            return self._after_action(next_state, seat, f"[bank {give} {get}]", {})
        return MoveResult(legal=False, reason="未知或资源不足的行动", retryable=True)

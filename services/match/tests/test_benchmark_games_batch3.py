"""Benchmark Arena 第三批（1.17.0）：点格棋 / 直棋 / Tak 原生确定性引擎。

这三个赛制不依赖 TextArena，是本仓内置的纯函数规则引擎。测试锁死：
注册与目录状态、随机种子确定性、默认脚本选手可零非法终局、公开状态可
JSON 序列化，以及各自最容易被写错的核心规则（补格连走、成三吃子/飞子、
Tak 堆叠/压墙/道路）。
"""

from __future__ import annotations

import copy
import json

import pytest

from services.match.agents.scripted import BoardAgent
from services.match.engine import registry
from services.match.engine.base import Move
from services.match.engine.dots_and_boxes import DotsAndBoxes
from services.match.engine.nine_mens_morris import (
    _ADJ,
    _IDS,
    _LINES,
    NineMensMorris,
    _capture_targets,
)
from services.match.engine.tak import Tak, _has_road

BATCH3 = ("dots-and-boxes", "nine-mens-morris", "tak")
BENCHMARK = {
    "dots-and-boxes": "Kaggle Game Arena",
    "nine-mens-morris": "Kaggle Game Arena",
    "tak": "TextArena",
}


@pytest.mark.parametrize("game_id", BATCH3)
def test_batch3_games_are_registered_with_provenance(game_id):
    assert game_id in registry.available()
    entry = next(item for item in registry.catalog() if item["gameId"] == game_id)
    assert entry["source"] == "builtin"
    assert entry["benchmark"] == BENCHMARK[game_id]
    assert entry["family"] == "strategy"
    assert entry["players"] == [2, 2]


def test_live_games_match_registry_and_catalogue():
    from services.match import benchmarks

    assert len(registry.available()) >= 32  # 33 with TextArena installed
    data = benchmarks.catalog()
    assert data["liveGames"] == len(registry.available())
    live = {
        item.get("gameId")
        for source in data["sources"]
        for item in source["games"]
        if item["status"] == "live"
    }
    for game_id in BATCH3:
        assert game_id in live


@pytest.mark.parametrize("game_id", BATCH3)
def test_batch3_default_agent_finishes_and_public_state_is_json(game_id):
    game = registry.get(game_id)
    for seed in (13, 7):
        state = game.init(seed=seed, players=["A", "B"], config={})
        agents = {p: BoardAgent(p, game_id, lang="zh") for p in ("A", "B")}
        for _ in range(max(300, game.max_turns) + 20):
            if state["finished"]:
                break
            player = game.current_player(state)
            assert player is not None
            legal = game.legal_moves(state, player)
            assert legal, f"{game_id} 非终局却无合法动作"
            output = agents[player].act(game.observe(state, player), legal)
            result = game.apply(state, player, output.move)
            assert result.legal, f"{game_id} 非法动作 {output.move}：{result.reason}"
            json.dumps(result.public_state, ensure_ascii=False)
            state = result.next_state
        assert state["finished"] is True, f"{game_id} 未终局"
        assert state["winner"] in (None, "A", "B")


@pytest.mark.parametrize("game_id", BATCH3)
def test_batch3_init_is_seed_deterministic_and_seat_fair(game_id):
    game = registry.get(game_id)
    first = game.init(seed=1, players=["A", "B"], config={})
    second = game.init(seed=1, players=["A", "B"], config={})
    third = game.init(seed=2, players=["A", "B"], config={})
    assert first["seats"] == second["seats"]
    assert first["seats"] != third["seats"]
    assert sorted(first["seats"]) == ["A", "B"]
    assert game.public_state(first)["seats"] == first["seats"]


# ---------------------------------------------------------------- Dots and Boxes


def test_dots_completing_box_scores_and_keeps_turn():
    game = DotsAndBoxes()
    state = game.init(seed=0, players=["A", "B"], config={"boardSize": 2})
    assert game.public_state(state)["gameState"]["totalEdges"] == 12
    for expected in ("A", "B", "A", "B"):
        assert game.current_player(state) == expected
        move = ("[H 0 0]", "[V 0 0]", "[H 1 0]", "[V 0 1]")[state["turnIndex"]]
        result = game.apply(state, expected, Move("guess", move))
        assert result.legal, result.reason
        state = result.next_state
    # B 补完左上格，得 1 分，并且仍然轮到 B。
    assert state["scores"] == [0, 1]
    assert state["boxes"][0][0] == 1
    assert game.current_player(state) == "B"
    # 已画过的边不能再画；不该轮到 A 时 A 不能动。
    assert not game.apply(state, "A", Move("guess", "[H 0 1]")).legal
    assert not game.apply(state, "B", Move("guess", "[H 0 0]")).legal
    assert not game.apply(state, "B", Move("guess", "[H 9 9]")).legal
    # 重复走旧 state 不影响原局面（纯函数）。
    assert state["h"][0][0] == 0


def test_dots_double_box_scores_two_and_keeps_turn():
    game = DotsAndBoxes()
    state = game.init(seed=0, players=["A", "B"], config={"boardSize": 2})
    # 构造中间横边 [H 1 1] 补完上下两个格子（(0,1) 与 (1,1)）的局面。
    state = copy.deepcopy(state)
    state["currentSeat"] = 1
    # 上格 (0,1) 除了底边 H1 1 以外的三条边；下格 (1,1) 除了顶边 H1 1 以外三条边。
    state["h"][0][1] = 0
    state["v"][0][1] = 0
    state["v"][0][2] = 0
    state["h"][2][1] = 0
    state["v"][1][1] = 0
    state["v"][1][2] = 0
    result = game.apply(state, "B", Move("guess", "[H 1 1]"))
    assert result.legal, result.reason
    nxt = result.next_state
    assert nxt["scores"] == [0, 2]
    assert nxt["boxes"][0][1] == 1 and nxt["boxes"][1][1] == 1
    assert nxt["lastBoxes"] == [[0, 1], [1, 1]]
    assert game.current_player(nxt) == "B"  # 双格同样连走
    assert len(game.legal_moves(nxt, "B")) == 5


def test_dots_finishes_and_tied_or_winner_is_correct():
    game = DotsAndBoxes()
    state = game.init(seed=0, players=["A", "B"], config={"boardSize": 2})
    while not state["finished"]:
        player = game.current_player(state)
        legal = game.legal_moves(state, player)
        if len(legal) == 1:
            # 最后一条边：直接补完可能产生赢家或平局。
            pass
        result = game.apply(state, player, Move("guess", legal[-1]))
        assert result.legal
        state = result.next_state
    gs = game.public_state(state)["gameState"]
    assert gs["movesLeft"] == 0
    assert sum(gs["scores"]) == 4
    assert sum(1 for row in gs["boxes"] for cell in row if cell is not None) == 4
    if gs["scores"][0] == gs["scores"][1]:
        assert state["winner"] is None and "平局" in state["endReason"]
    else:
        assert state["winner"] in ("A", "B")


# ---------------------------------------------------------------- Nine Men's Morris


def test_nine_mens_board_shape_and_initial_legal_moves():
    assert len(_IDS) == 24 and len(_LINES) == 16
    assert all(len(_ADJ[p]) in (2, 3, 4) for p in _IDS)
    game = NineMensMorris()
    state = game.init(seed=0, players=["A", "B"], config={})
    gs = game.public_state(state)["gameState"]
    assert len(gs["points"]) == 24 and len(gs["edges"]) == 32 and len(gs["mills"]) == 16
    assert gs["stock"] == [9, 9] and gs["onBoard"] == [0, 0]
    legal = game.legal_moves(state, "A")
    assert len(legal) == 24 and "[place a1]" in legal and "[place g7]" in legal
    assert game.legal_moves(state, "B") == []


def test_nine_mens_mill_requires_capture_and_can_remove_only_non_mill_piece():
    game = NineMensMorris()
    state = game.init(seed=0, players=["A", "B"], config={})
    # A: a1 d1，B: b2 f4，A: g1 成横三连；B 的 d2 不在三连里。
    script = [("A", "[place a1]"), ("B", "[place b2]"), ("A", "[place d1]"),
              ("B", "[place d2]"), ("A", "[place g1]")]
    for player, mv in script:
        assert game.current_player(state) == player
        result = game.apply(state, player, Move("guess", mv))
        assert result.legal, result.reason
        state = result.next_state
    assert state["pendingCapture"] is True and state["phase"] == "capturing"
    assert game.current_player(state) == "A"
    captures = game.legal_moves(state, "A")
    assert "[capture b2]" in captures and "[capture d2]" in captures
    # 普通走子不能绕过吃子阶段。
    assert not game.apply(state, "A", Move("guess", "[place c3]")).legal
    result = game.apply(state, "A", Move("guess", "[capture d2]"))
    assert result.legal
    state = result.next_state
    assert state["board"]["d2"] is None
    assert state["pendingCapture"] is False and game.current_player(state) == "B"

    # B 摆出 b2-d2-f2 三连 + 另一个非三连棋子 f4；A 成三只能吃 f4。
    board = {pid: None for pid in _IDS}
    for pid in ("b2", "d2", "f2"):
        board[pid] = 1
    board["f4"] = 1
    assert _capture_targets(board, 1) == ["f4"]
    # 若对手所有棋子都在三连里，则三连子可以被吃。
    board_only_mill = {pid: None for pid in _IDS}
    for pid in ("b2", "d2", "f2"):
        board_only_mill[pid] = 1
    assert _capture_targets(board_only_mill, 1) == ["b2", "d2", "f2"]


def test_nine_mens_flying_allows_any_empty_point():
    game = NineMensMorris()
    state = game.init(seed=0, players=["A", "B"], config={})
    state = copy.deepcopy(state)
    state["stock"] = [0, 0]
    state["phase"] = "moving"
    state["currentSeat"] = 0
    for pid in ("a1", "d1", "g1"):
        state["board"][pid] = 0
    for pid in ("a7", "d7", "g7"):
        state["board"][pid] = 1
    legal = game.legal_moves(state, "A")
    # 3 枚棋子 × 18 个空点 = 54。
    assert len(legal) == 54
    assert "[move a1 g4]" in legal and "[move a1 a4]" in legal


def test_nine_mens_no_block_capture_and_fewer_than_three_ends():
    game = NineMensMorris()
    state = game.init(seed=0, players=["A", "B"], config={})
    state = copy.deepcopy(state)
    state["stock"] = [0, 0]
    state["phase"] = "capturing"
    state["pendingCapture"] = True
    state["currentSeat"] = 0
    for pid in ("a1", "d1", "g1"):
        state["board"][pid] = 0
    state["board"]["b2"] = 1
    state["board"]["f4"] = 1
    state["lastMove"] = {"seat": 0, "action": "place", "point": "g1", "from": None, "to": "g1", "captured": None, "mill": True}
    assert set(game.legal_moves(state, "A")) == {"[capture b2]", "[capture f4]"}
    result = game.apply(state, "A", Move("guess", "[capture b2]"))
    assert result.legal
    nxt = result.next_state
    # B 只剩 1 枚（<3）且库存为 0，立即判负。
    assert nxt["finished"] is True and nxt["winner"] == "A"
    assert "不足 3 枚" in nxt["endReason"]


# ---------------------------------------------------------------- Tak


def test_tak_initial_placements_and_reserves():
    game = Tak()
    state = game.init(seed=0, players=["A", "B"], config={})
    legal = game.legal_moves(state, "A")
    assert len(legal) == 48  # 16 个空格 × (F/W/C)
    assert "[place 0 0 F]" in legal and "[place 3 3 W]" in legal and "[place 1 2 C]" in legal
    result = game.apply(state, "A", Move("guess", "[place 1 2 C]"))
    assert result.legal
    nxt = result.next_state
    assert nxt["board"][1][2] == ["C0"]
    assert nxt["reserves"][0] == {"stones": 15, "capstones": 0}
    assert game.current_player(nxt) == "B"
    assert not game.apply(nxt, "B", Move("guess", "[place 1 2 F]")).legal  # 已占用
    # 顶石用完后只能出 F/W，共 15 个空格 × 2。
    legal_b = game.legal_moves(nxt, "B")
    assert "[place 0 0 C]" in legal_b
    assert sum(1 for mv in legal_b if mv.endswith(" C]")) == 15  # 15 个空格可放顶石


def test_tak_wall_blocks_road_and_capstone_flattens_wall():
    game = Tak()
    # 道路判定：col0 三枚 F0 + 墙 W1 在第 4 行 → 没有道路；把墙压平后俯视连通。
    board = [[[] for _ in range(4)] for _ in range(4)]
    for r in range(3):
        board[r][0] = ["F0"]
    board[3][0] = ["W1"]
    assert _has_road(board, 0, 4) == []
    board[3][0] = ["F1"]
    assert _has_road(board, 1, 4) == []  # 只有一枚 F1，不构成道路
    board[3][0] = ["F0"]
    road = _has_road(board, 0, 4)
    assert [c for _, c in road] == [0, 0, 0, 0] and len(road) == 4

    # 顶石 C0 在 (3,0) 压平 (3,1) 的墙 W1。
    state = game.init(seed=0, players=["A", "B"], config={})
    state = copy.deepcopy(state)
    state["board"][3][0] = ["F0", "C0"]  # 顶子是 C0，源堆高 2
    state["board"][3][1] = ["F1", "W1"]
    state["currentSeat"] = 0
    legal = game.legal_moves(state, "A")
    assert "[move 3 0 E 1]" in legal  # 只搬顶石 C0，落到相邻墙
    result = game.apply(state, "A", Move("guess", "[move 3 0 E 1]"))
    assert result.legal, result.reason
    nxt = result.next_state
    assert nxt["board"][3][0] == ["F0"]
    assert nxt["board"][3][1] == ["F1", "F1", "C0"]  # 墙 W1 被压平为 F1，C0 落在其上
    # 非顶石的普通棋子不能压墙。
    state2 = copy.deepcopy(state)
    state2["board"][3][0] = ["F0"]  # 没有 C0
    assert "[move 3 0 E 1]" not in game.legal_moves(state2, "A")


def test_tak_carry_distributes_top_groups_in_order_and_respects_cap():
    game = Tak()
    state = game.init(seed=0, players=["A", "B"], config={})
    state = copy.deepcopy(state)
    state["board"][0][0] = ["F1", "F0", "F0"]  # 自底向上；顶子归 A
    state["currentSeat"] = 0
    legal = game.legal_moves(state, "A")
    assert "[move 0 0 E 2 1]" in legal
    result = game.apply(state, "A", Move("guess", "[move 0 0 E 2 1]"))
    assert result.legal, result.reason
    nxt = result.next_state
    assert nxt["board"][0][0] == []
    assert nxt["board"][0][1] == ["F1", "F0"]  # 先放下被搬子底部的 F1，再放 F0
    assert nxt["board"][0][2] == ["F0"]
    assert nxt["lastMove"]["to"] == [[0, 1], [0, 2]]
    assert game.current_player(nxt) == "B"

    # 堆高上限 4：目的地已有 3 枚时不能一次搬 2 枚；搬 1 枚到第 4 层可以。
    capped = copy.deepcopy(state)
    capped["board"][0][1] = ["F1", "W1", "F1"]
    legal_full = game.legal_moves(capped, "A")
    assert "[move 0 0 E 2]" not in legal_full
    assert "[move 0 0 E 1]" in legal_full
    assert "[move 0 0 E 2 1]" not in legal_full


def test_tak_completes_road_and_ends_game():
    game = Tak()
    state = game.init(seed=0, players=["A", "B"], config={})
    state = copy.deepcopy(state)
    state["board"][0][2] = ["F0"]
    state["board"][1][2] = ["F0"]
    state["board"][2][2] = ["F0"]
    state["currentSeat"] = 0
    result = game.apply(state, "A", Move("guess", "[place 3 2 F]"))
    assert result.legal, result.reason
    nxt = result.next_state
    assert nxt["finished"] is True
    assert nxt["winner"] == "A"
    assert nxt["endReason"] == "连成道路"
    assert nxt["winningRoad"] == [[0, 2], [1, 2], [2, 2], [3, 2]]
    assert game.legal_moves(nxt, "B") == []
    assert not game.apply(nxt, "B", Move("guess", "[place 0 0 F]")).legal


def test_tak_occupies_moves_are_rejected_and_old_state_untouched():
    game = Tak()
    state = game.init(seed=0, players=["A", "B"], config={})
    state = copy.deepcopy(state)
    state["board"][0][0] = ["F1", "F0"]
    state["currentSeat"] = 1
    snapshot = copy.deepcopy(state)
    # B 搬不动 A 顶上的格子。
    assert not game.apply(state, "B", Move("guess", "[move 0 0 E 1]")).legal
    # A 不在回合内，不能动。
    assert not game.apply(state, "A", Move("guess", "[move 0 0 E 1]")).legal
    assert not game.apply(state, "B", Move("guess", "[place 0 1 Q]")).legal
    # 直线外/超堆叠的伪造动作被拒绝。
    state["currentSeat"] = 0
    before = copy.deepcopy(state)
    for bogus in ("[move 0 0 N 1]", "[move 0 0 E 1 1 1]", "[move 0 0 E 0]", "[move 0 0 E 2 2 1]"):
        assert not game.apply(state, "A", Move("guess", bogus)).legal, bogus
    assert state == before
    assert snapshot["board"][0][0] == ["F1", "F0"]  # 旧状态未被改动

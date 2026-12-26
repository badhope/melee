"""Benchmark Arena 第四批（1.18.0）：Clobber / Five in a Row / Chess Openings。"""

from __future__ import annotations

import copy
import json

import pytest

from services.match.agents.scripted import BoardAgent
from services.match.engine import registry
from services.match.engine import textarena_adapter as adapter
from services.match.engine.base import Move
from services.match.engine.chess_openings import OPENINGS, opening_for
from services.match.engine.clobber import COLS, ROWS, Clobber, _counts
from services.match.engine.five_in_a_row import FiveInARow

BATCH4 = ("clobber", "five-in-a-row", "chess-openings")
requires_textarena = pytest.mark.skipif(not adapter.is_available(), reason="未安装 textarena")


@pytest.mark.parametrize("game_id", BATCH4)
def test_batch4_games_are_registered_with_provenance(game_id):
    if game_id == "chess-openings" and not adapter.is_available():
        pytest.skip("chess-openings 依赖 TextArena Chess-v0")
    assert game_id in registry.available()
    entry = next(item for item in registry.catalog() if item["gameId"] == game_id)
    assert entry["benchmark"] == "Kaggle Game Arena"
    assert entry["players"] == [2, 2]
    expected_source = "textarena" if game_id == "chess-openings" else "builtin"
    assert entry["source"] == expected_source


def test_live_catalogue_tracks_available_games():
    from services.match import benchmarks

    expected = 34 if adapter.is_available() else 33
    assert len(registry.available()) == expected
    data = benchmarks.catalog()
    assert data["liveGames"] == expected == len(registry.available())
    live = {
        item.get("gameId")
        for source in data["sources"]
        for item in source["games"]
        if item["status"] == "live"
    }
    for game_id in BATCH4:
        if game_id == "chess-openings" and not adapter.is_available():
            continue
        assert game_id in live


@pytest.mark.parametrize("game_id", BATCH4)
def test_batch4_default_agent_finishes_without_illegal_moves(game_id):
    if game_id == "chess-openings" and not adapter.is_available():
        pytest.skip("chess-openings 依赖 TextArena")
    game = registry.get(game_id)
    seeds = (13,) if game_id == "chess-openings" else (13, 7)
    for seed in seeds:
        state = game.init(seed=seed, players=["A", "B"], config={})
        agents = {p: BoardAgent(p, game_id, lang="zh") for p in ("A", "B")}
        for _ in range(max(400, game.max_turns) + 20):
            if state["finished"]:
                break
            player = game.current_player(state)
            legal = game.legal_moves(state, player)
            assert legal
            output = agents[player].act(game.observe(state, player), legal)
            result = game.apply(state, player, output.move)
            assert result.legal, f"{game_id} 非法动作 {output.move}：{result.reason}"
            json.dumps(result.public_state, ensure_ascii=False)
            state = result.next_state
        assert state["finished"] is True
        assert state["winner"] in (None, "A", "B")


# ---------------------------------------------------------------- Clobber


def test_clobber_initial_board_and_49_opening_captures():
    assert ROWS == 6 and COLS == 5
    game = Clobber()
    state = game.init(seed=0, players=["A", "B"], config={})
    gs = game.public_state(state)["gameState"]
    assert gs["rows"] == 6 and gs["cols"] == 5
    assert gs["pieces"] == [15, 15]
    assert gs["board"][0][0] == "X" and gs["board"][0][1] == "O"
    assert _counts(state["board"]) == [15, 15]
    legal = game.legal_moves(state, "A")
    # 5×6 棋盘相邻边数 = 6×4 + 5×5 = 49，白方开局 49 种吃法。
    assert len(legal) == 49
    assert "[0 0 0 1]" in legal and "[0 0 1 0]" in legal
    # 不能吃斜向、空格或己方棋子。
    assert not game.apply(state, "A", Move("guess", "[0 0 1 1]")).legal
    assert not game.apply(state, "A", Move("guess", "[0 0 0 2]")).legal
    assert not game.apply(state, "A", Move("guess", "[0 0 2 0]")).legal
    assert not game.apply(state, "B", Move("guess", "[0 0 0 1]")).legal


def test_clobber_capture_removes_target_and_ends_when_no_moves():
    game = Clobber()
    state = game.init(seed=0, players=["A", "B"], config={})
    before_black = _counts(state["board"])[1]
    result = game.apply(state, "A", Move("guess", "[0 0 0 1]"))
    assert result.legal, result.reason
    nxt = result.next_state
    assert nxt["board"][0][0] == ""
    assert nxt["board"][0][1] == "X"
    assert _counts(nxt["board"]) == [15, before_black - 1]
    assert nxt["lastMove"] == {"seat": 0, "from": [0, 0], "to": [0, 1], "captured": "O"}
    assert game.current_player(nxt) == "B"
    # 原 state 不被修改（纯函数）。
    assert state["board"][0][0] == "X" and state["board"][0][1] == "O"

    # 构造黑方没有可吃棋子的局面：只有两个被隔开的 X，黑 O 无相邻 X。
    end = copy.deepcopy(nxt)
    end["board"] = [["" for _ in range(COLS)] for _ in range(ROWS)]
    end["board"][0][0] = "X"
    end["board"][0][1] = "X"
    end["board"][5][4] = "O"
    end["currentSeat"] = 1
    assert game.legal_moves(end, "B") == []
    # 直接调用结算路径：A 走一步后让 B 无路可走。
    end["board"][0][2] = "O"
    end["currentSeat"] = 0
    result = game.apply(end, "A", Move("guess", "[0 1 0 2]"))
    assert result.legal, result.reason
    assert result.next_state["finished"] is True
    assert result.next_state["winner"] == "A"
    assert "没有可吃" in result.next_state["endReason"]


def test_clobber_rejects_malformed_moves_forfeits_and_reports_unknown_viewer():
    game = Clobber()
    with pytest.raises(ValueError):
        game.init(seed=0, players=["A"], config={})
    state = game.init(seed=0, players=["A", "B"], config={})
    with pytest.raises(KeyError):
        game.observe(state, "ghost")
    for bad in ("[0 0 0]", "[a b c d]", "[0 0 9 9]"):
        result = game.apply(state, "A", Move("guess", bad))
        assert not result.legal and "动作格式" in result.reason
    forfeited = game.apply(state, "A", Move("forfeit", ""))
    assert forfeited.legal, forfeited.reason
    assert forfeited.next_state["finished"] is True
    assert forfeited.next_state["winner"] == "B"
    assert game.legal_moves(forfeited.next_state, "A") == []
    assert game.current_player(forfeited.next_state) is None


# ---------------------------------------------------------------- Five in a Row


def test_five_in_a_row_board_shape_and_moves():
    game = FiveInARow()
    state = game.init(seed=0, players=["A", "B"], config={})
    gs = game.public_state(state)["gameState"]
    assert gs["rows"] == 10 and gs["cols"] == 9
    assert len(gs["board"]) == 10 and all(len(row) == 9 for row in gs["board"])
    assert len(game.legal_moves(state, "A")) == 90
    assert "[0 0]" in game.legal_moves(state, "A") and "[9 8]" in game.legal_moves(state, "A")
    assert not game.apply(state, "A", Move("guess", "[9 8 1]")).legal
    assert not game.apply(state, "A", Move("guess", "[10 0]")).legal
    assert not game.apply(state, "B", Move("guess", "[0 0]")).legal
    result = game.apply(state, "A", Move("guess", "[4 4]"))
    assert result.legal and result.next_state["board"][4][4] == "X"
    assert game.current_player(result.next_state) == "B"
    assert not game.apply(result.next_state, "B", Move("guess", "[4 4]")).legal  # 占用格


def test_five_in_a_row_horizontal_vertical_diagonal_wins():
    game = FiveInARow()
    state = game.init(seed=0, players=["A", "B"], config={})
    # 横向：X 连 (4,0)..(4,4)，O 的棋子放在别处不挡路。
    for index, (x_cell, o_cell) in enumerate([
        ((4, 0), (0, 0)), ((4, 1), (0, 1)), ((4, 2), (0, 2)), ((4, 3), (0, 3)), ((4, 4), (0, 4)),
    ]):
        assert game.current_player(state) == "A"
        result = game.apply(state, "A", Move("guess", f"[{x_cell[0]} {x_cell[1]}]"))
        assert result.legal
        state = result.next_state
        if index < 4:
            result = game.apply(state, "B", Move("guess", f"[{o_cell[0]} {o_cell[1]}]"))
            assert result.legal
            state = result.next_state
    assert state["finished"] and state["winner"] == "A"
    assert "五子连珠" in state["endReason"]
    assert state["winLine"] == [[4, 0], [4, 1], [4, 2], [4, 3], [4, 4]]

    # 对角线 + 六连（>=5 也算）：直接构造局面验证 _winning_line 方向。
    from services.match.engine.five_in_a_row import _winning_line

    board = [["" for _ in range(9)] for _ in range(10)]
    for i in range(6):
        board[1 + i][1 + i] = "O"
    line = _winning_line(board, 4, 4, 1)
    assert len(line) == 6 and line[0] == [1, 1] and line[-1] == [6, 6]
    board2 = [["" for _ in range(9)] for _ in range(10)]
    for i in range(5):
        board2[i][7] = "X"
    assert len(_winning_line(board2, 0, 7, 0)) == 5


def test_five_in_a_row_deterministic_and_pure():
    game = FiveInARow()
    first = game.init(seed=4, players=["A", "B"], config={})
    second = game.init(seed=4, players=["A", "B"], config={})
    assert first["seats"] == second["seats"]
    result = game.apply(first, "A", Move("guess", "[2 3]"))
    assert result.legal
    assert first["board"][2][3] == ""  # 旧 state 未被改
    assert result.next_state["board"][2][3] == "X"


# ---------------------------------------------------------------- Chess Openings


@requires_textarena
def test_chess_openings_has_20_legal_two_ply_openings():
    assert len(OPENINGS) == 20
    seen_start = set()
    for opening in OPENINGS:
        assert len(opening["moves"]) == 2
        assert opening["moves"][0] != opening["moves"][1]
        seen_start.add(opening["moves"][0])
    assert len(seen_start) == 4  # e4 / d4 / c4 / Nf3 四类白方首着
    assert opening_for(0)["name"] == OPENINGS[0]["name"]
    assert opening_for(21)["name"] == OPENINGS[1]["name"]

    game = registry.get("chess-openings")
    for seed in range(20):
        state = game.init(seed=seed, players=["A", "B"], config={})
        public = game.public_state(state)["gameState"]
        assert public["opening"] == OPENINGS[seed]["name"]
        assert public["openingMoves"] == OPENINGS[seed]["moves"]
        assert public["turn"] == "white"
        assert len(public["board"]) == 8 and sum(1 for row in public["board"] for cell in row if cell) == 32
        # 开局两 ply 后局面不再是初始 FEN。
        assert public["fen"].split()[1] == "w"
        assert public["fen"].split()[3] != "-" or public["fen"].split()[0] != "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"
        current = game.current_player(state)
        assert current == state["seats"][0]
        legal = game.legal_moves(state, current)
        assert legal
        result = game.apply(state, current, Move("guess", legal[0]))
        assert result.legal, result.reason
        assert result.next_state["turnIndex"] == 1


@requires_textarena
def test_chess_openings_seed_selects_distinct_openings_and_observation():
    game = registry.get("chess-openings")
    a = game.public_state(game.init(seed=0, players=["A", "B"], config={}))["gameState"]
    b = game.public_state(game.init(seed=1, players=["A", "B"], config={}))["gameState"]
    assert a["opening"] != b["opening"]
    assert a["fen"] != b["fen"]
    state = game.init(seed=0, players=["A", "B"], config={})
    assert game.observe(state, "A")["observations"]
    assert not game.apply(state, "A", Move("guess", "[e2e5]")).legal

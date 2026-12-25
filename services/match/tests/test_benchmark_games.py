"""1.14.0 Benchmark Arena：七个新赛制的行为锁。

每个赛制都不只测"注册了"：
- 合法动作列表里的每一步都被上游接受（不能给模型幻觉动作）；
- 默认选手能从空局零非法地走到终局；
- 隐藏信息在公开状态和对手观察里都不泄露，终局摊牌才恢复；
- 公共状态可以 JSON 序列化（事件流落库/回放的前提）。
"""

from __future__ import annotations

import json

import pytest

from services.match.agents.llm import LLMAgent, LLMConfig
from services.match.agents.scripted import BoardAgent
from services.match.engine import registry
from services.match.engine import textarena_adapter as adapter
from services.match.engine.base import Move
from services.match.teams import is_known_team
from services.match.tests.support import game_players

requires_textarena = pytest.mark.skipif(
    not adapter.is_available(), reason="未安装 textarena"
)

NEW_GAMES = (
    "chess",
    "texas-holdem",
    "liars-dice",
    "ultimate-tictactoe",
    "lines-of-action",
    "secret-mafia",
    "colonel-blotto",
)


@requires_textarena
@pytest.mark.parametrize("game_id", NEW_GAMES)
def test_new_benchmark_games_are_registered_with_provenance(game_id):
    assert game_id in registry.available()
    entry = next(item for item in registry.catalog() if item["gameId"] == game_id)
    assert entry["source"] == "textarena"
    assert entry["benchmark"] in {"Kaggle Game Arena", "TextArena", "MindGames"}
    assert entry["family"]
    assert len(entry["players"]) == 2


@requires_textarena
@pytest.mark.parametrize("game_id", NEW_GAMES)
def test_benchmark_games_finish_with_default_agent(game_id):
    game = registry.get(game_id)
    players = game_players(game_id)
    state = game.init(seed=13, players=players, config={})
    agent = {p: BoardAgent(p, game_id, lang="zh") for p in players}
    for _ in range(max(300, getattr(game, "max_turns", 200)) + 20):
        if state["finished"]:
            break
        player = game.current_player(state)
        assert player is not None
        obs = game.observe(state, player)
        legal = game.legal_moves(state, player)
        output = agent[player].act(obs, legal)
        result = game.apply(state, player, output.move)
        assert result.legal, f"{game_id} 非法动作 {output.move}：{result.reason}"
        json.dumps(result.public_state, ensure_ascii=False)
        state = result.next_state
    assert state["finished"] is True, f"{game_id} 未终局"
    winner = state.get("winner")
    if game_id == "secret-mafia":
        assert winner in {"mafia", "village"} and is_known_team(winner)
    else:
        assert winner is None or winner in players


@requires_textarena
def test_chess_board_is_unicode_grid_and_illegal_move_rejected():
    game = registry.get("chess")
    state = game.init(seed=2, players=["A", "B"], config={})
    public = game.public_state(state)
    board = public["gameState"]["board"]
    assert len(board) == 8 and all(len(row) == 8 for row in board)
    assert sum(1 for row in board for cell in row if cell) == 32
    assert any(cell in {"♔", "♚"} for row in board for cell in row)
    assert public["gameState"]["fen"]
    json.dumps(public, ensure_ascii=False)

    player = game.current_player(state)
    bad = game.apply(state, player, Move("guess", "[e2e5]"))
    assert not bad.legal
    legal = game.legal_moves(state, player)
    assert legal and all(item.startswith("[") for item in legal)
    assert game.apply(state, player, Move("guess", legal[0])).legal


@requires_textarena
def test_ultimate_tictactoe_forced_micro_board_and_flattened_grid():
    game = registry.get("ultimate-tictactoe")
    state = game.init(seed=2, players=["A", "B"], config={})
    board = game.public_state(state)["gameState"]["board"]
    assert len(board) == 9 and all(len(row) == 9 for row in board)

    first = game.current_player(state)
    legal = game.legal_moves(state, first)
    assert "[4,0]" in legal
    result = game.apply(state, first, Move("guess", "[4,0]"))
    assert result.legal
    state = result.next_state
    # 落在小棋盘的 0 号格 → 对手必须去 0 号小棋盘
    second = game.current_player(state)
    next_moves = game.legal_moves(state, second)
    assert next_moves and all(item.startswith("[0,") for item in next_moves)
    assert not game.apply(state, second, Move("guess", "[8,8]")).legal


@requires_textarena
def test_lines_of_action_rejects_wrong_distance():
    game = registry.get("lines-of-action")
    state = game.init(seed=2, players=["A", "B"], config={})
    player = game.current_player(state)
    # 初始局面 b1 上的 O 有两个方向可走；乱报一个不存在的跳步必须被拒
    legal = game.legal_moves(state, player)
    assert legal
    assert not game.apply(state, player, Move("guess", "[a1a8]")).legal
    assert game.apply(state, player, Move("guess", legal[0])).legal


@requires_textarena
def test_texas_holdem_hides_cards_until_showdown():
    game = registry.get("texas-holdem")
    state = game.init(seed=5, players=["A", "B"], config={})
    public = game.public_state(state)["gameState"]
    assert "player_hands" not in public
    assert "community_cards" not in public
    for player in ("A", "B"):
        seat = game._seat_of(state, player)
        obs = game.observe(state, player)["gameState"]
        assert list(obs["player_hands"]) == [seat], "只能看到自己的底牌"
        assert "community_cards" not in obs
    # 每个对手的观察里只能出现自己的底牌席位
    b_seat = game._seat_of(state, "B")
    assert list(game.observe(state, "B")["gameState"]["player_hands"]) == [b_seat]

    # 弃牌到终局：摊牌后公开状态恢复完整手牌
    for _ in range(80):
        if state["finished"]:
            break
        current = game.current_player(state)
        legal = game.legal_moves(state, current)
        result = game.apply(state, current, Move("guess", "[Fold]" if "[Fold]" in legal else legal[0]))
        assert result.legal
        state = result.next_state
    assert state["finished"] is True
    assert len(game.public_state(state)["gameState"].get("player_hands", {})) == 2


@requires_textarena
def test_liars_dice_keeps_private_rolls_and_enumerates_calls():
    game = registry.get("liars-dice")
    players = ["A", "B", "C", "D"]
    state = game.init(seed=4, players=players, config={})
    assert "dice_rolls" not in game.public_state(state)["gameState"]
    for player in players:
        seat = game._seat_of(state, player)
        rolls = game.observe(state, player)["gameState"]["dice_rolls"]
        assert list(rolls) == [seat]
    current = game.current_player(state)
    legal = game.legal_moves(state, current)
    assert legal and all(item.startswith("[Bid:") for item in legal)
    # 先叫一注，下一个玩家一定能选择开骰
    bid = next(item for item in legal if item.startswith("[Bid: 1,"))
    result = game.apply(state, current, Move("guess", bid))
    assert result.legal
    nxt = game.current_player(result.next_state)
    assert "[Call]" in game.legal_moves(result.next_state, nxt)


@requires_textarena
def test_colonel_blotto_allocations_are_secret_until_round_resolves():
    game = registry.get("colonel-blotto")
    state = game.init(seed=2, players=["A", "B"], config={})
    public = game.public_state(state)["gameState"]
    assert "fields" not in public and "player_states" not in public
    first = game.current_player(state)
    legal = game.legal_moves(state, first)
    assert legal and all(item.startswith("[A") for item in legal)
    result = game.apply(state, first, Move("guess", legal[0]))
    assert result.legal
    state = result.next_state
    second = game.current_player(state)
    # 先手已分配的事实在对手视角不可见（fields / 对方 player_states 都被裁掉）
    obs = game.observe(state, second)["gameState"]
    assert "fields" not in obs
    other_seat = game._seat_of(state, first)
    assert list(obs["player_states"]) == [game._seat_of(state, second)]
    assert other_seat not in obs["player_states"]


@requires_textarena
def test_secret_mafia_roles_votes_and_free_text_channel():
    game = registry.get("secret-mafia")
    players = ["A", "B", "C", "D", "E", "F"]
    state = game.init(seed=3, players=players, config={})
    public = game.public_state(state)["gameState"]
    assert "player_roles" not in public
    assert "votes" not in public
    assert "pending_elimination" not in public

    for player in players:
        seat = game._seat_of(state, player)
        obs = game.observe(state, player)["gameState"]
        assert list(obs["player_roles"]) == [seat], "只能看到自己的身份"
        assert obs["player_roles"][seat] == state["gameState"]["player_roles"][seat]

    # 推进到白天讨论：应开放 freeText，普通文本动作被接受并推进到下一个发言者
    reached = False
    for _ in range(80):
        if state["finished"]:
            break
        current = game.current_player(state)
        observation = game.observe(state, current)
        if observation.get("freeText"):
            reached = True
            assert game.legal_moves(state, current) == []
            result = game.apply(state, current, Move("guess", "我怀疑 3 号，昨晚太安静了。"))
            assert result.legal, result.reason
            state = result.next_state
            break
        legal = game.legal_moves(state, current)
        if not legal:
            break
        result = game.apply(state, current, Move("guess", legal[0]))
        if not result.legal:
            break
        state = result.next_state
    assert reached, "SecretMafia 在 6 人局里应进入白天自由讨论阶段"


@requires_textarena
def test_llm_free_text_prompt_asks_for_json_speech():
    game = registry.get("secret-mafia")
    state = game.init(seed=3, players=["A", "B", "C", "D", "E", "F"], config={})
    # 直接构造一个处于白天讨论的观察（不依赖前几步的随机身份）
    state["gameState"]["phase"] = type(state["gameState"]["phase"]).DAY_DISCUSSION
    current = game.current_player(state)
    obs = game.observe(state, current)
    assert obs.get("freeText") is True
    agent = LLMAgent("A", LLMConfig(base_url="http://127.0.0.1:1", api_key="k", model="m"))
    messages = agent.build_messages(obs, [])
    system = messages[0]["content"]
    assert '"kind":"guess"' in system and "公开发言" in system


def test_benchmark_catalog_separates_live_from_planned():
    """目录里的 live 必须真的能开赛；没做的不能混进 live。"""
    from services.match.benchmarks import catalog

    data = catalog()
    by_id = {source["id"]: source for source in data["sources"]}
    kaggle = {game["name"]: game for game in by_id["kaggle-game-arena"]["games"]}
    assert kaggle["Chess"]["status"] == "live"
    assert kaggle["Heads-Up Poker"]["status"] == "live"
    assert kaggle["Werewolf"]["status"] == "live"
    assert kaggle["Go"]["status"] == "planned"
    live_ids = set(registry.available())
    for source in data["sources"]:
        for game in source["games"]:
            if game["status"] == "live":
                assert game.get("gameId") in live_ids, game
    assert data["liveGames"] == len(live_ids)

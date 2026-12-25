"""1.12 新接入的四个 TextArena 棋类：合法枚举、上游补丁与回合收尾。

这四个赛制的观察里没有 `Available Moves:` 列表，合法动作全靠
`textarena_legal` 的纯函数枚举；上游 0.7.4 在 Checkers / Breakthrough
上还有两处终局漏判。这里把"枚举出来的每一步都真能走""走死对手会结算"
"Checkers 查错对象抛错时不会提前判负"锁成回归测试。
"""

from __future__ import annotations

import copy

import pytest

from services.match import messages
from services.match.engine import registry
from services.match.engine import textarena_adapter as adapter
from services.match.engine import textarena_legal as legal
from services.match.engine.base import Move

requires_textarena = pytest.mark.skipif(
    not adapter.is_available(), reason="未安装 textarena"
)

NEW_GAMES = ("checkers", "breakthrough", "chopsticks", "alquerque")


# ---------- 注册与枚举器 ----------

@requires_textarena
@pytest.mark.parametrize("game_id", NEW_GAMES)
def test_new_games_are_registered_as_two_player_textarena(game_id):
    assert game_id in registry.available()
    spec = adapter.SUPPORTED[game_id]
    assert spec["env"].endswith("-v0")
    assert spec["players"] == (2, 2)
    assert game_id in legal.GENERATORS


def test_stalemate_fixups_all_have_exact_generators():
    """结算补丁只能建立在精确枚举器上：算不出合法动作就判不了“无子可走”。"""
    assert legal.STALEMATE_FIXUPS <= set(legal.GENERATORS)
    assert legal.moves_for("tic-tac-toe", {"board": []}, 0) is None
    assert legal.moves_for("checkers", None, 0) == []  # type: ignore[arg-type]
    assert legal.moves_for("chopsticks", {"hands": "乱写"}, 0) == []


def test_chopsticks_accepts_string_keys_after_json_roundtrip():
    """直播进程里 hands 的键是 int，落盘再读回来会变成 str。"""
    state = {"hands": {"0": [1, 1], "1": [1, 1]}}
    moves = legal.chopsticks_moves(state, 0)
    assert "[attack 0 0]" in moves and "[attack 1 1]" in moves
    assert "[split 0 2]" in moves and "[split 2 0]" in moves
    assert "[split 1 1]" not in moves  # 不改变分配的分拆不合法


@requires_textarena
@pytest.mark.parametrize("game_id", NEW_GAMES)
@pytest.mark.parametrize("seed", [1, 2])
def test_every_enumerated_move_is_accepted_by_the_engine(game_id, seed):
    """枚举器给出的每一步都必须真能落子——提示里不能有幻觉动作。"""
    game = registry.get(game_id)
    state = game.init(seed=seed, players=["A", "B"], config={})
    for ply in range(10):
        if state["finished"]:
            break
        player = game.current_player(state)
        moves = game.legal_moves(state, player)
        assert moves, f"{game_id} 第 {ply} 手没有枚举出动作"
        for value in moves:
            result = game.apply(state, player, Move("guess", value))
            assert result.legal, f"{game_id} seed={seed} ply={ply} 枚举了非法动作 {value}：{result.reason}"
        state = game.apply(state, player, Move("guess", moves[ply % len(moves)])).next_state


@requires_textarena
@pytest.mark.parametrize(
    ("game_id", "bad_move"),
    [
        ("checkers", "[0 1 1 0]"),       # 动的是对方的黑子
        ("breakthrough", "[a7a6]"),      # 动的是对方的黑子
        ("chopsticks", "[split 0 0]"),   # 两边之和必须等于当前总数 2
        ("alquerque", "[a2 c2]"),        # 中间隔的是自己的红子，不是跳吃
    ],
)
def test_illegal_samples_are_rejected(game_id, bad_move):
    game = registry.get(game_id)
    state = game.init(seed=2, players=["A", "B"], config={})
    player = game.current_player(state)
    assert bad_move not in game.legal_moves(state, player)
    result = game.apply(state, player, Move("guess", bad_move))
    assert not result.legal


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("a2a3", "[a2a3]"),
        ("A2A3", "[a2a3]"),
        ("[a2a3]", "[a2a3]"),
        ("a2 a3", "[a2 a3]"),
        ("ATTACK 0 1", "[attack 0 1]"),
        ("split 1 2", "[split 1 2]"),
        ("5 0 4 1", "[5 0 4 1]"),
    ],
)
def test_normalize_action_accepts_new_notations(raw, expected):
    assert adapter.normalize_action(raw) == expected


@pytest.mark.parametrize("raw", ["attack 0", "split 1", "a9a3", "i2i3"])
def test_normalize_action_still_rejects_garbage(raw):
    assert adapter.normalize_action(raw) is None


# ---------- 上游终局漏判的补丁 ----------

def _fresh(game_id: str, board: list[list[str]], *, seed: int = 2):
    """起一局 2 号种子（seat0=A、seat1=B），把棋盘换成指定局面，轮到 A。"""
    game = registry.get(game_id)
    state = game.init(seed=seed, players=["A", "B"], config={})
    assert state.get("seats") == ["A", "B"]
    state["env"].state.game_state["board"] = board
    state["env"].state.current_player_id = 0
    # adapter.legal_moves 读的是状态快照里的 gameState，这里同步成同一局面。
    state["gameState"] = copy.deepcopy(state["env"].state.game_state)
    return game, state


@requires_textarena
def test_checkers_stalemate_is_awarded_to_the_mover():
    """红子把黑子走死后，黑子无路可走：判红方（A）胜，而不是留下一个空回合。"""
    board = [["." for _ in range(8)] for _ in range(8)]
    board[5][0] = "r"
    board[7][0] = "b"  # 非王黑子在底线，前进方向全出界
    game, state = _fresh("checkers", board)
    result = game.apply(state, "A", Move("guess", "[5 0 4 1]"))
    assert result.legal
    assert result.next_state["finished"] is True
    assert result.next_state["winner"] == "A"


@requires_textarena
def test_breakthrough_stalemate_is_awarded_to_the_mover():
    """白子走一步后黑子被堵死：判白方（A）胜。

    黑子 (1,0) 正前方被白子 (0,0) 挡住，两个斜前方为空不能吃子；
    上游只查底线突破/吃光，不补这一手对局会永远悬着。
    """
    board = [["" for _ in range(8)] for _ in range(8)]
    board[1][0] = "B"
    board[0][0] = "W"
    board[3][4] = "W"
    game, state = _fresh("breakthrough", board)
    assert "[e4e5]" in game.legal_moves(state, "A")
    result = game.apply(state, "A", Move("guess", "[e4e5]"))
    assert result.legal
    assert result.next_state["finished"] is True
    assert result.next_state["winner"] == "A"


@requires_textarena
def test_checkers_repair_continues_when_the_opponent_can_still_move():
    """走子后自己无棋可走、对手还有棋走：要轮转到对手继续，不是直接判负。

    红子 (5,1) 走到 (4,0) 后，自己的前路被黑子 (3,1) 挡住、跳吃落点
    (2,2) 也被黑子占了——上游此时查的是刚走子的红方，走进 `set_winners`
    的签名错误。正确做法是补完 `state.step()` 的收尾：回合 +1、轮到 B，
    并由 `_settle_stalemate` 按“轮到走的一方”重新判。
    """
    board = [["." for _ in range(8)] for _ in range(8)]
    board[5][1] = "r"
    board[3][1] = "b"
    board[2][2] = "b"
    game, state = _fresh("checkers", board)
    result = game.apply(state, "A", Move("guess", "[5 1 4 0]"))
    assert result.legal
    assert result.next_state["finished"] is False
    assert result.next_state["winner"] is None
    assert game.current_player(result.next_state) == "B"
    assert game.legal_moves(result.next_state, "B"), "轮到 B 时必须能继续走"
    # 被跳过的棋盘观察补回来了：模型不能只看到上一手的旧棋盘。
    assert any("Current board" in item for item in result.next_state["observations"])


@requires_textarena
def test_checkers_repair_respects_the_turn_limit():
    """补完收尾时也要按上游的时机判回合上限：到点判和，不轮转。"""
    board = [["." for _ in range(8)] for _ in range(8)]
    board[5][1] = "r"
    board[3][1] = "b"
    board[2][2] = "b"
    game, state = _fresh("checkers", board)
    state["env"].state.turn = state["env"].state.max_turns
    result = game.apply(state, "A", Move("guess", "[5 1 4 0]"))
    assert result.legal
    assert result.next_state["finished"] is True
    assert result.next_state["winner"] is None  # 平局
    assert result.next_state["endReason"] == "平局"


# ---------- 文案 ----------

@pytest.mark.parametrize(
    ("game_id", "en", "zh"),
    [
        ("checkers", "Checkers", "西洋跳棋"),
        ("breakthrough", "Breakthrough", "突破棋"),
        ("chopsticks", "Chopsticks", "手指棋"),
        ("alquerque", "Alquerque", "阿尔克棋"),
    ],
)
def test_new_game_labels_are_localised(game_id, en, zh):
    assert messages.game_label(game_id, "en") == en
    assert messages.game_label(game_id, "zh") == zh
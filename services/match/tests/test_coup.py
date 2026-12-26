"""Coup 政变（1.19.0 非棋类专场）：隐藏身份 bluffing 引擎的行为锁。"""

from __future__ import annotations

import copy
import json

import pytest

from services.match.agents.scripted import CoupAgent
from services.match.engine import registry
from services.match.engine import textarena_adapter as adapter
from services.match.engine.base import Move
from services.match.engine.coup import MAX_PLIES, ROLES, Coup, _active_seats, _unrevealed


def _setup(players=("A", "B", "C"), seed=0):
    game = Coup()
    state = game.init(seed, list(players), {})
    return game, state


def _force_hand(state, seat, roles):
    state["hands"][seat] = [{"role": role, "revealed": False} for role in roles]


def _pass_all(game, state, limit=12):
    """在当前质疑窗口里一路 pass，直到进入阻挡/结算/下一阶段（不代替目标放弃阻挡）。"""
    for _ in range(limit):
        if state["phase"] != "challenge":
            return state
        player = game.current_player(state)
        legal = game.legal_moves(state, player)
        assert "[pass]" in legal, (state["phase"], state.get("pending"), legal)
        result = game.apply(state, player, Move("guess", "[pass]"))
        assert result.legal, result.reason
        state = result.next_state
    return state


def _reveal_lowest(game, state):
    """让当前失牌者翻开一张牌。"""
    assert state["phase"] == "lose"
    player = game.current_player(state)
    legal = game.legal_moves(state, player)
    assert legal
    result = game.apply(state, player, Move("guess", legal[0]))
    assert result.legal, result.reason
    return result.next_state


def test_coup_registered_with_provenance_and_catalogue():
    from services.match import benchmarks

    entry = next(item for item in registry.catalog() if item["gameId"] == "coup")
    assert entry["label"] == "政变 Coup"
    assert entry["players"] == [3, 6]
    assert entry["source"] == "builtin"
    assert entry["family"] == "bluffing"
    expected = 34 if adapter.is_available() else 33
    assert len(registry.available()) == expected
    data = benchmarks.catalog()
    assert data["liveGames"] == expected
    classic = next(source for source in data["sources"] if source["id"] == "classic-arena")
    coup = next(item for item in classic["games"] if item["name"] == "Coup")
    assert coup["status"] == "live" and coup["gameId"] == "coup"


def test_coup_init_seed_deterministic_hands_and_deck():
    game, first = _setup(("A", "B", "C"), seed=5)
    _, second = _setup(("A", "B", "C"), seed=5)
    assert first["seats"] == second["seats"]
    assert sorted(first["seats"]) == ["A", "B", "C"]
    assert first["coins"] == [2, 2, 2]
    assert len(first["deck"]) == 15 - 6
    assert all(len(hand) == 2 for hand in first["hands"])
    all_cards = [card["role"] for hand in first["hands"] for card in hand] + first["deck"]
    assert sorted(all_cards) == sorted([role for role in ROLES for _ in range(3)])
    assert first["hands"] == second["hands"] and first["deck"] == second["deck"]
    other = game.init(6, ["A", "B", "C"], {})
    assert other["hands"] != first["hands"]

    range_game = Coup()
    with pytest.raises(ValueError):
        range_game.init(0, ["A", "B"], {})
    with pytest.raises(ValueError):
        range_game.init(0, list("ABCDEFG"), {})


def test_coup_public_state_hides_unrevealed_roles_and_deck():
    game, state = _setup(("A", "B", "C"), seed=1)
    public = game.public_state(state)
    json.dumps(public, ensure_ascii=False)
    # revealedCounts 的键是固定的角色名统计，不含张量信息；手牌区的未翻开牌必须全部为 None。
    assert "deck" not in public["gameState"]
    assert all(set(card) == {"role", "revealed"} for hand in public["gameState"]["hands"] for card in hand)
    assert all(card["role"] is None and card["revealed"] is False for hand in public["gameState"]["hands"] for card in hand)
    observe_a = game.observe(state, "A")
    assert observe_a["yourSeat"] == state["seats"].index("A")
    assert [card["role"] for card in observe_a["yourHand"]] == [card["role"] for card in state["hands"][observe_a["yourSeat"]]]
    assert game.thought_visibility(state, "A") == {"players": ["A"]}
    current = game.current_player(state)
    other = next(p for p in ("A", "B", "C") if p != current)
    assert game.legal_moves(state, other) == []


def test_coup_income_and_tax_unchallenged():
    game, state = _setup()
    _force_hand(state, 0, ["duke", "contessa"])
    result = game.apply(state, "A", Move("guess", "[income]"))
    assert result.legal and result.next_state["coins"][0] == 3
    assert game.current_player(result.next_state) == "B"

    state = result.next_state
    result = game.apply(state, "B", Move("guess", "[tax]"))
    assert result.legal and result.next_state["phase"] == "challenge"
    state = _pass_all(game, result.next_state)
    assert state["phase"] == "action"
    assert state["coins"][1] == 5  # 2 + 3
    assert game.current_player(state) == "C"


def test_coup_challenge_proven_transfers_loss_and_action_succeeds():
    game, state = _setup()
    _force_hand(state, 0, ["duke", "contessa"])
    state["hands"][1] = [{"role": "duke", "revealed": False}, {"role": "assassin", "revealed": False}]
    state["hands"][2] = [{"role": "captain", "revealed": False}, {"role": "ambassador", "revealed": False}]
    result = game.apply(state, "A", Move("guess", "[tax]"))
    state = result.next_state
    assert game.current_player(state) == "B"
    # B 质疑：A 真有 Duke → B 失一张牌，A 的征税照常成功。
    result = game.apply(state, "B", Move("guess", "[challenge]"))
    assert result.legal and result.next_state["phase"] == "lose"
    assert game.current_player(result.next_state) == "B"
    state = _reveal_lowest(game, result.next_state)
    assert state["coins"][0] == 5
    assert len(_unrevealed(state["hands"][1])) == 1
    assert state["phase"] == "action"
    assert game.current_player(state) == "B"


def test_coup_challenge_false_costs_actor_and_action_fails():
    game, state = _setup()
    _force_hand(state, 0, ["contessa", "ambassador"])  # A 没有 Duke，却声称征税
    _force_hand(state, 1, ["assassin", "captain"])
    _force_hand(state, 2, ["duke", "ambassador"])
    result = game.apply(state, "A", Move("guess", "[tax]"))
    state = result.next_state
    result = game.apply(state, "B", Move("guess", "[challenge]"))
    assert result.legal and result.next_state["phase"] == "lose"
    assert game.current_player(result.next_state) == "A"
    state = _reveal_lowest(game, result.next_state)
    assert state["coins"][0] == 2  # 征税没有成功
    assert len(_unrevealed(state["hands"][0])) == 1
    assert state["phase"] == "action" and game.current_player(state) == "B"


def test_coup_foreign_aid_blocked_by_duke_and_block_can_be_challenged():
    game, state = _setup()
    _force_hand(state, 0, ["contessa", "ambassador"])
    _force_hand(state, 1, ["duke", "assassin"])
    _force_hand(state, 2, ["captain", "ambassador"])
    result = game.apply(state, "A", Move("guess", "[foreign_aid]"))
    state = result.next_state
    assert state["phase"] == "block"
    assert game.current_player(state) == "B"
    # B 声称 Duke 阻挡；C、A 都 pass → 外援失败，A 不加钱。
    result = game.apply(state, "B", Move("guess", "[block duke]"))
    state = _pass_all(game, result.next_state)
    assert state["phase"] == "action"
    assert state["coins"][0] == 2
    assert game.current_player(state) == "B"

    # 再来一次：B 诈称 Duke 但手里没有 → C 质疑 → B 失牌，外援照常成功。
    state["turnSeat"] = 0
    state["phase"] = "action"
    state["pending"] = None
    _force_hand(state, 1, ["assassin", "captain"])  # B 没有 Duke
    result = game.apply(state, "A", Move("guess", "[foreign_aid]"))
    state = result.next_state
    result = game.apply(state, "B", Move("guess", "[block duke]"))
    state = result.next_state
    assert state["phase"] == "challenge"
    assert game.current_player(state) == "C"
    result = game.apply(state, "C", Move("guess", "[challenge]"))
    state = _reveal_lowest(game, result.next_state)
    assert state["coins"][0] == 4  # +2
    assert len(_unrevealed(state["hands"][1])) == 1


def test_coup_assassinate_and_steal_block_windows():
    game, state = _setup()
    _force_hand(state, 0, ["assassin", "duke"])
    _force_hand(state, 1, ["contessa", "ambassador"])
    _force_hand(state, 2, ["captain", "duke"])
    state["coins"][0] = 5
    # A 刺杀 B（付 3），B、C pass 质疑，B 用 Contessa 阻挡，A/C pass 质疑 → 刺杀失败（钱已付）。
    result = game.apply(state, "A", Move("guess", "[assassinate 1]"))
    state = _pass_all(game, result.next_state)
    assert state["phase"] == "block" and game.current_player(state) == "B"
    result = game.apply(state, "B", Move("guess", "[block contessa]"))
    state = _pass_all(game, result.next_state)
    assert state["phase"] == "action"
    assert state["coins"][0] == 2  # 5 - 3
    assert len(_unrevealed(state["hands"][1])) == 2
    assert game.current_player(state) == "B"

    # 抢劫：C 轮到；构造 A 能抢 B 的场景。
    state["turnSeat"] = 0
    state["phase"] = "action"
    state["pending"] = None
    _force_hand(state, 0, ["captain", "duke"])
    state["coins"][1] = 4
    result = game.apply(state, "A", Move("guess", "[steal 1]"))
    state = _pass_all(game, result.next_state)
    assert state["phase"] == "block" and game.current_player(state) == "B"
    result = game.apply(state, "B", Move("guess", "[block captain]"))
    state = _pass_all(game, result.next_state)
    assert state["coins"][0] == 2 and state["coins"][1] == 4  # 抢劫被挡
    assert state["phase"] == "action"


def test_coup_coup_costs_seven_forces_loss_and_cannot_be_challenged():
    game, state = _setup()
    state["coins"][0] = 7
    result = game.apply(state, "A", Move("guess", "[coup 1]"))
    assert result.legal
    state = result.next_state
    assert state["coins"][0] == 0
    assert state["phase"] == "lose" and game.current_player(state) == "B"
    # 政变不可质疑，直接进入失牌。
    state = _reveal_lowest(game, state)
    assert len(_unrevealed(state["hands"][1])) == 1
    assert game.current_player(state) == "B"

    # ≥10 金币时必须政变：合法动作只剩 coup。
    forced = copy.deepcopy(state)
    forced["turnSeat"] = 0
    forced["phase"] = "action"
    forced["pending"] = None
    forced["coins"][0] = 10
    legal = game.legal_moves(forced, "A")
    assert legal and all(mv.startswith("[coup ") for mv in legal)


def test_coup_exchange_keeps_same_number_and_replaces_hidden_cards():
    game, state = _setup()
    _force_hand(state, 0, ["ambassador", "duke"])
    _force_hand(state, 1, ["assassin", "captain"])
    _force_hand(state, 2, ["contessa", "duke"])
    state["hands"][0][1]["revealed"] = True  # 只有一张暗牌 + 一张已翻开
    result = game.apply(state, "A", Move("guess", "[exchange]"))
    state = _pass_all(game, result.next_state)
    assert state["phase"] == "exchange"
    assert game.current_player(state) == "A"
    pending = state["pending"]
    assert pending["keepCount"] == 1
    assert len(pending["pool"]) == 3  # 1 张暗牌 + 抽 2 张
    legal = game.legal_moves(state, "A")
    assert legal and all(mv.startswith("[keep ") and len(mv.split()) == 2 for mv in legal)
    chosen = legal[0]
    deck_before = len(state["deck"])
    result = game.apply(state, "A", Move("guess", chosen))
    assert result.legal, result.reason
    nxt = result.next_state
    assert nxt["phase"] == "action" and game.current_player(nxt) == "B"
    assert nxt["hands"][0][0]["revealed"] is True  # 已翻开的牌保留
    assert len(_unrevealed(nxt["hands"][0])) == 1
    assert len(nxt["deck"]) == deck_before + (len(pending["pool"]) - 1)


def test_coup_elimination_and_last_player_wins():
    game, state = _setup(("A", "B", "C"), seed=2)
    seats = state["seats"]
    a, b, c = seats.index("A"), seats.index("B"), seats.index("C")
    # B 只剩一张暗牌；A 7 金币政变 B 使其出局。
    state["hands"][b] = [{"role": "assassin", "revealed": True}, {"role": "captain", "revealed": False}]
    state["hands"][a] = [{"role": "duke", "revealed": False}, {"role": "contessa", "revealed": False}]
    state["hands"][c] = [{"role": "ambassador", "revealed": False}, {"role": "duke", "revealed": False}]
    state["coins"][a] = 7
    state["turnSeat"] = a
    state["phase"] = "action"
    state["pending"] = None
    result = game.apply(state, "A", Move("guess", f"[coup {b}]"))
    assert result.legal, result.reason
    state = _reveal_lowest(game, result.next_state)
    assert state["alive"] == [seats[i] in {"A", "C"} for i in range(3)]
    assert _active_seats(state) == sorted([a, c])
    assert state["phase"] == "action" and game.current_player(state) == "C"
    # 现在只剩 A 与 C；让 C 出局，A 获胜。
    state["turnSeat"] = a
    state["phase"] = "action"
    state["pending"] = None
    state["coins"][a] = 7
    state["hands"][c] = [{"role": "ambassador", "revealed": True}, {"role": "duke", "revealed": False}]
    result = game.apply(state, "A", Move("guess", f"[coup {c}]"))
    assert result.legal, result.reason
    state = _reveal_lowest(game, result.next_state)
    assert state["finished"] is True
    assert state["winner"] == "A"
    assert state["endReason"] == "最后存活的玩家"
    assert game.legal_moves(state, "A") == []
    public = game.public_state(state)
    assert public["gameState"]["hands"][c][1]["role"] == "duke"  # 终局摊牌


@pytest.mark.parametrize("player_count,seed", [(3, 1), (4, 0), (6, 2)])
def test_coup_default_agent_finishes_without_illegal_moves(player_count, seed):
    players = list("ABCDEF")[:player_count]
    game = Coup()
    state = game.init(seed, players, {})
    agents = {p: CoupAgent(p) for p in players}
    for _ in range(520):
        if state["finished"]:
            break
        player = game.current_player(state)
        legal = game.legal_moves(state, player)
        assert legal, (state["phase"], state["pending"])
        output = agents[player].act(game.observe(state, player), legal)
        result = game.apply(state, player, output.move)
        assert result.legal, f"{output.move}: {result.reason}"
        json.dumps(result.public_state, ensure_ascii=False)
        state = result.next_state
    assert state["finished"] is True
    assert state["winner"] in players


def test_coup_forfeit_unlocks_turn_and_guards_non_current_player():
    game, state = _setup(("A", "B", "C"), seed=3)
    current = game.current_player(state)
    assert current is not None
    result = game.apply(state, current, Move("forfeit", ""))
    assert result.legal, result.reason
    after = result.next_state
    seat = state["seats"].index(current)
    assert after["alive"][seat] is False
    assert all(card["revealed"] for card in after["hands"][seat])
    assert after["phase"] == "action"
    assert after["lastEvent"] == {"kind": "forfeit", "seat": seat}
    assert game.current_player(after) != current

    # 不是当前行动者：出局者不能再 forfeit，合法的其它动作也轮不到他。
    blocked = game.apply(after, current, Move("forfeit", ""))
    assert not blocked.legal
    wrong_turn = game.apply(after, current, Move("guess", "[income]"))
    assert not wrong_turn.legal

    # 只剩玩家自己时弃权：全员出局不产生胜者。
    solo = copy.deepcopy(state)
    solo_seat = solo["seats"].index(current)
    solo["alive"] = [i == solo_seat for i in range(len(solo["seats"]))]
    solo["hands"][solo_seat][0]["revealed"] = True
    solo["turnSeat"] = solo_seat
    solo["phase"] = "action"
    solo["pending"] = None
    solo_result = game.apply(solo, current, Move("forfeit", ""))
    assert solo_result.legal, solo_result.reason
    assert solo_result.next_state["finished"] is True
    assert solo_result.next_state["winner"] is None
    assert solo_result.next_state["endReason"] == "所有玩家出局，判和"


def test_coup_empty_invalid_and_finished_moves_are_rejected_cleanly():
    game, state = _setup(("A", "B", "C"), seed=4)
    player = game.current_player(state)
    assert player is not None
    empty = game.apply(state, player, Move("guess", "[ ]"))
    assert not empty.legal and "空动作" in empty.reason
    invalid = game.apply(state, player, Move("guess", "[dance]"))
    assert not invalid.legal and "不是当前阶段允许的动作" in invalid.reason

    exhausted = copy.deepcopy(state)
    exhausted["turnIndex"] = MAX_PLIES
    result = game.apply(exhausted, player, Move("guess", "[income]"))
    assert result.legal, result.reason
    done = result.next_state
    assert done["finished"] is True and done["phase"] == "over"
    assert done["endReason"] == "达到手数上限，按影响力与金币判定"
    assert done["winner"] in state["players"]
    assert game.legal_moves(done, player) == []
    assert game.current_player(done) is None

    # 未知阶段 / 当前行动者为空：current_player 返回 None，而不是越界。
    odd = copy.deepcopy(state)
    odd["phase"] = "mystery"
    odd["pending"] = None
    assert game.current_player(odd) is None
    assert game.legal_moves(odd, player) == []


def test_coup_observe_rejects_unknown_player():
    game, state = _setup(("A", "B", "C"), seed=6)
    with pytest.raises(KeyError):
        game.observe(state, "Z")


def test_coup_phase_legal_moves_are_empty_for_non_pending_seats():
    game, state = _setup(("A", "B", "C"), seed=8)
    current = game.current_player(state)
    others = [p for p in state["players"] if p != current]
    assert others

    # challenge 阶段：只有第一响应者有动作。
    tax = game.apply(state, current, Move("guess", "[tax]"))
    challenge_state = tax.next_state
    assert challenge_state["phase"] == "challenge"
    responder = game.current_player(challenge_state)
    for other in state["players"]:
        if other != responder:
            assert game.legal_moves(challenge_state, other) == []

    # block 阶段：只有第一阻挡候选人有动作。
    state_a = copy.deepcopy(state)
    state_a["turnSeat"] = state_a["seats"].index(current)
    state_a["phase"] = "action"
    state_a["pending"] = None
    aid = game.apply(state_a, current, Move("guess", "[foreign_aid]"))
    block_state = aid.next_state
    assert block_state["phase"] == "block"
    blocker = game.current_player(block_state)
    for other in state["players"]:
        if other != blocker:
            assert game.legal_moves(block_state, other) == []

    # lose 阶段：只有失牌者有动作。
    coup_state = copy.deepcopy(state_a)
    coup_state["coins"][coup_state["seats"].index(current)] = 7
    coup_res = game.apply(coup_state, current, Move("guess", f"[coup {state['seats'].index(others[0])}]"))
    lose_state = coup_res.next_state
    assert lose_state["phase"] == "lose"
    loser = game.current_player(lose_state)
    for other in state["players"]:
        if other != loser:
            assert game.legal_moves(lose_state, other) == []
    assert "must reveal" in game.observe(lose_state, loser)["observations"][0]

    # exchange 阶段：只有换牌者有动作。
    ex_state = copy.deepcopy(state_a)
    ex_state["hands"][ex_state["seats"].index(current)] = [
        {"role": "ambassador", "revealed": False},
        {"role": "duke", "revealed": False},
    ]
    ex_res = game.apply(ex_state, current, Move("guess", "[exchange]"))
    ex_after = _pass_all(game, ex_res.next_state)
    assert ex_after["phase"] == "exchange"
    for other in state["players"]:
        if other != current:
            assert game.legal_moves(ex_after, other) == []
    assert "may keep" in game.observe(ex_after, current)["observations"][0]


def test_coup_exchange_reshuffles_discard_and_keeps_two_of_three():
    game, state = _setup(("A", "B", "C"), seed=11)
    current = game.current_player(state)
    assert current is not None
    seat = state["seats"].index(current)
    state["hands"][seat] = [
        {"role": "ambassador", "revealed": False},
        {"role": "duke", "revealed": False},
    ]
    state["deck"] = []
    state["discard"] = ["contessa"]
    state["phase"] = "action"
    state["pending"] = None
    state["turnSeat"] = seat
    result = game.apply(state, current, Move("guess", "[exchange]"))
    assert result.legal, result.reason
    after = _pass_all(game, result.next_state)
    assert after["phase"] == "exchange"
    pending = after["pending"]
    assert pending["keepCount"] == 2
    assert len(pending["pool"]) == 3  # 两张原暗牌 + 弃牌堆洗回抽出的 1 张
    assert after["discard"] == []
    assert after["shuffleCount"] == 1
    legal = game.legal_moves(after, current)
    assert legal and all(mv.startswith("[keep ") and len(mv.split()) == 3 for mv in legal)  # [keep ROLE ROLE]
    result = game.apply(after, current, Move("guess", legal[0]))
    assert result.legal, result.reason
    nxt = result.next_state
    assert nxt["phase"] == "action"
    assert len(nxt["deck"]) == 1
    assert len(_unrevealed(nxt["hands"][seat])) == 2


def test_coup_public_pending_unknown_kind_is_serialisable():
    game, state = _setup(("A", "B", "C"), seed=10)
    weird = copy.deepcopy(state)
    weird["phase"] = "mystery"
    weird["pending"] = {"kind": "mystery"}
    public = game.public_state(weird)
    assert public["gameState"]["pending"] == {"kind": "mystery"}
    # 没有任何存活座位时返回 None。
    solo = copy.deepcopy(state)
    solo["alive"] = [False, False, False]
    assert game._pending_next_alive(solo, 0) is None

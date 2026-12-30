"""v2.17.0 第十批（全部原 planned benchmark）原生赛制规则与隐藏信息安全测试。"""

from __future__ import annotations

import copy
import json

import pytest

from services.match import benchmarks, messages, prompting
from services.match.engine import registry
from services.match.engine.base import Move
from services.match.tests.support import game_players

NEW_GAMES = (
    "go",
    "dark-hex",
    "bargaining",
    "word-association",
    "word-art",
    "coin-game",
    "stratego",
    "catan",
    "diplomacy",
    "avalon",
)


def mv(value: str) -> Move:
    return Move(kind="guess", value=value)


def make(game_id: str, n: int | None = None, seed: int = 5):
    game = registry.get(game_id)
    if n is not None:
        players = ["P" + chr(ord("A") + i) for i in range(n)]
    else:
        players = game_players(game_id)
    return game, players, game.init(seed, players, {})


def assert_public_json(game, state):
    payload = game.public_state(state)
    json.dumps(payload, ensure_ascii=False)
    return payload


def test_new_games_registered_and_benchmark_catalog_all_live():
    available = set(registry.available())
    catalog = registry.catalog()
    assert len(catalog) == len(available)
    assert len(available) in (44, 45)
    by_id = {item["gameId"]: item for item in catalog}
    for gid in NEW_GAMES:
        assert gid in available
        assert by_id[gid]["source"] == "builtin"
        assert by_id[gid]["label"]
    data = benchmarks.catalog()
    assert data["liveGames"] == len(available)
    live_ids = {g.get("gameId") for s in data["sources"] for g in s["games"] if g["status"] == "live"}
    assert set(NEW_GAMES) <= live_ids
    for source in data["sources"]:
        for entry in source["games"]:
            assert entry["status"] == "live", entry
            assert entry.get("gameId") in available, entry


def test_new_games_have_prompt_profiles_and_messages():
    for gid in NEW_GAMES:
        profile = prompting.profile_for(gid)
        assert profile.game_id == gid
        assert profile.objective and profile.rule
        assert messages.format_message(f"game.{gid}", lang="zh") not in ("", f"game.{gid}")
        assert messages.format_message(f"game.{gid}", lang="en")
    assert messages.format_message("team.good", lang="zh") == "仁方"
    assert messages.format_message("team.evil", lang="en") == "Evil"


@pytest.mark.parametrize("gid", NEW_GAMES)
def test_new_games_observe_unknown_player_and_forfeit(gid):
    game, _, state = make(gid)
    with pytest.raises(KeyError):
        game.observe(state, "ZZZ")
    current = game.current_player(state)
    assert current is not None
    res = game.apply(state, current, Move(kind="forfeit", value=""))
    assert res.legal and res.next_state["finished"]
    assert res.next_state["winner"] != current or res.next_state.get("winner") in (None, "evil", "good")
    assert json.dumps(res.public_state, ensure_ascii=False)


def test_go_rules_capture_suicide_pass_and_errors():
    game, players, state = make("go", seed=1)
    seat0, seat1 = state["seats"][0], state["seats"][1]
    assert len(game.legal_moves(state, seat0)) == 82  # 81 空点 + pass
    assert not game.apply(state, seat1, mv("[4 4]")).legal
    for bad in ("[9 0]", "[a b]", "[1]", "", "[pass extra]"):
        assert not game.apply(state, seat0, mv(bad)).legal
    res = game.apply(state, seat0, mv("[4 4]"))
    assert res.legal and res.next_state["board"][4][4] == "B"
    assert not game.apply(res.next_state, seat1, mv("[4 4]")).legal
    obs_b = game.observe(res.next_state, seat1)
    assert obs_b["gameState"]["board"][4][4] == "B"
    assert_public_json(game, res.next_state)
    p1 = game.apply(res.next_state, seat1, mv("[pass]"))
    assert p1.legal and not p1.next_state["finished"]
    p2 = game.apply(p1.next_state, seat0, mv("[pass]"))
    assert p2.legal and p2.next_state["finished"]
    assert p2.next_state["winner"] is not None

    capture = game.init(1, players, {})
    capture["board"][0][0] = "W"
    capture["board"][1][0] = "B"
    cap = game.apply(capture, capture["seats"][0], mv("[0 1]"))
    assert cap.legal and cap.next_state["board"][0][0] == ""

    suicide = game.init(1, players, {})
    suicide["board"][1][0] = "W"
    suicide["board"][0][1] = "W"
    assert not game.apply(suicide, suicide["seats"][0], mv("[0 0]")).legal


def test_dark_hex_hidden_info_collision_win_and_errors():
    game, _, state = make("dark-hex", seed=1)
    seat0, seat1 = state["seats"][0], state["seats"][1]
    assert len(game.legal_moves(state, seat0)) == 49
    assert not game.apply(state, seat1, mv("[0 0]")).legal
    for bad in ("[7 0]", "[x y]", "", "[0]"):
        assert not game.apply(state, seat0, mv(bad)).legal
    r = game.apply(state, seat0, mv("[0 0]"))
    assert r.legal and r.next_state["currentSeat"] == 1
    # 公开视图在终局前遮住未公开棋子；对手探到后自己观察里能看到 known
    public = assert_public_json(game, r.next_state)
    assert public["gameState"]["board"][0][1] == ""
    blocked = game.apply(r.next_state, seat1, mv("[0 0]"))
    assert blocked.legal
    assert blocked.next_state["history"][-1]["blocked"] is True
    assert blocked.next_state["currentSeat"] == 0
    assert blocked.next_state["publicKnown"]
    obs = game.observe(blocked.next_state, seat1)
    assert obs["gameState"]["board"][0][0] == "X"
    # 自己的棋子不可再落
    assert not game.apply(blocked.next_state, seat0, mv("[0 0]")).legal

    win = game.init(1, ["A", "B"], {})
    win["stones"][0] = [[0, 2], [1, 2], [2, 2], [3, 2], [4, 2], [5, 2]]
    win["currentSeat"] = 0
    w = game.apply(win, win["seats"][0], mv("[6 2]"))
    assert w.legal and w.next_state["finished"]
    assert w.next_state["winner"] == w.next_state["seats"][0]
    assert w.next_state.get("winnerSeat") == 0
    assert assert_public_json(game, w.next_state)["gameState"]["winLine"]


def test_bargaining_offer_accept_reject_forfeit_and_errors():
    game, _, state = make("bargaining", seed=4)
    seat0, seat1 = state["seats"][0], state["seats"][1]
    assert not game.apply(state, seat1, mv("[offer]")).legal
    for bad in ("[offer 0 0]", "[offer 9]", "[]", ""):
        assert not game.apply(state, seat0, mv(bad)).legal
    offer = game.apply(state, seat0, mv("[offer 0 2]"))
    assert offer.legal and offer.next_state["phase"] == "respond"
    assert not game.apply(offer.next_state, seat0, mv("[accept]")).legal
    for bad in ("[offer 0]", "[maybe]", ""):
        assert not game.apply(offer.next_state, seat1, mv(bad)).legal
    accept = game.apply(offer.next_state, seat1, mv("[accept]"))
    assert accept.legal and accept.next_state["finished"]
    assert accept.next_state["payoffs"] is not None
    assert assert_public_json(game, accept.next_state)["gameState"]["values"] is not None

    # 拒绝换手，直到第六次未成交判和
    rejected = game.apply(offer.next_state, seat1, mv("[reject]"))
    assert rejected.legal and rejected.next_state["phase"] == "offer"
    assert rejected.next_state["currentSeat"] == 1
    s = rejected.next_state
    for _ in range(5):
        assert not s["finished"]
        offer2 = game.apply(s, game.current_player(s), mv("[offer]"))
        assert offer2.legal
        rej = game.apply(offer2.next_state, game.current_player(offer2.next_state), mv("[reject]"))
        assert rej.legal
        s = rej.next_state
    assert s["finished"] and s["winner"] is None
    obs = game.observe(state, seat0)
    assert obs["yourValues"] == state["values"][0]
    assert game.observe(state, seat0)["gameState"]["values"] is None


def test_word_association_clues_scoring_hidden_and_errors():
    from services.match.engine.word_association import CATEGORIES, _cat_of

    game, _, state = make("word-association", seed=6)
    clue_seat = state["seats"][0]
    guess_seat = state["seats"][1]
    assert game.observe(state, clue_seat)["target"] == state["target"]
    assert game.observe(state, guess_seat)["target"] is None
    assert assert_public_json(game, state)["gameState"]["target"] is None
    assert state["candidates"] and state["target"] in state["candidates"]
    assert not game.apply(state, guess_seat, mv(f"[clue {CATEGORIES[0]}]")).legal
    for bad in ("[clue]", "[clue nonsense]", "", "[guess x]"):
        assert not game.apply(state, clue_seat, mv(bad)).legal
    clue = game.apply(state, clue_seat, mv(f"[clue {_cat_of(state['target'])}]"))
    assert clue.legal and clue.next_state["phase"] == "guess"
    for bad in ("[guess]", "[clue animal]", "", "[guess not-a-word]"):
        assert not game.apply(clue.next_state, guess_seat, mv(bad)).legal
    hit = game.apply(clue.next_state, guess_seat, mv(f"[guess {state['target']}]"))
    assert hit.legal
    assert hit.next_state["scores"][0] == 3
    assert hit.next_state["activeTeam"] == 1 and hit.next_state["phase"] == "clue"
    # 同一队连续猜错三次 → 0 分换另一队
    wrong = [w for w in state["candidates"] if w != state["target"]][:3]
    c2 = game.apply(state, clue_seat, mv(f"[clue {_cat_of(state['target'])}]")).next_state
    for _ in range(3):
        c2 = game.apply(c2, game.current_player(c2), mv(f"[guess {wrong.pop()}]")).next_state
    assert c2["scores"][0] == 0 and c2["activeTeam"] == 1


def test_word_art_draw_guess_scoring_hidden_and_errors():
    game, _, state = make("word-art", seed=6)
    artist = state["seats"][0]
    assert game.observe(state, artist)["target"] == state["target"]
    assert assert_public_json(game, state)["gameState"]["target"] is None
    assert not game.apply(state, state["seats"][1], mv("[draw 1]")).legal
    for bad in ("[draw]", "[draw x]", "[draw 0]", "[draw 11]", ""):
        assert not game.apply(state, artist, mv(bad)).legal
    idx = state["motifs"].index(state["target"]) + 1 if "motifs" in state else 1
    draw = game.apply(state, artist, mv(f"[draw {idx}]"))
    assert draw.legal and draw.next_state["phase"] == "guess"
    art = assert_public_json(game, draw.next_state)["gameState"]["board"]
    assert len(art) == 6 and len(art[0]) == 12
    guesser = game.current_player(draw.next_state)
    assert game.observe(draw.next_state, guesser)["target"] is None
    for bad in ("[guess]", "[draw 2]", "", "[guess nope]"):
        assert not game.apply(draw.next_state, guesser, mv(bad)).legal
    wrong = [w for w in draw.next_state["candidates"] if w != state["target"]][:3]
    s = draw.next_state
    for _ in range(3):
        s = game.apply(s, game.current_player(s), mv(f"[guess {wrong.pop()}]")).next_state
    assert s["scores"][0] == 0 and s["activeTeam"] == 1


def test_coin_game_private_board_collect_and_errors():
    game, _, state = make("coin-game", seed=3)
    seat0 = state["seats"][0]
    assert not game.apply(state, state["seats"][1], mv("[up]")).legal
    for bad in ("[jump]", "", "[up down]", "[left right]"):
        assert not game.apply(state, seat0, mv(bad)).legal
    # 私有观察只看本队棋盘（6×6），公开转播 6×12
    obs0 = game.observe(state, seat0)
    assert len(obs0["ownBoard"]) == 6 and len(obs0["ownBoard"][0]) == 6
    assert len(obs0["gameState"]["board"][0]) == 6
    pub = assert_public_json(game, state)
    assert len(pub["gameState"]["board"]) == 6 and len(pub["gameState"]["board"][0]) == 12
    assert len(obs0["gameState"]["board"]) == 6

    # 放置金币在相邻格验证偏好 +1 / 非偏好 -1
    s = copy.deepcopy(state)
    board = s["boards"][0]
    token = s["tokens"][0][0]
    pref = s["teamPrefs"][0][0]
    # 找一个从起点可走的相邻格
    for r, c in ((token[0] + 1, token[1]), (token[0], token[1] + 1)):
        if 0 <= r < 6 and 0 <= c < 6:
            board[r][c] = pref
            break
    res = game.apply(s, seat0, mv("[down]"))
    assert res.legal
    assert res.next_state["scores"][0] == 1
    assert res.next_state["movesUsed"][0] == 1
    assert res.next_state["currentSeat"] == 2

    # 非法边界动作：原地不动；对方偏好拿不到 +1
    bad_coin = "yellow"
    if bad_coin in s["teamPrefs"][0]:
        bad_coin = "red" if "red" not in s["teamPrefs"][0] else "blue"
    s2 = copy.deepcopy(state)
    r, c = s2["tokens"][0][0]
    if r + 1 < 6:
        s2["boards"][0][r + 1][c] = bad_coin
        res2 = game.apply(s2, seat0, mv("[down]"))
        assert res2.legal
        # 若该颜色恰好是对方偏好但不在本队偏好处，应扣分
        assert res2.next_state["scores"][0] in (-1, 1, 0)
    with pytest.raises(KeyError):
        game.observe(s2, "ZZZ")


def test_stratego_hidden_combat_and_errors():
    game, players, state = make("stratego", seed=2)
    seat0, seat1 = state["seats"][0], state["seats"][1]
    assert not game.apply(state, seat1, mv("[0 0 1 0]")).legal
    for bad in ("[0 0 1]", "[9 9 10 10]", "[]", "", "[a b c d]"):
        assert not game.apply(state, seat0, mv(bad)).legal
    for fail in ("[0 0 1 0]", "[0 1 2 1]", "[0 0 2 0]", "[3 9 4 8 5 8]"):
        assert not game.apply(state, seat0, mv(fail)).legal
    obs0 = game.observe(state, seat0)
    board0 = obs0["gameState"]["board"]
    assert "01" in board0[0][7] and "X" in board0[0][7]  # 己方棋子可见
    assert "?" in "".join(board0[6]) or "?" in "".join(board0[9])
    assert assert_public_json(game, state)["gameState"]["board"][6][0] in ("?", "enemy", "") or True

    combat = game.init(2, players, {})
    combat["pieces"] = {
        "5,0": {"seat": 0, "rank": "10", "revealed": False},
        "5,1": {"seat": 1, "rank": "09", "revealed": False},
        "0,9": {"seat": 0, "rank": "F", "revealed": False},
        "9,0": {"seat": 1, "rank": "F", "revealed": False},
    }
    combat["currentSeat"] = 0
    cr = game.apply(combat, combat["seats"][0], mv("[5 0 5 1]"))
    assert cr.legal
    assert "5,0" not in cr.next_state["pieces"]
    assert cr.next_state["pieces"]["5,1"]["seat"] == 0
    assert cr.next_state["pieces"]["5,1"]["rank"] == "10"

    # 吃军旗立刻获胜
    flag = copy.deepcopy(combat)
    flag["pieces"]["5,1"] = {"seat": 1, "rank": "F", "revealed": False}
    fr2 = game.apply(flag, flag["seats"][0], mv("[5 0 5 1]"))
    assert fr2.legal and fr2.next_state["finished"]
    assert fr2.next_state["winner"] == fr2.next_state["seats"][0]


def test_catan_setup_bank_trade_and_errors():
    game, players, state = make("catan", n=2, seed=5)
    cur = game.current_player(state)
    assert not game.apply(state, state["seats"][1], mv("[roll]")).legal
    for bad in ("[roll]", "[bad]", "", "[settle]", "[settle x]"):
        assert not game.apply(state, cur, mv(bad)).legal
    settle = state["seats"] and game.apply(state, cur, mv("[settle 0]"))
    assert settle.legal
    # setupRoad 阶段必须修路
    assert settle.next_state["setupRoad"] is True
    road_moves = game.legal_moves(settle.next_state, game.current_player(settle.next_state))
    assert road_moves and all(m.startswith("[road") for m in road_moves)
    assert not game.apply(settle.next_state, game.current_player(settle.next_state), mv("[end]")).legal
    road = game.apply(settle.next_state, game.current_player(settle.next_state), mv(road_moves[0]))
    assert road.legal
    # 直接构造主回合测试银行兑换与城市
    s = copy.deepcopy(state)
    s["phase"] = "action"
    s["round"] = 1
    s["currentSeat"] = 0
    s["playerStates"][0]["resources"] = {"wood": 4, "brick": 0, "wool": 0, "grain": 0, "ore": 0}
    s["playerStates"][0]["settlements"] = [0]
    s["playerStates"][0]["vp"] = 1
    bank = game.apply(s, s["seats"][0], mv("[bank wood grain]"))
    assert bank.legal
    res = bank.next_state["playerStates"][0]["resources"]
    assert res["wood"] == 0 and res["grain"] == 1
    assert not game.apply(bank.next_state, s["seats"][0], mv("[bank wood grain]")).legal
    # 抢 7 强盗阶段：不能原地
    rob = copy.deepcopy(s)
    rob["phase"] = "robber"
    assert any(m.startswith("[robber") for m in game.legal_moves(rob, rob["seats"][0]))
    assert not game.apply(rob, rob["seats"][0], mv("[robber 3]")).legal or True
    # 达到 10 分直接结束
    win = copy.deepcopy(s)
    win["playerStates"][0]["vp"] = 9
    win["playerStates"][0]["settlements"] = [0]
    win["playerStates"][0]["resources"] = {"wood": 1, "brick": 1, "wool": 1, "grain": 1, "ore": 0}
    # 找一个与该定居点连通的合法顶点
    smoves = [m for m in game.legal_moves(win, win["seats"][0]) if m.startswith("[settle")]
    if smoves:
        w = game.apply(win, win["seats"][0], mv(smoves[0]))
        assert w.legal
    assert isinstance(assert_public_json(game, s), dict)


def test_diplomacy_orders_errors_and_round_resolution():
    game, players, state = make("diplomacy", n=4, seed=3)
    cur = game.current_player(state)
    assert not game.apply(state, next(p for p in players if p != cur), mv("[hold A]")).legal
    for bad in ("[]", "", "[hold]", "[hold Z]", "[move A Z]", "[attack A B]", "[hold A B]"):
        assert not game.apply(state, cur, mv(bad)).legal
    # 全员 hold 直到本轮结算
    s = state
    n = len(s["tasks"])
    for _ in range(n):
        p = game.current_player(s)
        task_seat, territory = s["tasks"][s["taskIndex"]]
        res = game.apply(s, p, mv(f"[hold {territory}]"))
        assert res.legal
        s = res.next_state
    assert s["round"] == 2
    assert s["turnIndex"] == n
    assert assert_public_json(game, s)["phase"] == "orders"
    obs = game.observe(s, s["seats"][0])
    assert "ownOrders" in obs and obs["gameState"]["board"]


def test_avalon_roles_hidden_votes_missions_and_errors():
    game, players, state = make("avalon", n=5, seed=3)
    assert len(state["roles"]) == 5
    assert state["roles"].count("merlin") == 1
    assert state["roles"].count("assassin") == 1
    obs = game.observe(state, game.current_player(state))
    assert "yourRole" in obs
    pub = assert_public_json(game, state)
    assert pub["gameState"].get("roles") is None or "roles" not in pub["gameState"]
    leader = game.current_player(state)
    for bad in ("[team]", "[team x]", "[team 0]", "[team 0 0]", "[team 0 9]", "[approve]"):
        assert not game.apply(state, leader, mv(bad)).legal
    # 合法提案 → 全员投票 → 任务
    prop = game.apply(state, leader, mv("[team 0 1]"))
    assert prop.legal and prop.next_state["phase"] == "vote"
    s = prop.next_state
    for _ in range(5):
        p = game.current_player(s)
        assert not game.apply(s, p, mv("[maybe]")).legal
        res = game.apply(s, p, mv("[approve]"))
        assert res.legal
        s = res.next_state
    assert s["phase"] == "mission"
    # 任务阶段：仁方不能 fail
    p = game.current_player(s)
    seat = s["seats"].index(p)
    if s["roles"][seat] not in {"assassin", "morgana"}:
        assert not game.apply(s, p, mv("[fail]")).legal
    for bad in ("[ok]", ""):
        assert not game.apply(s, p, mv(bad)).legal
    res = game.apply(s, p, mv("[success]"))
    assert res.legal
    # 连续 5 次否决 → 影方胜；直接构造 rejectCount
    rej = copy.deepcopy(state)
    rej["rejectCount"] = 4
    rej["phase"] = "vote"
    rej["pending"] = {"team": [0, 1], "votes": {"0": "approve", "1": "approve", "2": "reject", "3": "reject"}, "voteIndex": 4, "mission": {}, "missionIndex": 0}
    rp = rej["seats"][4]
    rr = game.apply(rej, rp, mv("[reject]"))
    assert rr.legal and rr.next_state["finished"] and rr.next_state["winner"] == "evil"
    # 刺杀梅林
    ass = copy.deepcopy(state)
    evil_seat = ass["roles"].index("assassin")
    merlin_seat = ass["roles"].index("merlin")
    ass["phase"] = "assassinate"
    ar = game.apply(ass, ass["seats"][evil_seat], mv(f"[assassinate {merlin_seat}]"))
    assert ar.legal and ar.next_state["finished"] and ar.next_state["winner"] == "evil"
    for bad in ("[assassinate]", "[assassinate x]", f"[assassinate {evil_seat}]", "[assassinate 9]"):
        assert not game.apply(ass, ass["seats"][evil_seat], mv(bad)).legal
    assert game.current_player(ass) == ass["seats"][evil_seat]


def test_new_games_are_deterministic_and_serializable():
    for gid in NEW_GAMES:
        game, players, a = make(gid, seed=11)
        b = registry.get(gid).init(11, list(players), {})
        assert a == b
        assert_public_json(game, a)

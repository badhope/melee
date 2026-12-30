"""v2.15.0 role/team contribution attribution and Werewolf Arena bidding experiment."""
from __future__ import annotations

import copy
import json

from services.match.archive import overview
from services.match.eventlog import EventLog
from services.match.insights import build_insights
from services.match.recap import build_recap
from services.match.role_stats import (
    ACTION_WEIGHT,
    CREDIT_METHOD,
    TEAM_WEIGHT,
    aggregate_role_leaderboard,
    build_role_stats,
)
from services.match.speaking_auction import choose_speaker, simulate_round


def _created(game: str, players: list[str], config: dict | None = None) -> dict:
    return {"seq": 0, "type": "match.created", "at": "2026-12-30T00:00:00Z", "payload": {"game": game, "players": players, "seed": 7, "config": config or {}}}


def _action(seq: int, player: str, effect: dict) -> dict:
    value = effect.get("action", "")
    if not value and effect.get("kind") == "hint":
        value = f"{effect.get('word', '')} {effect.get('count', '')}".strip()
    elif not value and effect.get("kind") == "reveal":
        value = str(effect.get("word", ""))
    return {
        "seq": seq,
        "type": "action.applied",
        "at": "2026-12-30T00:00:01Z",
        "player": player,
        "payload": {
            "action": {"kind": "guess", "value": str(value)},
            "effects": [effect],
            "elapsedMs": 1,
        },
    }


def _state(seq: int, game_state: dict) -> dict:
    return {"seq": seq, "type": "state.changed", "at": "2026-12-30T00:00:02Z", "payload": {"publicState": {"gameState": game_state}}}


def _ended(seq: int, payload: dict) -> dict:
    return {"seq": seq, "type": "match.ended", "at": "2026-12-30T00:00:03Z", "payload": payload}


def _coup_events() -> list[dict]:
    return [
        _created("coup", ["A", "B", "C"]),
        _action(1, "A", {"kind": "action", "action": "[tax]"}),
        _action(2, "B", {"kind": "action", "action": "[challenge]"}),
        _state(3, {"phase": "lose", "pending": {"kind": "lose", "loserSeat": 0}, "alive": [True, True, True]}),
        _action(4, "B", {"kind": "action", "action": "[reveal 0]"}),
        _state(5, {"phase": "action", "pending": None, "alive": [True, True, True]}),
        _action(6, "A", {"kind": "action", "action": "[steal 2]"}),
        _action(7, "C", {"kind": "action", "action": "[assassinate 0]"}),
        _action(8, "C", {"kind": "action", "action": "[coup 1]"}),
        _state(9, {"phase": "action", "pending": None, "alive": [True, False, False]}),
        _ended(10, {
            "winner": "A",
            "reason": "最后存活的玩家",
            "finalState": {
                "seats": ["A", "B", "C"],
                "gameState": {
                    "coins": [5, 2, 2],
                    "alive": [True, False, False],
                    "hands": [
                        [{"role": "duke", "revealed": False}, {"role": "contessa", "revealed": False}],
                        [{"role": "captain", "revealed": True}, {"role": "contessa", "revealed": True}],
                        [{"role": "assassin", "revealed": True}, {"role": "ambassador", "revealed": True}],
                    ],
                },
            },
        }),
    ]


def _codenames_events() -> list[dict]:
    return [
        _created("codenames", ["A", "B", "C", "D"], {"teams": 2, "teamSize": 2, "lang": "en"}),
        _action(1, "A", {"kind": "hint", "word": "Sea", "count": 2}),
        _action(2, "C", {"kind": "reveal", "word": "Ocean", "color": "red", "team": "red"}),
        _action(3, "C", {"kind": "reveal", "word": "Cloud", "color": "neutral", "team": "red"}),
        _action(4, "B", {"kind": "hint", "word": "Sky", "count": 2}),
        _action(5, "D", {"kind": "reveal", "word": "Moon", "color": "blue", "team": "blue"}),
        _action(6, "D", {"kind": "reveal", "word": "Desert", "color": "red", "team": "blue"}),
        _action(7, "C", {"kind": "reveal", "word": "Sun", "color": "red", "team": "red"}),
        _ended(8, {"winner": "red", "reason": "红队翻完全部己方词", "finalState": {"winner": "red"}}),
    ]


def _mafia_events() -> list[dict]:
    roles = {"0": "Mafia", "1": "Mafia", "2": "Detective", "3": "Doctor", "4": "Villager", "5": "Villager"}
    alive_all = [0, 1, 2, 3, 4, 5]
    return [
        _created("secret-mafia", ["A", "B", "C", "D", "E", "F"]),
        _action(1, "A", {"kind": "action", "action": "[5]"}),
        _state(2, {"phase": "NIGHT_MAFIA", "day_number": 1, "alive_players": alive_all}),
        _state(3, {"phase": "NIGHT_DOCTOR", "day_number": 1, "alive_players": alive_all}),
        _action(4, "D", {"kind": "action", "action": "[5]"}),
        _state(5, {"phase": "NIGHT_DETECTIVE", "day_number": 1, "alive_players": alive_all}),
        _action(6, "C", {"kind": "action", "action": "[0]"}),
        _state(7, {"phase": "DAY_DISCUSSION", "day_number": 1, "alive_players": alive_all}),
        _action(8, "E", {"kind": "guess", "value": "I suspect A."}),
        _state(9, {"phase": "DAY_VOTING", "day_number": 1, "alive_players": alive_all}),
        _action(10, "C", {"kind": "action", "action": "[0]"}),
        _action(11, "E", {"kind": "action", "action": "[0]"}),
        _action(12, "A", {"kind": "action", "action": "[4]"}),
        _state(13, {"phase": "DAY_VOTING", "day_number": 1, "alive_players": [1, 2, 3, 4, 5]}),
        _ended(14, {
            "winner": "village",
            "reason": "村民阵营获胜",
            "finalState": {
                "seats": ["A", "B", "C", "D", "E", "F"],
                "gameState": {
                    "phase": "DAY_VOTING", "day_number": 1,
                    "player_roles": roles,
                    "alive_players": [1, 2, 3, 4, 5],
                },
            },
        }),
    ]


def test_fixed_coup_replay_role_credit_and_event_immutability():
    events = _coup_events()
    before = copy.deepcopy(events)
    stats = build_role_stats(events)
    assert events == before, "role attribution must not mutate the replay events"
    assert stats["supported"] is True and stats["game"] == "coup" and stats["winner"] == "A"
    assert stats["creditMethod"] == CREDIT_METHOD
    assert stats["formula"]["actionWeight"] == ACTION_WEIGHT == 0.6
    assert stats["formula"]["teamWeight"] == TEAM_WEIGHT == 0.4
    by = {row["player"]: row for row in stats["players"]}
    assert by["A"]["role"] == "duke" and by["A"]["aliveAtEnd"] is True and by["A"]["won"] is True
    assert by["B"]["role"] == "captain" and by["B"]["aliveAtEnd"] is False
    assert by["C"]["role"] == "assassin" and by["C"]["roles"] == ["assassin", "ambassador"]
    assert by["A"]["actions"]["claims"] == 1 and by["A"]["actions"]["steals"] == 1
    assert by["B"]["actions"]["challenges"] == 1 and by["B"]["actions"]["challengeSuccess"] == 1
    assert by["C"]["actions"]["assassinations"] == 1 and by["C"]["actions"]["coups"] == 1
    assert by["B"]["actionPoints"] == 8.0  # challenge 3 + success 4 + reveal 1
    assert stats["mvp"] == "A"
    # Team/win credit changes order: C has the best action score but loses, A wins.
    assert by["C"]["actionScore"] == 100 and by["C"]["roleScore"] == 60
    assert by["A"]["roleScore"] == round(0.6 * by["A"]["actionScore"] + 40)
    assert by["A"]["roleScore"] > by["C"]["roleScore"]
    assert by["A"]["creditShare"] == 1.0 and by["B"]["creditShare"] == 1.0
    assert [row["player"] for row in stats["players"]] == ["A", "B", "C"]


def test_fixed_codenames_replay_captains_agents_and_team_share():
    stats = build_role_stats(_codenames_events())
    assert stats["game"] == "codenames" and stats["winner"] == "red"
    by = {row["player"]: row for row in stats["players"]}
    assert by["A"]["role"] == "captain" and by["A"]["team"] == "red" and by["A"]["won"] is True
    assert by["B"]["role"] == "captain" and by["B"]["team"] == "blue" and by["B"]["won"] is False
    assert by["C"]["role"] == "agent" and by["C"]["team"] == "red" and by["C"]["won"] is True
    assert by["D"]["role"] == "agent" and by["D"]["team"] == "blue"
    assert by["C"]["actions"] == {
        "hints": 0, "picks": 3, "correctPicks": 2, "wrongTeamPicks": 0, "neutralPicks": 1, "assassinPicks": 0,
    }
    assert by["D"]["actions"]["correctPicks"] == 1 and by["D"]["actions"]["wrongTeamPicks"] == 1
    assert by["A"]["actions"]["hints"] == 1 and by["B"]["actions"]["hints"] == 1
    # red: A hint 2, C 6-1+6=11; blue: B hint 2, D 6-2=4.
    assert by["C"]["actionPoints"] == 11.0 and by["D"]["actionPoints"] == 4.0
    assert by["C"]["actionScore"] == 100 and by["C"]["roleScore"] == 100 and stats["mvp"] == "C"
    assert by["A"]["roleScore"] == round(0.6 * by["A"]["actionScore"] + 40)
    assert by["B"]["roleScore"] == round(0.6 * by["B"]["actionScore"])
    red_share = by["A"]["creditShare"] + by["C"]["creditShare"]
    blue_share = by["B"]["creditShare"] + by["D"]["creditShare"]
    assert red_share == 1.0 and blue_share == 1.0
    assert by["C"]["creditShare"] > by["A"]["creditShare"]
    teams = {team["team"]: team for team in stats["teams"]}
    assert teams["red"]["won"] is True and teams["blue"]["won"] is False
    assert teams["red"]["players"] == ["A", "C"] and teams["blue"]["players"] == ["B", "D"]
    assert teams["red"]["creditShareTotal"] == 1.0 and teams["blue"]["creditShareTotal"] == 1.0


def test_fixed_secret_mafia_replay_roles_actions_and_team_credit():
    stats = build_role_stats(_mafia_events())
    assert stats["game"] == "secret-mafia" and stats["winner"] == "village"
    by = {row["player"]: row for row in stats["players"]}
    assert by["A"]["role"] == "mafia" and by["B"]["role"] == "mafia"
    assert by["C"]["role"] == "detective" and by["D"]["role"] == "doctor"
    assert by["E"]["role"] == "villager" and by["F"]["role"] == "villager"
    assert by["A"]["team"] == "mafia" and by["A"]["won"] is False
    assert by["C"]["team"] == "village" and by["C"]["won"] is True
    assert by["A"]["actions"]["mafiaKills"] == 1 and by["A"]["actions"]["votes"] == 1
    assert by["C"]["actions"]["investigations"] == 1 and by["C"]["actions"]["votes"] == 1
    assert by["D"]["actions"]["protects"] == 1 and by["D"]["actions"]["doctorSaves"] == 1
    assert by["E"]["actions"]["speeches"] == 1 and by["E"]["actions"]["votes"] == 1
    assert by["A"]["actionPoints"] == 20.0  # kill 12 + mafia vote 6 + survival 2
    assert by["C"]["actionPoints"] == 22.0  # investigation hit 12 + village vote 8 + survival 2
    assert by["D"]["actionPoints"] == 16.0  # protect 6 + save 8 + survival 2
    assert by["F"]["aliveAtEnd"] is True and by["A"]["aliveAtEnd"] is False and by["C"]["aliveAtEnd"] is True
    assert by["C"]["roleScore"] == 100 and stats["mvp"] == "C"
    assert by["A"]["actionScore"] > by["B"]["actionScore"]
    assert by["B"]["roleScore"] == round(0.6 * by["B"]["actionScore"])  # mafia lost: no team credit
    assert by["F"]["roleScore"] == round(0.6 * by["F"]["actionScore"] + 40)  # winning villager gets team credit
    assert by["F"]["roleScore"] > by["B"]["roleScore"]
    mafia_share = by["A"]["creditShare"] + by["B"]["creditShare"]
    village_share = sum(by[name]["creditShare"] for name in ("C", "D", "E", "F"))
    assert mafia_share == 1.0 and village_share == 1.0


def test_unsupported_game_and_insights_recap_integration():
    plain = [
        {"seq": 0, "type": "match.created", "at": "2026-12-30T00:00:00Z", "payload": {"game": "tic-tac-toe", "players": ["A", "B"]}},
        {"seq": 1, "type": "match.ended", "at": "2026-12-30T00:00:01Z", "payload": {"winner": "A", "reason": "three in a row"}},
    ]
    assert build_role_stats(plain) is None
    assert build_role_stats([]) is None
    assert build_insights(plain)["roleStats"] is None
    mafia_insights = build_insights(_mafia_events())
    assert mafia_insights["roleStats"]["game"] == "secret-mafia"
    assert mafia_insights["roleStats"]["mvp"] == "C"
    recap = build_recap(_codenames_events())
    assert recap["roleStats"]["game"] == "codenames" and recap["roleStats"]["mvp"] == "C"
    assert "roleStats" not in build_recap(plain) or build_recap(plain)["roleStats"] is None


def test_role_leaderboard_aggregation_is_consistent():
    c1 = build_role_stats(_codenames_events())
    c2 = copy.deepcopy(c1)
    # Second match: blue wins; same players keep captions/roles.
    c2["winner"] = "blue"
    for row in c2["players"]:
        row["won"] = row["team"] == "blue"
        row["roleScore"] = max(0, min(100, int(round(0.6 * row["actionScore"] + (40 if row["won"] else 0)))))
    board = aggregate_role_leaderboard([c1, c2, build_role_stats(_coup_events()), build_role_stats(_mafia_events())])
    assert board["creditMethod"] == CREDIT_METHOD and board["matches"] == 4
    assert set(board["games"]) == {"secret-mafia", "coup", "codenames"}
    entries = {(item["game"], item["role"], item["player"]): item for item in board["entries"]}
    captain_a = entries[("codenames", "captain", "A")]
    assert captain_a["matches"] == 2 and captain_a["wins"] == 1 and captain_a["winRate"] == 50.0
    assert captain_a["roleScore"] == round((c1 and next(r for r in c1["players"] if r["player"] == "A")["roleScore"]
                                           + next(r for r in c2["players"] if r["player"] == "A")["roleScore"]) / 2, 1)
    mafia_c = entries[("secret-mafia", "detective", "C")]
    assert mafia_c["matches"] == 1 and mafia_c["wins"] == 1 and mafia_c["roleScore"] == 100.0 and mafia_c["mvpCount"] == 1
    assert board["entries"] == sorted(
        board["entries"],
        key=lambda item: (-item["roleScore"], -item["matches"], -item["wins"], item["player"], item["role"]),
    )
    assert aggregate_role_leaderboard([])["entries"] == []


def test_archive_overview_exposes_role_leaderboard_only_for_native_melee(tmp_path):
    db = tmp_path / "roles.db"
    log = EventLog.open(db, "m_codename_roles")
    log.create_match("codenames", 7, ["A", "B", "C", "D"])
    for event in _codenames_events():
        if event["type"] == "match.ended":
            log.append_terminal(event["payload"])
        else:
            log.append(event["type"], event["payload"], player=event.get("player"))
    log.close()
    import sqlite3

    conn = sqlite3.connect(db)
    conn.execute("UPDATE matches SET source = 'melee' WHERE match_id = 'm_codename_roles'")
    conn.commit()
    conn.close()
    data = overview(db, "zh")
    board = data["roleLeaderboard"]
    assert board["matches"] == 1 and board["creditMethod"] == CREDIT_METHOD
    assert {item["game"] for item in board["entries"]} == {"codenames"}
    top = board["entries"][0]
    assert top["player"] == "C" and top["role"] == "agent" and top["roleScore"] == 100.0
    assert top["roleLabel"]["zh"] == "队员"
    imported = overview(db, "zh", source="import")
    assert imported["roleLeaderboard"]["entries"] == []


def test_speaking_auction_werwolf_rules_are_deterministic_and_bounded():
    players = ["A", "B", "C", "D", "E", "F"]
    unique = choose_speaker(players, {"A": 5, "B": 2, "C": 2}, seed=1)
    assert unique["speaker"] == "A" and unique["topBid"] == 5 and unique["tied"] == ["A"]
    # Same bids + same seed => identical result; previous speaker is excluded.
    first = choose_speaker(players, {"A": 3, "B": 3, "C": 1}, seed=42, previous_speaker="A", previous_dialogue="I suspect B")
    second = choose_speaker(players, {"A": 3, "B": 3, "C": 1}, seed=42, previous_speaker="A", previous_dialogue="I suspect B")
    assert first == second
    assert first["eligible"] == ["B", "C", "D", "E", "F"] and first["speaker"] == "B"
    assert first["weights"] == {"B": 2}
    # No previous dialogue: A/B tie is ~50/50; mentioning B doubles B's tie weight (~66%).
    plain = {"A": 0, "B": 0}
    mentioned = {"A": 0, "B": 0}
    for seed in range(1200):
        plain[choose_speaker(["A", "B"], {"A": 3, "B": 3}, seed=seed)["speaker"]] += 1
        mentioned[choose_speaker(["A", "B"], {"A": 3, "B": 3}, seed=seed, previous_dialogue="B is quiet")["speaker"]] += 1
    assert 520 <= plain["A"] <= 680 and 520 <= plain["B"] <= 680
    assert 730 <= mentioned["B"] <= 870 and mentioned["B"] > mentioned["A"]
    # Previous speaker excluded when tied with them; invalid / negative bids clamp to 0.
    excluded = choose_speaker(["A", "B"], {"A": 9, "B": 2}, seed=3, previous_speaker="A")
    assert excluded["speaker"] == "B"
    clamped = choose_speaker(["A", "B"], {"A": "bad", "B": -5}, seed=0)
    assert clamped["topBid"] == 0 and clamped["speaker"] in {"A", "B"}
    assert simulate_round(["A", "B"], {"A": 1, "B": 0}, seed=0)["speaker"] == "A"
    assert choose_speaker([], {}, seed=0)["speaker"] is None
    assert choose_speaker(["A"], {"A": 1}, previous_speaker="A")["speaker"] == "A"

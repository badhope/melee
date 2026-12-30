"""Multiplayer role / team contribution attribution (pure, event-log only).

Inspired by Kaggle Game Arena's role-aware scoring and credit assignment:
every player gets a role/team, key actions, survival facts, an action score
and a role score in which team outcome contributes 40% credit. It only reads
the append-only event stream and never touches season 1v1 Elo/standings.

Formula: roleScore = round(0.60 * actionScore + 0.40 * teamCredit * 100)
where actionScore is action points normalised against the best player in the
same match (>0 clamped) and teamCredit is 1 for winners / 0 otherwise.
"""

from __future__ import annotations

from typing import Any

ROLE_GAMES = ("secret-mafia", "coup", "codenames")
ACTION_WEIGHT = 0.60
TEAM_WEIGHT = 0.40
CREDIT_METHOD = "action-60-team-40-v1"

ROLE_LABELS: dict[str, dict[str, str]] = {
    "mafia": {"zh": "黑手党", "en": "Mafia"},
    "detective": {"zh": "侦探 / 预言家", "en": "Detective / Seer"},
    "doctor": {"zh": "医生", "en": "Doctor"},
    "villager": {"zh": "村民", "en": "Villager"},
    "duke": {"zh": "公爵", "en": "Duke"},
    "assassin": {"zh": "刺客", "en": "Assassin"},
    "captain": {"zh": "队长", "en": "Captain"},
    "ambassador": {"zh": "大使", "en": "Ambassador"},
    "contessa": {"zh": "伯爵夫人", "en": "Contessa"},
    "captain_agent": {"zh": "队长", "en": "Captain"},
    "agent": {"zh": "队员", "en": "Agent"},
    "unknown": {"zh": "未知", "en": "Unknown"},
}
TEAM_LABELS: dict[str, dict[str, str]] = {
    "mafia": {"zh": "黑手党阵营", "en": "Mafia team"},
    "village": {"zh": "村民阵营", "en": "Village team"},
    "red": {"zh": "红队", "en": "Red team"},
    "blue": {"zh": "蓝队", "en": "Blue team"},
    "solo": {"zh": "独立作战", "en": "Solo"},
}
for _index in range(3, 9):
    TEAM_LABELS[f"team{_index}"] = {"zh": f"第 {_index} 队", "en": f"Team {_index}"}


def _labels(table: dict[str, dict[str, str]], key: str) -> dict[str, str]:
    return dict(table.get(key) or {"zh": key, "en": key})


def _end_payload(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    ended = [event for event in events if event.get("type") == "match.ended"]
    return (ended[-1].get("payload") or {}) if ended else None


def _created_payload(events: list[dict[str, Any]]) -> dict[str, Any]:
    created = next((event for event in events if event.get("type") == "match.created"), None)
    return (created or {}).get("payload") or {}


def _applied_effect(event: dict[str, Any]) -> dict[str, Any]:
    payload = event.get("payload") or {}
    effects = payload.get("effects")
    if isinstance(effects, list) and effects and isinstance(effects[0], dict):
        return effects[0]
    effect = payload.get("effect")
    if isinstance(effect, dict):
        return effect
    action = payload.get("action")
    if isinstance(action, dict):
        return {"kind": str(action.get("kind") or "action"), "action": str(action.get("value") or "")}
    return {}


def _action_text(effect: dict[str, Any]) -> str:
    raw = effect.get("action")
    if isinstance(raw, str):
        return raw.strip()
    return ""


# ---------------------------------------------------------------------------
# Codenames
# ---------------------------------------------------------------------------


def _codenames_team_plan(players: list[str], config: dict[str, Any]) -> tuple[list[str], dict[str, str], set[str]]:
    teams = int(config.get("teams") or 2)
    team_size = int(config.get("teamSize") or 2)
    if teams < 2:
        teams = 2
    if team_size < 2:
        team_size = 2
    if len(players) < teams * team_size:
        teams = 2
        team_size = max(2, len(players) // 2) if len(players) >= 4 else 2
    names = ["red", "blue"] + [f"team{index + 1}" for index in range(2, teams)]
    team_of: dict[str, str] = {}
    captains: set[str] = set()
    for index, name in enumerate(names):
        if index < len(players):
            team_of[players[index]] = name
            captains.add(players[index])
    for round_index in range(team_size - 1):
        for team_index, name in enumerate(names):
            slot = teams + round_index * teams + team_index
            if slot < len(players):
                team_of[players[slot]] = name
    return names, team_of, captains


def _codenames(events: list[dict[str, Any]]) -> dict[str, Any]:
    created = _created_payload(events)
    players = [str(p) for p in created.get("players") or []]
    config = created.get("config") if isinstance(created.get("config"), dict) else {}
    ended = _end_payload(events) or {}
    winner = ended.get("winner")
    team_names, team_of, captains = _codenames_team_plan(players, config)
    raw = {player: 0.0 for player in players}
    metrics: dict[str, dict[str, Any]] = {
        player: {
            "role": "captain" if player in captains else "agent",
            "team": team_of.get(player, "red"),
            "hints": 0, "picks": 0, "correctPicks": 0, "wrongTeamPicks": 0,
            "neutralPicks": 0, "assassinPicks": 0, "forfeited": False,
        }
        for player in players
    }
    key_actions: dict[str, list[dict[str, Any]]] = {player: [] for player in players}
    hint_count = 0
    for event in events:
        if event.get("type") != "action.applied":
            continue
        player = str(event.get("player") or "")
        if player not in raw:
            continue
        effect = _applied_effect(event)
        kind = str(effect.get("kind") or "")
        seq = int(event.get("seq") or 0)
        if kind == "hint":
            hint_count += 1
            raw[player] += 2.0
            metrics[player]["hints"] += 1
            key_actions[player].append({
                "seq": seq, "type": "hint", "points": 2.0,
                "label": {"zh": f"线索「{effect.get('word', '')}」×{effect.get('count', '')}", "en": f"Clue \"{effect.get('word', '')}\" ×{effect.get('count', '')}"},
            })
        elif kind == "reveal":
            color = str(effect.get("color") or "")
            team = metrics[player]["team"]
            metrics[player]["picks"] += 1
            if color == team:
                raw[player] += 6.0
                metrics[player]["correctPicks"] += 1
                label = {"zh": f"翻中己方词「{effect.get('word', '')}」", "en": f"Correct own word \"{effect.get('word', '')}\""}
                points = 6.0
            elif color == "assassin":
                raw[player] -= 10.0
                metrics[player]["assassinPicks"] += 1
                label = {"zh": f"翻到刺客「{effect.get('word', '')}」", "en": f"Hit assassin \"{effect.get('word', '')}\""}
                points = -10.0
            elif color == "neutral":
                raw[player] -= 1.0
                metrics[player]["neutralPicks"] += 1
                label = {"zh": f"翻到中立「{effect.get('word', '')}」", "en": f"Neutral word \"{effect.get('word', '')}\""}
                points = -1.0
            else:
                raw[player] -= 2.0
                metrics[player]["wrongTeamPicks"] += 1
                label = {"zh": f"翻到对方词「{effect.get('word', '')}」", "en": f"Opponent word \"{effect.get('word', '')}\""}
                points = -2.0
            key_actions[player].append({"seq": seq, "type": "reveal", "points": points, "label": label})
        elif kind == "forfeit":
            raw[player] -= 5.0
            metrics[player]["forfeited"] = True
            key_actions[player].append({"seq": seq, "type": "forfeit", "points": -5.0, "label": {"zh": "弃权", "en": "Forfeit"}})
    rows: list[dict[str, Any]] = []
    for player in players:
        info = metrics[player]
        won = bool(winner) and info["team"] == winner
        rows.append({
            "player": player,
            "role": "captain" if info["role"] == "captain" else "agent",
            "roles": ["captain" if info["role"] == "captain" else "agent"],
            "team": info["team"],
            "won": won,
            "aliveAtEnd": True,
            "roundsSurvived": hint_count,
            "forfeited": info["forfeited"],
            "actionPoints": round(raw[player], 2),
            "actions": {
                "hints": info["hints"], "picks": info["picks"], "correctPicks": info["correctPicks"],
                "wrongTeamPicks": info["wrongTeamPicks"], "neutralPicks": info["neutralPicks"],
                "assassinPicks": info["assassinPicks"],
            },
            "keyActions": key_actions[player],
        })
    return {
        "game": "codenames",
        "winner": winner,
        "rows": rows,
        "teamNames": team_names,
        "teamOf": {row["player"]: row["team"] for row in rows},
    }


# ---------------------------------------------------------------------------
# Coup
# ---------------------------------------------------------------------------


def _coup(events: list[dict[str, Any]]) -> dict[str, Any]:
    created = _created_payload(events)
    players = [str(p) for p in created.get("players") or []]
    ended = _end_payload(events) or {}
    final_state = ended.get("finalState") if isinstance(ended.get("finalState"), dict) else {}
    game_state = final_state.get("gameState") if isinstance(final_state.get("gameState"), dict) else {}
    seats = [str(p) for p in final_state.get("seats") or players]
    hands = game_state.get("hands") if isinstance(game_state.get("hands"), list) else []
    alive = game_state.get("alive") if isinstance(game_state.get("alive"), list) else []
    winner = ended.get("winner")
    seat_of = {player: index for index, player in enumerate(seats)}
    raw = {player: 0.0 for player in players}
    state_snapshots: dict[str, int] = {player: 0 for player in players}
    state_events = [(index, event) for index, event in enumerate(events) if event.get("type") == "state.changed"]
    for _, event in state_events:
        public = (event.get("payload") or {}).get("publicState") or {}
        gs = public.get("gameState") or {}
        alive_flags = gs.get("alive") or []
        for index, flag in enumerate(alive_flags):
            if index < len(seats) and flag and seats[index] in state_snapshots:
                state_snapshots[seats[index]] += 1
    metrics: dict[str, dict[str, Any]] = {
        player: {
            "claims": 0, "coups": 0, "assassinations": 0, "steals": 0, "challenges": 0,
            "challengeSuccess": 0, "blocks": 0, "reveals": 0, "coins": 0, "forfeited": False,
            "total": 0,
        }
        for player in players
    }
    key_actions: dict[str, list[dict[str, Any]]] = {player: [] for player in players}
    # map each applied event index -> next public gameState
    for index, event in enumerate(events):
        if event.get("type") != "action.applied":
            continue
        player = str(event.get("player") or "")
        if player not in raw:
            continue
        effect = _applied_effect(event)
        text = _action_text(effect).strip("[]").lower()
        parts = text.split() if text else []
        kind = parts[0] if parts else ""
        seq = int(event.get("seq") or 0)
        metrics[player]["total"] += 1
        points = 0.0
        label = {"zh": text or "动作", "en": text or "action"}
        if kind == "income":
            points = 1.0; metrics[player]["coins"] += 1
        elif kind == "foreign_aid":
            points = 2.0; metrics[player]["coins"] += 1; label = {"zh": "外援 +2", "en": "Foreign aid +2"}
        elif kind == "tax":
            points = 3.0; metrics[player]["claims"] += 1; label = {"zh": "征税（声称公爵）", "en": "Tax (claims Duke)"}
        elif kind == "steal":
            points = 5.0; metrics[player]["steals"] += 1; label = {"zh": "抢劫", "en": "Steal"}
        elif kind == "coup":
            points = 9.0; metrics[player]["coups"] += 1; label = {"zh": "政变", "en": "Coup"}
        elif kind == "assassinate":
            points = 7.0; metrics[player]["assassinations"] += 1; label = {"zh": "刺杀", "en": "Assassinate"}
        elif kind == "exchange":
            points = 2.0; metrics[player]["claims"] += 1; label = {"zh": "交换（声称大使）", "en": "Exchange (claims Ambassador)"}
        elif kind == "challenge":
            points = 3.0; metrics[player]["challenges"] += 1; label = {"zh": "质疑", "en": "Challenge"}
            # look ahead to the next state.changed to see who lost the challenge
            next_gs: dict[str, Any] = {}
            for later in events[index + 1:]:
                if later.get("type") == "state.changed":
                    next_gs = (((later.get("payload") or {}).get("publicState") or {}).get("gameState") or {})
                    break
            pending = next_gs.get("pending") if isinstance(next_gs.get("pending"), dict) else {}
            loser = pending.get("loserSeat")
            if next_gs.get("phase") == "lose" and loser is not None and int(loser) != seat_of.get(player, -1):
                points += 4.0
                metrics[player]["challengeSuccess"] += 1
                label = {"zh": "质疑成功", "en": "Successful challenge"}
        elif kind == "block":
            points = 2.0; metrics[player]["blocks"] += 1; label = {"zh": f"阻挡（{parts[1] if len(parts) > 1 else ''}）", "en": f"Block ({parts[1] if len(parts) > 1 else ''})"}
        elif kind == "reveal":
            points = 1.0; metrics[player]["reveals"] += 1; label = {"zh": "翻开身份", "en": "Reveal role"}
        elif kind == "keep":
            points = 1.0; label = {"zh": "保留交换牌", "en": "Keep exchange"}
        elif kind == "forfeit":
            points = -5.0; metrics[player]["forfeited"] = True; label = {"zh": "弃权", "en": "Forfeit"}
        elif kind == "pass":
            points = 0.0; label = {"zh": "过", "en": "Pass"}
        else:
            points = 0.5
        raw[player] += points
        if points != 0:
            key_actions[player].append({"seq": seq, "type": kind or "action", "points": points, "label": label})
    rows: list[dict[str, Any]] = []
    for player in players:
        seat = seat_of.get(player, -1)
        hand = hands[seat] if 0 <= seat < len(hands) and isinstance(hands[seat], list) else []
        roles: list[str] = []
        for card in hand:
            if isinstance(card, dict) and card.get("role"):
                role = str(card["role"]).lower()
                if role not in roles:
                    roles.append(role)
        primary = "unknown"
        if 0 <= seat < len(hands) and isinstance(hands[seat], list):
            unrevealed = [c for c in hands[seat] if isinstance(c, dict) and not c.get("revealed") and c.get("role")]
            picked = unrevealed[0] if unrevealed else next((c for c in hands[seat] if isinstance(c, dict) and c.get("role")), None)
            if picked:
                primary = str(picked["role"]).lower()
        if not roles and primary != "unknown":
            roles = [primary]
        alive_at_end = bool(alive[seat]) if 0 <= seat < len(alive) else False
        won = bool(winner) and winner == player
        if alive_at_end:
            raw[player] += 3.0
        rows.append({
            "player": player,
            "role": primary,
            "roles": roles or [primary],
            "team": "solo",
            "won": won,
            "aliveAtEnd": alive_at_end,
            "roundsSurvived": state_snapshots.get(player, 0),
            "forfeited": metrics[player]["forfeited"],
            "actionPoints": round(raw[player], 2),
            "actions": {key: value for key, value in metrics[player].items() if key != "forfeited"},
            "keyActions": key_actions[player],
        })
    return {"game": "coup", "winner": winner, "rows": rows, "teamNames": ["solo"], "teamOf": {row["player"]: "solo" for row in rows}}


# ---------------------------------------------------------------------------
# Secret Mafia (TextArena Werewolf-like roles)
# ---------------------------------------------------------------------------


def _norm_mafia_role(raw_role: Any) -> str:
    role = str(raw_role or "").strip().lower()
    if "mafia" in role or "wolf" in role:
        return "mafia"
    if "detective" in role or "seer" in role:
        return "detective"
    if "doctor" in role or "heal" in role:
        return "doctor"
    if "villager" in role or "town" in role:
        return "villager"
    return role or "villager"


def _secret_mafia(events: list[dict[str, Any]]) -> dict[str, Any]:
    created = _created_payload(events)
    players = [str(p) for p in created.get("players") or []]
    ended = _end_payload(events) or {}
    final_state = ended.get("finalState") if isinstance(ended.get("finalState"), dict) else {}
    game_state = final_state.get("gameState") if isinstance(final_state.get("gameState"), dict) else {}
    seats = [str(p) for p in final_state.get("seats") or players]
    roles_raw = game_state.get("player_roles") if isinstance(game_state.get("player_roles"), dict) else {}
    role_of: dict[str, str] = {}
    for key, value in roles_raw.items():
        try:
            seat = int(key)
        except (TypeError, ValueError):
            continue
        if 0 <= seat < len(seats):
            role_of[seats[seat]] = _norm_mafia_role(value)
    for player in players:
        role_of.setdefault(player, "villager")
    alive_raw = game_state.get("alive_players") if isinstance(game_state.get("alive_players"), list) else []
    alive_at_end = {seats[int(seat)] for seat in alive_raw if str(seat).lstrip("-").isdigit() and 0 <= int(seat) < len(seats)} if alive_raw else set(players)
    winner = str(ended.get("winner") or "").lower()
    raw: dict[str, float] = {player: 0.0 for player in players}
    metrics: dict[str, dict[str, Any]] = {
        player: {
            "nightActions": 0, "votes": 0, "speeches": 0, "mafiaKills": 0, "protects": 0,
            "investigations": 0, "doctorSaves": 0, "forfeited": False,
        }
        for player in players
    }
    key_actions: dict[str, list[dict[str, Any]]] = {player: [] for player in players}
    states: list[dict[str, Any]] = []
    # Discover the opening phase/day before processing the first action: a
    # state.changed follows the first applied action in the event stream.
    first_state: dict[str, Any] = {}
    for event in events:
        if event.get("type") == "state.changed":
            candidate = ((event.get("payload") or {}).get("publicState") or {}).get("gameState") or {}
            if isinstance(candidate, dict) and candidate.get("phase"):
                first_state = candidate
                break
    current_phase = str(first_state.get("phase") or "")
    current_day = int(first_state.get("day_number") or 1)
    first_phase = current_phase
    mafia_target_by_day: dict[int, str] = {}
    doctor_target_by_day: dict[int, str] = {}
    last_alive_day: dict[str, int] = {player: 0 for player in players}
    for event in events:
        if event.get("type") == "state.changed":
            public = (event.get("payload") or {}).get("publicState") or {}
            gs = public.get("gameState") or {}
            if isinstance(gs, dict) and gs.get("phase"):
                current_phase = str(gs.get("phase") or "")
                if not first_phase:
                    first_phase = current_phase
                current_day = int(gs.get("day_number") or current_day)
                states.append(gs)
                alive_list = gs.get("alive_players") if isinstance(gs.get("alive_players"), list) else []
                for seat in alive_list:
                    try:
                        index = int(seat)
                    except (TypeError, ValueError):
                        continue
                    if 0 <= index < len(seats):
                        last_alive_day[seats[index]] = max(last_alive_day.get(seats[index], 0), current_day)
        elif event.get("type") == "action.applied":
            player = str(event.get("player") or "")
            if player not in raw:
                continue
            effect = _applied_effect(event)
            action = (event.get("payload") or {}).get("action")
            kind = str((action or {}).get("kind") if isinstance(action, dict) else effect.get("kind") or "")
            if kind == "forfeit" or effect.get("kind") == "forfeit":
                raw[player] -= 5.0
                metrics[player]["forfeited"] = True
                key_actions[player].append({"seq": int(event.get("seq") or 0), "type": "forfeit", "points": -5.0, "label": {"zh": "弃权", "en": "Forfeit"}})
                continue
            text = _action_text(effect).strip()
            phase = current_phase or first_phase or ""
            role = role_of.get(player, "villager")
            team = "mafia" if role == "mafia" else "village"
            seq = int(event.get("seq") or 0)
            if text.startswith("[") and text.endswith("]"):
                inner = text[1:-1].strip()
                try:
                    target_seat = int(inner)
                except ValueError:
                    target_seat = -1
                target_player = seats[target_seat] if 0 <= target_seat < len(seats) else ""
                target_role = role_of.get(target_player, "")
                if phase == "NIGHT_MAFIA":
                    metrics[player]["nightActions"] += 1
                    metrics[player]["mafiaKills"] += 1
                    points = 8.0 + (4.0 if target_player and target_role != "mafia" else -6.0 if target_role == "mafia" else 0.0)
                    raw[player] += points
                    mafia_target_by_day[current_day] = target_player
                    key_actions[player].append({"seq": seq, "type": "mafia_kill", "points": points, "label": {"zh": f"夜晚击杀 {target_player}", "en": f"Night kill {target_player}"}})
                elif phase == "NIGHT_DOCTOR":
                    metrics[player]["nightActions"] += 1
                    metrics[player]["protects"] += 1
                    raw[player] += 6.0
                    doctor_target_by_day[current_day] = target_player
                    key_actions[player].append({"seq": seq, "type": "protect", "points": 6.0, "label": {"zh": f"保护 {target_player}", "en": f"Protect {target_player}"}})
                elif phase == "NIGHT_DETECTIVE":
                    metrics[player]["nightActions"] += 1
                    metrics[player]["investigations"] += 1
                    hit = bool(target_player and target_role == "mafia")
                    points = 6.0 + (6.0 if hit else 2.0)
                    raw[player] += points
                    key_actions[player].append({"seq": seq, "type": "investigate", "points": points, "label": {"zh": f"查验 {target_player}（{'命中黑手党' if hit else '村民阵营'}）", "en": f"Investigate {target_player} ({'mafia' if hit else 'village'})"}})
                elif phase == "DAY_VOTING":
                    metrics[player]["votes"] += 1
                    if team == "mafia":
                        delta = 4.0 if target_role != "mafia" else -4.0
                    else:
                        delta = 6.0 if target_role == "mafia" else -2.0
                    raw[player] += 2.0 + delta
                    key_actions[player].append({"seq": seq, "type": "vote", "points": 2.0 + delta, "label": {"zh": f"投票 {target_player}", "en": f"Vote {target_player}"}})
                else:
                    raw[player] += 1.0
                    metrics[player]["speeches"] += 1
            else:
                if phase == "DAY_DISCUSSION":
                    if metrics[player]["speeches"] < 6:
                        raw[player] += 1.0
                    metrics[player]["speeches"] += 1
                    key_actions[player].append({"seq": seq, "type": "speech", "points": 1.0, "label": {"zh": "公开发言", "en": "Day speech"}})
    # Doctor save bonus: same target as mafia in the same night.
    for player in players:
        if role_of.get(player) != "doctor":
            continue
        for day, protected in doctor_target_by_day.items():
            killed = mafia_target_by_day.get(day)
            if protected and killed and protected == killed:
                raw[player] += 8.0
                metrics[player]["doctorSaves"] += 1
                key_actions[player].append({
                    "seq": 0, "type": "doctor_save", "points": 8.0,
                    "label": {"zh": f"第 {day} 夜成功救下 {protected}", "en": f"Saved {protected} on night {day}"},
                })
    max_day = max(last_alive_day.values(), default=0)
    rows: list[dict[str, Any]] = []
    for player in players:
        role = role_of.get(player, "villager")
        team = "mafia" if role == "mafia" else "village"
        won = bool(winner) and winner == team
        rounds = last_alive_day.get(player, max_day if alive_at_end else 0) or (max_day if player in alive_at_end else 0)
        raw[player] += 2.0 * min(int(rounds), 5)
        rows.append({
            "player": player,
            "role": role,
            "roles": [role],
            "team": team,
            "won": won,
            "aliveAtEnd": player in alive_at_end,
            "roundsSurvived": int(rounds),
            "forfeited": metrics[player]["forfeited"],
            "actionPoints": round(raw[player], 2),
            "actions": {key: value for key, value in metrics[player].items() if key != "forfeited"},
            "keyActions": key_actions[player],
        })
    return {"game": "secret-mafia", "winner": winner or None, "rows": rows, "teamNames": ["mafia", "village"], "teamOf": {row["player"]: row["team"] for row in rows}}


# ---------------------------------------------------------------------------
# Aggregation / normalisation
# ---------------------------------------------------------------------------


def _finalize(game: str, winner: Any, rows: list[dict[str, Any]], team_names: list[str]) -> dict[str, Any]:
    if not rows:
        return {"supported": True, "game": game, "winner": winner, "players": [], "teams": [], "mvp": None,
                "creditMethod": CREDIT_METHOD, "formula": {"actionWeight": ACTION_WEIGHT, "teamWeight": TEAM_WEIGHT}}
    positive = {row["player"]: max(0.0, float(row["actionPoints"])) for row in rows}
    top_raw = max(positive.values(), default=0.0)
    team_totals: dict[str, float] = {}
    team_sizes: dict[str, int] = {}
    for row in rows:
        team = str(row["team"])
        team_totals[team] = team_totals.get(team, 0.0) + positive[row["player"]]
        team_sizes[team] = team_sizes.get(team, 0) + 1
    players: list[dict[str, Any]] = []
    for row in rows:
        action_score = round(100.0 * positive[row["player"]] / top_raw) if top_raw > 0 else 0
        team_credit = 1 if row["won"] else 0
        role_score = max(0, min(100, int(round(ACTION_WEIGHT * action_score + TEAM_WEIGHT * team_credit * 100))))
        team = str(row["team"])
        total = team_totals.get(team, 0.0)
        if game == "coup" or team == "solo":
            share = 1.0
        elif total > 0:
            share = round(positive[row["player"]] / total, 3)
        else:
            share = round(1.0 / max(1, team_sizes.get(team, 1)), 3)
        key_actions = sorted(
            (item for item in row.get("keyActions") or [] if isinstance(item, dict) and float(item.get("points") or 0) != 0),
            key=lambda item: (-abs(float(item.get("points") or 0)), int(item.get("seq") or 0)),
        )[:6]
        key_actions = sorted(key_actions, key=lambda item: int(item.get("seq") or 0))
        role = str(row.get("role") or "unknown")
        players.append({
            "player": row["player"],
            "role": role,
            "roleLabel": _labels(ROLE_LABELS, role),
            "roles": list(row.get("roles") or [role]),
            "team": team,
            "teamLabel": _labels(TEAM_LABELS, team),
            "won": bool(row["won"]),
            "aliveAtEnd": bool(row["aliveAtEnd"]),
            "roundsSurvived": int(row.get("roundsSurvived") or 0),
            "forfeited": bool(row.get("forfeited")),
            "actionPoints": round(float(row["actionPoints"]), 2),
            "actionScore": action_score,
            "teamCredit": team_credit,
            "roleScore": role_score,
            "creditShare": share,
            "actions": dict(row.get("actions") or {}),
            "keyActions": key_actions,
        })
    ranked = sorted(
        players,
        key=lambda item: (-item["roleScore"], -item["actionScore"], -int(item["won"]), item["player"]),
    )
    mvp = ranked[0]["player"] if ranked else None
    for item in players:
        item["mvp"] = item["player"] == mvp
    teams = []
    for team in team_names:
        members = [item for item in players if item["team"] == team]
        if not members:
            continue
        teams.append({
            "team": team,
            "teamLabel": _labels(TEAM_LABELS, team),
            "won": any(item["won"] for item in members),
            "players": [item["player"] for item in members],
            "actionPoints": round(sum(item["actionPoints"] for item in members), 2),
            "roleScore": round(sum(item["roleScore"] for item in members) / len(members), 1),
            "creditShareTotal": round(sum(item["creditShare"] for item in members), 3),
        })
    return {
        "supported": True,
        "game": game,
        "winner": winner,
        "creditMethod": CREDIT_METHOD,
        "formula": {
            "actionWeight": ACTION_WEIGHT,
            "teamWeight": TEAM_WEIGHT,
            "note": "roleScore = 60% normalised action score + 40% team result credit; never mixed into 1v1 Elo",
        },
        "players": players,
        "teams": teams,
        "mvp": mvp,
        "ranking": [item["player"] for item in ranked],
    }


def build_role_stats(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Return role stats for a supported multiplayer match, else None."""
    if not isinstance(events, list) or not events:
        return None
    created = _created_payload(events)
    game = str(created.get("game") or "")
    if game not in ROLE_GAMES:
        return None
    if game == "secret-mafia":
        data = _secret_mafia(events)
    elif game == "coup":
        data = _coup(events)
    else:
        data = _codenames(events)
    return _finalize(game, data.get("winner"), data.get("rows") or [], data.get("teamNames") or [])


def aggregate_role_leaderboard(role_stats_list: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate per-match role stats into a role/player leaderboard."""
    buckets: dict[tuple[str, str, str], dict[str, Any]] = {}
    match_count = 0
    for stats in role_stats_list:
        if not isinstance(stats, dict) or not stats.get("supported"):
            continue
        game = str(stats.get("game") or "")
        if game not in ROLE_GAMES:
            continue
        match_count += 1
        for row in stats.get("players") or []:
            player = str(row.get("player") or "")
            role = str(row.get("role") or "unknown")
            if not player:
                continue
            key = (game, role, player)
            entry = buckets.setdefault(key, {
                "player": player, "game": game, "role": role,
                "roleLabel": dict(row.get("roleLabel") or _labels(ROLE_LABELS, role)),
                "matches": 0, "wins": 0, "actionTotal": 0.0, "roleScoreTotal": 0.0,
                "bestRoleScore": 0, "correctPicks": 0, "votes": 0, "nightActions": 0,
                "mvpCount": 0,
            })
            entry["matches"] += 1
            entry["wins"] += 1 if row.get("won") else 0
            entry["actionTotal"] += float(row.get("actionScore") or 0)
            entry["roleScoreTotal"] += float(row.get("roleScore") or 0)
            entry["bestRoleScore"] = max(entry["bestRoleScore"], int(row.get("roleScore") or 0))
            entry["mvpCount"] += 1 if row.get("mvp") else 0
            actions = row.get("actions") or {}
            entry["correctPicks"] += int(actions.get("correctPicks") or 0)
            entry["votes"] += int(actions.get("votes") or 0)
            entry["nightActions"] += int(actions.get("nightActions") or 0)
    entries: list[dict[str, Any]] = []
    for entry in buckets.values():
        matches = entry["matches"]
        entries.append({
            "player": entry["player"],
            "game": entry["game"],
            "role": entry["role"],
            "roleLabel": entry["roleLabel"],
            "matches": matches,
            "wins": entry["wins"],
            "winRate": round(entry["wins"] / matches * 100, 1) if matches else 0.0,
            "avgActionScore": round(entry["actionTotal"] / matches, 1) if matches else 0.0,
            "avgRoleScore": round(entry["roleScoreTotal"] / matches, 1) if matches else 0.0,
            "roleScore": round(entry["roleScoreTotal"] / matches, 1) if matches else 0.0,
            "bestRoleScore": entry["bestRoleScore"],
            "mvpCount": entry["mvpCount"],
            "correctPicks": entry["correctPicks"],
            "votes": entry["votes"],
            "nightActions": entry["nightActions"],
        })
    entries.sort(key=lambda item: (-item["roleScore"], -item["matches"], -item["wins"], item["player"], item["role"]))
    return {
        "creditMethod": CREDIT_METHOD,
        "matches": match_count,
        "games": [game for game in ROLE_GAMES if any(item["game"] == game for item in entries)],
        "totalEntries": len(entries),
        "entries": entries[:30],
    }

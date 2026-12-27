"""赛季：角色档案、循环赛程、积分。

积分用 OpenSkill（多对局更稳，且能给出不确定性），Elo 仅作展示。
所有更新都可从「已结束的比赛列表」幂等重算——这是验收条件之一。
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Any

from openskill.models import PlackettLuce

SCHEMA = """
CREATE TABLE IF NOT EXISTS seasons (
  season_id  TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  created_at TEXT NOT NULL,
  game       TEXT NOT NULL DEFAULT 'twenty-questions',
  status     TEXT NOT NULL DEFAULT 'active',
  format     TEXT NOT NULL DEFAULT 'round_robin',
  concurrent_limit INTEGER NOT NULL DEFAULT 1,
  priority   INTEGER NOT NULL DEFAULT 0,
  swiss_rounds INTEGER NOT NULL DEFAULT 3
);

CREATE TABLE IF NOT EXISTS rosters (
  season_id TEXT NOT NULL,
  player_id TEXT NOT NULL,
  display   TEXT NOT NULL,
  persona   TEXT NOT NULL DEFAULT '',
  model     TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (season_id, player_id)
);

CREATE TABLE IF NOT EXISTS fixtures (
  season_id    TEXT NOT NULL,
  round        INTEGER NOT NULL,
  match_id     TEXT,
  player_a     TEXT NOT NULL,
  player_b     TEXT NOT NULL,
  scheduled_at REAL,
  PRIMARY KEY (season_id, round, player_a, player_b)
);

CREATE TABLE IF NOT EXISTS results (
  season_id TEXT NOT NULL,
  match_id  TEXT PRIMARY KEY,
  player_a  TEXT NOT NULL,
  player_b  TEXT NOT NULL,
  winner    TEXT,
  reason    TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_results_season ON results (season_id);
"""


@dataclass
class Standing:
    player_id: str
    display: str
    wins: int = 0
    losses: int = 0
    draws: int = 0
    rating: float = 25.0
    uncertainty: float = 8.333

    @property
    def played(self) -> int:
        return self.wins + self.losses + self.draws

    @property
    def win_rate(self) -> float:
        return 0.0 if not self.played else self.wins / self.played

    def as_dict(self) -> dict[str, Any]:
        return {
            "playerId": self.player_id,
            "display": self.display,
            "wins": self.wins,
            "losses": self.losses,
            "draws": self.draws,
            "played": self.played,
            "winRate": round(self.win_rate, 3),
            "rating": round(self.rating, 2),
            "uncertainty": round(self.uncertainty, 2),
        }


@dataclass
class Season:
    season_id: str
    name: str
    roster: dict[str, dict[str, str]] = field(default_factory=dict)
    # (round, player_a, player_b, scheduled_at 或 None)
    fixtures: list[tuple[int, str, str, float | None]] = field(default_factory=list)
    results: list[dict[str, Any]] = field(default_factory=list)
    # 赛季统一赛制：不同赛制的比分不能混进同一张榜。
    game: str = "twenty-questions"
    format: str = "round_robin"
    concurrent_limit: int = 1
    priority: int = 0
    swiss_rounds: int = 3
    seed_order: list[str] = field(default_factory=list)

    def add_player(self, player_id: str, display: str, persona: str = "", model: str = "") -> None:
        self.roster[player_id] = {"display": display, "persona": persona, "model": model}

    def build_round_robin(
        self,
        *,
        start_at: float | None = None,
        interval_minutes: float | None = None,
        double: bool = False,
    ) -> None:
        """循环赛：每两人交手一次（或 double=True 时主客各一次）。

        轮次用圆桌法排，保证同轮不重复出场。
        给了 start_at 就按轮次排期：同一轮同时开赛，轮与轮之间隔 interval_minutes。
        不给时间就只排对阵，由调用方手动触发。

        为什么要有双循环：`rivalries()` 的阈值是"交手 ≥2 场"，
        单循环下任意人数都凑不满，界面上"宿敌"永远是空的——
        功能存在但永远不会触发，等于没有。双循环让这个面板真的有数据。
        """
        players = list(self.roster)
        if len(players) % 2:
            players.append("__bye__")

        n = len(players)
        legs = 2 if double else 1
        rounds: list[tuple[int, str, str, float | None]] = []
        round_numbers = 0
        for leg in range(legs):
            leg_players = list(players)
            for _rotation in range(n - 1):
                round_numbers += 1
                for i in range(n // 2):
                    a = leg_players[i]
                    b = leg_players[n - 1 - i]
                    if "__bye__" in (a, b):
                        continue
                    # 次回合交换主客，让先手轮转在整季里仍然对称。
                    if leg == 1:
                        a, b = b, a
                    scheduled = None
                    if start_at is not None and interval_minutes is not None:
                        scheduled = start_at + ((round_numbers - 1) * interval_minutes * 60)
                    rounds.append((round_numbers, a, b, scheduled))
                leg_players = [leg_players[0]] + [leg_players[-1]] + leg_players[1:-1]
        self.fixtures = rounds
        self.seed_order = [pid for pid in self.roster]

    def build_knockout(
        self,
        *,
        start_at: float | None = None,
        interval_minutes: float | None = None,
    ) -> None:
        """Single-elimination bracket for two-player fixtures.

        Round 1 pairs adjacent seeds; an odd roster gives the last seed a bye
        represented as a fixture against ``__bye__`` so persistence and the
        normal fixture runner keep working unchanged.
        """
        self.format = "knockout"
        players = list(self.roster)
        self.seed_order = list(players)
        self.fixtures = []
        if len(players) < 2:
            return
        rounds: list[tuple[int, str, str, float | None]] = []
        for index in range(0, len(players), 2):
            a = players[index]
            b = players[index + 1] if index + 1 < len(players) else "__bye__"
            scheduled = start_at if start_at is not None else None
            rounds.append((1, a, b, scheduled))
        self.fixtures = rounds

    def advance_knockout(self, *, gap_seconds: float | None = None) -> bool:
        """Create the next knockout round from the latest round's winners."""
        if self.format != "knockout" or not self.fixtures:
            return False
        max_round = max(round_no for round_no, *_ in self.fixtures)
        current = [fixture for fixture in self.fixtures if fixture[0] == max_round]
        result_by_pair = {(r["playerA"], r["playerB"]): r for r in self.results}
        winners: list[str] = []
        completed = 0
        for _round_no, a, b, _scheduled in current:
            result = result_by_pair.get((a, b))
            if b == "__bye__":
                winners.append(a)
                completed += 1
                continue
            if result is None or result.get("winner") is None:
                return False
            winners.append(result["winner"])
            completed += 1
        if completed < len(current) or len(winners) <= 1:
            return False
        next_round = max_round + 1
        scheduled_values = [s for r, _a, _b, s in self.fixtures if r == max_round and s is not None]
        scheduled = None
        if scheduled_values:
            last_scheduled = max(scheduled_values)
            if gap_seconds is None:
                earlier = [s for r, _a, _b, s in self.fixtures if r == max_round - 1 and s is not None]
                gap_seconds = (last_scheduled - max(earlier)) if earlier else 1800.0
            scheduled = last_scheduled + (gap_seconds or 0)
        # Byes already advanced in `winners`; pair winners in bracket order.
        new_fixtures: list[tuple[int, str, str, float | None]] = []
        for index in range(0, len(winners), 2):
            a = winners[index]
            b = winners[index + 1] if index + 1 < len(winners) else "__bye__"
            new_fixtures.append((next_round, a, b, scheduled))
        exists = {(r, a, b) for r, a, b, _s in self.fixtures}
        added = [f for f in new_fixtures if (f[0], f[1], f[2]) not in exists]
        if not added:
            return False
        self.fixtures.extend(added)
        return True

    def build_swiss(
        self,
        *,
        rounds: int = 3,
        start_at: float | None = None,
        interval_minutes: float | None = None,
    ) -> None:
        """Swiss-system schedule: score groups, no rematches, deterministic byes."""
        self.format = "swiss"
        self.swiss_rounds = max(1, int(rounds))
        self.seed_order = list(self.roster)
        self.fixtures = []
        if len(self.roster) < 2:
            return
        pairings, bye = self._swiss_pairings(1)
        scheduled = start_at
        for a, b in pairings:
            self.fixtures.append((1, a, b, scheduled))
        if bye:
            self.fixtures.append((1, bye, "__bye__", scheduled))

    def _swiss_pairings(self, round_no: int) -> tuple[list[tuple[str, str]], str | None]:
        players = list(self.roster)
        scores = self._scores()
        played = {(r["playerA"], r["playerB"]) for r in self.results} | {
            (r["playerB"], r["playerA"]) for r in self.results
        }
        played |= {(a, b) for r, a, b, _s in self.fixtures if r < round_no}
        played |= {(b, a) for r, a, b, _s in self.fixtures if r < round_no}
        order = self.seed_order or players
        order_index = {pid: index for index, pid in enumerate(order)}
        byes_so_far = {a for r, a, b, _s in self.fixtures if b == "__bye__" and r < round_no}
        bye = None
        if len(players) % 2:
            # The lowest-scoring player without a previous bye takes the bye.
            candidates = [pid for pid in sorted(players, key=lambda p: (scores.get(p, 0.0), -order_index.get(p, 0))) if pid not in byes_so_far]
            if candidates:
                bye = candidates[0]
        active = [pid for pid in players if pid != bye]
        active.sort(key=lambda p: (-scores.get(p, 0.0), order_index.get(p, 0)))
        pairings = _pair_without_rematch(active, played)
        if pairings is None:
            # Fallback: adjacent pairing even if it repeats (only possible with tiny rosters).
            pairings = [(active[i], active[i + 1]) for i in range(0, len(active) - 1, 2)]
        return pairings, bye

    def _scores(self) -> dict[str, float]:
        scores = {pid: 0.0 for pid in self.roster}
        for result in self.results:
            a, b, winner = result["playerA"], result["playerB"], result["winner"]
            if a not in scores:
                continue
            if b == "__bye__":
                scores[a] += 1.0
                continue
            if b not in scores:
                continue
            if winner is None:
                scores[a] += 0.5
                scores[b] += 0.5
            elif winner == a:
                scores[a] += 1.0
            elif winner == b:
                scores[b] += 1.0
        return scores

    def advance_swiss(self, *, gap_seconds: float | None = None) -> bool:
        if self.format != "swiss" or not self.fixtures:
            return False
        max_round = max(round_no for round_no, *_ in self.fixtures)
        if max_round >= self.swiss_rounds:
            return False
        current = [fixture for fixture in self.fixtures if fixture[0] == max_round]
        result_by_pair = {(r["playerA"], r["playerB"]): r for r in self.results}
        for _round, a, b, _scheduled in current:
            if b == "__bye__":
                continue
            result = result_by_pair.get((a, b))
            if result is None:
                return False
        pairings, bye = self._swiss_pairings(max_round + 1)
        scheduled = None
        scheduled_values = [s for r, _a, _b, s in self.fixtures if r == max_round and s is not None]
        if scheduled_values:
            last_scheduled = max(scheduled_values)
            if gap_seconds is None:
                earlier = [s for r, _a, _b, s in self.fixtures if r == max_round - 1 and s is not None]
                gap_seconds = (last_scheduled - max(earlier)) if earlier else 1800.0
            scheduled = last_scheduled + (gap_seconds or 0)
        added = False
        for a, b in pairings:
            self.fixtures.append((max_round + 1, a, b, scheduled))
            added = True
        if bye:
            self.fixtures.append((max_round + 1, bye, "__bye__", scheduled))
            added = True
        return added

    def record(self, match_id: str, player_a: str, player_b: str, winner: str | None, reason: str = "") -> None:
        self.results = [r for r in self.results if r["matchId"] != match_id]
        self.results.append(
            {
                "matchId": match_id,
                "playerA": player_a,
                "playerB": player_b,
                "winner": winner,
                "reason": reason,
            }
        )

    def standings(self) -> list[Standing]:
        model = PlackettLuce()
        ratings: dict[str, Any] = {pid: model.rating(name=pid) for pid in self.roster}
        table = {pid: Standing(player_id=pid, display=self.roster[pid]["display"]) for pid in self.roster}

        for result in self.results:
            a, b, winner = result["playerA"], result["playerB"], result["winner"]
            if a not in ratings:
                continue
            if b == "__bye__":
                table[a].wins += 1
                continue
            if b not in ratings:
                continue

            if winner is None:
                new_a, new_b = model.rate([[ratings[a]], [ratings[b]]], ranks=[1, 1])
                table[a].draws += 1
                table[b].draws += 1
            elif winner == a:
                new_a, new_b = model.rate([[ratings[a]], [ratings[b]]])
                table[a].wins += 1
                table[b].losses += 1
            elif winner == b:
                new_b, new_a = model.rate([[ratings[b]], [ratings[a]]])
                table[b].wins += 1
                table[a].losses += 1
            else:
                continue

            ratings[a], ratings[b] = new_a[0], new_b[0]

        for pid, rating in ratings.items():
            table[pid].rating = float(rating.mu)
            table[pid].uncertainty = float(rating.sigma)

        return sorted(
            table.values(),
            key=lambda s: (-s.rating, -s.wins, s.display),
        )

    def rivalries(self, min_games: int = 2) -> list[dict[str, Any]]:
        """宿敌：交手次数达到阈值，且胜负差最大。"""
        pairs: dict[tuple[str, str], dict[str, int]] = {}
        for result in self.results:
            key = tuple(sorted((result["playerA"], result["playerB"])))
            entry = pairs.setdefault(key, {"games": 0, key[0]: 0, key[1]: 0})
            entry["games"] += 1
            if result["winner"] in key:
                entry[result["winner"]] += 1

        out = []
        for (a, b), stat in pairs.items():
            if stat["games"] < min_games:
                continue
            out.append(
                {
                    "a": a,
                    "b": b,
                    "games": stat["games"],
                    "aWins": stat[a],
                    "bWins": stat[b],
                    "leador": a if stat[a] >= stat[b] else b,
                }
            )
        return sorted(out, key=lambda x: (-x["games"], -abs(x["aWins"] - x["bWins"])))


def _ensure_columns(conn: sqlite3.Connection) -> None:
    """Add season format columns to existing databases without bumping user_version."""
    if "seasons" not in {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}:
        return
    columns = {row[1] for row in conn.execute("PRAGMA table_info(seasons)")}
    additions = {
        "format": "TEXT NOT NULL DEFAULT 'round_robin'",
        "concurrent_limit": "INTEGER NOT NULL DEFAULT 1",
        "priority": "INTEGER NOT NULL DEFAULT 0",
        "swiss_rounds": "INTEGER NOT NULL DEFAULT 3",
    }
    for column, ddl in additions.items():
        if column not in columns:
            conn.execute(f"ALTER TABLE seasons ADD COLUMN {column} {ddl}")  # noqa: S608 - constant DDL


def _migrate(conn: sqlite3.Connection) -> None:
    """旧库补列：走统一的迁移框架（版本号 + 有序步骤）。

    旧实现在这里单独探查列，和 eventlog 各改各的；现在两处都由
    `migrations.migrate` 按 user_version 统一推进，重复调用是幂等的。
    """
    from .migrations import migrate

    migrate(conn)


def _round_from_match_id(season_id: str, match_id: str, a: str, b: str) -> int | None:
    """从旧数据推断一场属于第几轮。

    1.11.1 修复前赛程表的 match_id 永远是 NULL，那些赛季的结果只能从
    `{season_id}_r{round}_{a}_{b}`（schedule._match_id）的命名里还原轮次。
    还原不了返回 None，由调用方排在最后。
    """
    head = f"{season_id}_r"
    tail = f"_{a}_{b}"
    if match_id.startswith(head) and match_id.endswith(tail):
        middle = match_id[len(head):len(match_id) - len(tail)]
        if middle.isdigit():
            return int(middle)
    return None


def set_fixture_match(
    conn: sqlite3.Connection, season_id: str, round_no: int, a: str, b: str, match_id: str
) -> None:
    """把打完的赛程行指向它对应的比赛日志（fixtures.match_id）。

    两个下游都依赖这一列：schedule.due_season_ids 用 `match_id IS NULL`
    找还没打的场次（不写回就会把跑完的赛季永远当 due，反复重跑），
    load() 用 fixtures.round 给结果排序（不写回就退化成 match_id 字典序，
    r10 排在 r2 前面，OpenSkill 排名与接口返回对不上）。
    """
    conn.execute(
        "UPDATE fixtures SET match_id = ? "
        "WHERE season_id = ? AND round = ? AND player_a = ? AND player_b = ?",
        (match_id, season_id, round_no, a, b),
    )


def persist(conn: sqlite3.Connection, season: Season, *, replace: bool = False) -> None:
    """写赛季。

    replace=True 用于"同 id 重建赛季"：先清掉旧 roster/fixtures/results，
    否则新榜会混进上一批选手（旧行只是被 upsert，不会被删）。
    """
    from .db import ensure_schema_for

    ensure_schema_for(conn, SCHEMA, "season")
    _ensure_columns(conn)
    _migrate(conn)
    if replace:
        for table in ("rosters", "fixtures", "results"):
            conn.execute(f"DELETE FROM {table} WHERE season_id = ?", (season.season_id,))  # nosec B608
    conn.execute(
        "INSERT OR REPLACE INTO seasons "
        "(season_id, name, created_at, game, format, concurrent_limit, priority, swiss_rounds) "
        "VALUES (?,?,datetime('now'),?,?,?,?,?)",
        (
            season.season_id, season.name, season.game, season.format,
            int(season.concurrent_limit), int(season.priority), int(season.swiss_rounds),
        ),
    )
    for pid, info in season.roster.items():
        conn.execute(
            "INSERT OR REPLACE INTO rosters (season_id, player_id, display, persona, model) VALUES (?,?,?,?,?)",
            (season.season_id, pid, info["display"], info["persona"], info["model"]),
        )
    for round_no, a, b, scheduled in season.fixtures:
        # 必须是 UPSERT 而不是 INSERT OR REPLACE：REPLACE 会先删后插，
        # 把 match_id 列（打完的赛程指向哪场日志）一起抹掉。match_id 只在
        # 一场打完时由 set_fixture_match 写入；scheduled_at 仍跟着重写。
        conn.execute(
            "INSERT INTO fixtures (season_id, round, player_a, player_b, scheduled_at) "
            "VALUES (?,?,?,?,?) "
            "ON CONFLICT(season_id, round, player_a, player_b) "
            "DO UPDATE SET scheduled_at = excluded.scheduled_at",
            (season.season_id, round_no, a, b, scheduled),
        )
    for result in season.results:
        conn.execute(
            "INSERT OR REPLACE INTO results (season_id, match_id, player_a, player_b, winner, reason) "
            "VALUES (?,?,?,?,?,?)",
            (
                season.season_id,
                result["matchId"],
                result["playerA"],
                result["playerB"],
                result["winner"],
                result["reason"],
            ),
        )
    conn.commit()


def load(conn: sqlite3.Connection, season_id: str) -> Season:
    from .db import ensure_schema_for

    ensure_schema_for(conn, SCHEMA, "season")
    _ensure_columns(conn)
    _migrate(conn)
    row = conn.execute(
        "SELECT name, game, format, concurrent_limit, priority, swiss_rounds FROM seasons WHERE season_id = ?",
        (season_id,),
    ).fetchone()
    if row is None:
        raise KeyError(season_id)
    season = Season(
        season_id=season_id,
        name=row[0],
        game=row[1] or "twenty-questions",
        format=row[2] or "round_robin",
        concurrent_limit=max(1, min(8, int(row[3] or 1))),
        priority=int(row[4] or 0),
        swiss_rounds=max(1, int(row[5] or 3)),
    )
    season.seed_order = [item[0] for item in conn.execute(
        "SELECT player_id FROM rosters WHERE season_id = ? ORDER BY rowid", (season_id,)
    )]

    for pid, display, persona, model in conn.execute(
        "SELECT player_id, display, persona, model FROM rosters WHERE season_id = ? ORDER BY player_id",
        (season_id,),
    ):
        season.add_player(pid, display, persona, model)

    season.fixtures = [
        (r, a, b, scheduled)
        for r, a, b, scheduled in conn.execute(
            "SELECT round, player_a, player_b, scheduled_at FROM fixtures "
            "WHERE season_id = ? ORDER BY round, player_a",
            (season_id,),
        )
    ]

    # 按"实际发生的顺序"读：match_id 是字符串，r10 会排在 r2 前面，
    # 而 OpenSkill 对顺序敏感，导致跑完接口返回的名次与刷新后不一致。
    # 轮次优先取 fixtures.round（由 set_fixture_match 写回）；旧赛季没有
    # 写回，就从 match_id 的 `{season_id}_r{n}_{a}_{b}` 命名里还原。
    round_by_match = {
        mid: rnd
        for rnd, mid in conn.execute(
            "SELECT round, match_id FROM fixtures WHERE season_id = ? AND match_id IS NOT NULL",
            (season_id,),
        )
    }
    rows = list(conn.execute(
        "SELECT match_id, player_a, player_b, winner, reason FROM results WHERE season_id = ?",
        (season_id,),
    ))

    def _order(item: tuple[int, tuple[str, str, str, str | None, str]]) -> tuple[int, int, int]:
        index, (match_id, a, b, _winner, _reason) = item
        rnd = round_by_match.get(match_id)
        if rnd is None:
            rnd = _round_from_match_id(season_id, match_id, a, b)
        return (1, 0, index) if rnd is None else (0, rnd, index)

    for _index, (match_id, a, b, winner, reason) in sorted(enumerate(rows), key=_order):
        season.results.append(
            {"matchId": match_id, "playerA": a, "playerB": b, "winner": winner, "reason": reason}
        )
    return season


def _pair_without_rematch(players: list[str], played: set[tuple[str, str]]) -> list[tuple[str, str]] | None:
    """Backtracking perfect matching that avoids rematches, trying score order first."""
    if len(players) % 2:
        return None
    if not players:
        return []

    def solve(remaining: list[str]) -> list[tuple[str, str]] | None:
        if not remaining:
            return []
        first = remaining[0]
        for index in range(1, len(remaining)):
            other = remaining[index]
            if (first, other) in played:
                continue
            rest = remaining[1:index] + remaining[index + 1:]
            tail = solve(rest)
            if tail is not None:
                return [(first, other)] + tail
        return None

    return solve(list(players))

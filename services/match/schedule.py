"""赛程推进：把 fixtures 按轮次跑完，并把结果写回赛季。

可断点续跑：只跑还没有结果的比赛。
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .agents.scripted import BoardAgent, GreedyAgent
from .db import connect
from .director import Director
from .engine import registry as game_registry
from .engine.twenty_questions import CATALOG
from .eventlog import EventLog
from .narrator import narrator_from_env
from .runner import Runner
from .season import Season, persist, set_fixture_match
from .season import load as _load


def game_factory(game_id: str) -> Any:
    """按赛季赛制建引擎；未注册的赛制直接报错，而不是偷偷退回二十问。"""
    return game_registry.get(game_id)


def default_agent(player_id: str, game_id: str) -> Any:
    """默认选手按赛制分派，与 worker 的默认保持一致。"""
    if game_id == "twenty-questions":
        return GreedyAgent(player_id, CATALOG)
    if game_id == "codenames":
        from .agents.scripted import CodenamesAgent

        return CodenamesAgent(player_id)
    if game_id == "coup":
        from .agents.scripted import CoupAgent

        return CoupAgent(player_id)
    if game_id == "web-coding":
        from .agents.scripted import WebCodingAgent

        return WebCodingAgent(player_id)
    return BoardAgent(player_id, game_id)


class SeasonBusyError(RuntimeError):
    """同一赛季已有别的执行体在推进。"""


@dataclass
class MatchOutcome:
    matchId: str
    round: int
    a: str
    b: str
    winner: str | None
    reason: str
    events: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "matchId": self.matchId,
            "round": self.round,
            "a": self.a,
            "b": self.b,
            "winner": self.winner,
            "reason": self.reason,
            "events": self.events,
        }


@dataclass
class SeasonRun:
    season_id: str
    outcomes: list[MatchOutcome] = field(default_factory=list)
    skipped: int = 0

    @property
    def played(self) -> int:
        return len(self.outcomes)


LOCK_SCHEMA = """
CREATE TABLE IF NOT EXISTS season_locks (
  season_id TEXT PRIMARY KEY,
  owner     TEXT NOT NULL,
  expires_at REAL NOT NULL
);
"""


def _acquire_season_lock(conn: sqlite3.Connection, season_id: str, owner: str, ttl_s: float = 600.0) -> bool:
    """按赛季加一把数据库锁，避免两个副本/两次点击同时跑同一批 fixture。

    进程内的调度器锁挡不住多副本，也挡不住"手动推进 + 定时器"并发；
    这把锁在 SQLite 里，条件是"没有锁 or 锁已过期"。
    """
    conn.executescript(LOCK_SCHEMA)
    now = time.time()
    conn.execute(
        "INSERT OR IGNORE INTO season_locks (season_id, owner, expires_at) VALUES (?,?,?)",
        (season_id, owner, now + ttl_s),
    )
    cursor = conn.execute(
        "UPDATE season_locks SET owner = ?, expires_at = ? "
        "WHERE season_id = ? AND (owner = ? OR expires_at < ?)",
        (owner, now + ttl_s, season_id, owner, now),
    )
    conn.commit()
    return cursor.rowcount > 0


def _release_season_lock(conn: sqlite3.Connection, season_id: str, owner: str) -> None:
    conn.execute("DELETE FROM season_locks WHERE season_id = ? AND owner = ?", (season_id, owner))
    conn.commit()


def _played_matches(season: Season) -> set[tuple[int, str, str]]:
    """已打过的场次，键是 (round, playerA, playerB)。

    必须保留**有向**对位：双循环的第二回合是 A vs B 交换成 B vs A，
    用无序 set{playerA,playerB} 判重会把第二回合当成第一回合已经打过，
    于是跑完第一轮就永远跳过剩下的全部场次（实测 played=0, skipped=12）。
    """
    done = {(r["playerA"], r["playerB"]) for r in season.results}
    return {
        (round_no, a, b)
        for round_no, a, b, _scheduled in season.fixtures
        if (a, b) in done
    }


def due_season_ids(db_path: str | Path, *, now: float | None = None) -> list[str]:
    """有"已到点且未打"场次的赛季 id，按最早到期时间排序。

    这是调度器自动发现的依据：只认排了时间且到点的赛季——
    没给 startAt 的赛季保持纯手动（用户没要自动推进，就不能替他开赛）。
    """
    moment = time.time() if now is None else now
    conn = connect(str(db_path), timeout=30.0)
    try:
        try:
            rows = conn.execute(
                """
                SELECT f.season_id, MIN(f.scheduled_at) AS due_at, COALESCE(s.priority, 0) AS priority
                FROM fixtures f LEFT JOIN seasons s ON s.season_id = f.season_id
                WHERE f.match_id IS NULL AND f.scheduled_at IS NOT NULL AND f.scheduled_at <= ?
                GROUP BY f.season_id
                ORDER BY priority DESC, due_at ASC, f.season_id ASC
                """,
                (moment,),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = conn.execute(
                """
                SELECT season_id, MIN(scheduled_at) AS due_at
                FROM fixtures
                WHERE match_id IS NULL AND scheduled_at IS NOT NULL AND scheduled_at <= ?
                GROUP BY season_id
                ORDER BY due_at
                """,
                (moment,),
            ).fetchall()
        return [row[0] for row in rows]
    except sqlite3.OperationalError:
        # 全新部署还没有 fixtures 表：没有赛季，自然没有到点的。
        return []
    finally:
        conn.close()


def run_season(
    season_id: str,
    *,
    db_path: str | Path,
    agent_factory: Callable[[str], Any] | None = None,
    max_fixtures: int | None = None,
    on_match: Callable[[MatchOutcome], None] | None = None,
) -> SeasonRun:
    """按轮次跑完剩余赛程，支持单线程或按赛季并发上限并行推进。"""
    conn = connect(str(db_path), timeout=30.0)
    owner = f"{os.getpid()}-{threading.get_ident()}"
    if not _acquire_season_lock(conn, season_id, owner):
        raise SeasonBusyError(f"赛季 {season_id} 正在被另一个执行体推进")
    try:
        season = _load(conn, season_id)
        finished = _played_matches(season)
        run = SeasonRun(season_id=season_id, skipped=len(finished))
        concurrency = max(1, min(8, int(season.concurrent_limit or 1)))

        while True:
            if max_fixtures is not None and run.played >= max_fixtures:
                break
            due_now = [
                (round_no, a, b, scheduled)
                for round_no, a, b, scheduled in season.fixtures
                if (round_no, a, b) not in finished
                and (scheduled is None or scheduled <= time.time())
            ]
            if not due_now:
                break
            # Respect fixture round order: finish the earliest open round before later rounds.
            earliest_round = min(item[0] for item in due_now)
            batch = [item for item in due_now if item[0] == earliest_round]
            if max_fixtures is not None:
                batch = batch[: max(0, max_fixtures - run.played)]
            if not batch:
                break

            def finish(outcome: MatchOutcome) -> None:
                finished.add((outcome.round, outcome.a, outcome.b))
                season.record(outcome.matchId, outcome.a, outcome.b, outcome.winner, outcome.reason)
                persist(conn, season)
                set_fixture_match(conn, season.season_id, outcome.round, outcome.a, outcome.b, outcome.matchId)
                conn.commit()
                run.outcomes.append(outcome)
                if on_match is not None:
                    on_match(outcome)

            def runner(item: tuple[int, str, str, float | None]) -> MatchOutcome:
                round_no, a, b, _scheduled = item
                if b == "__bye__":
                    return MatchOutcome(
                        matchId=f"{season.season_id}_r{round_no}_{a}___bye__",
                        round=round_no, a=a, b=b, winner=a, reason="bye",
                    )
                return _play_fixture(
                    season, round_no=round_no, a=a, b=b,
                    db_path=db_path, agent_factory=agent_factory,
                )

            if concurrency <= 1 or len(batch) <= 1:
                for item in batch:
                    finish(runner(item))
            else:
                with ThreadPoolExecutor(max_workers=min(concurrency, len(batch))) as pool:
                    futures = [pool.submit(runner, item) for item in batch]
                    for future in as_completed(futures):
                        finish(future.result())
            # Round complete: let knockout/Swiss brackets generate the next round.
            if season.format == "knockout":
                season.advance_knockout()
            elif season.format == "swiss":
                season.advance_swiss()
            persist(conn, season)
            # No new fixtures were added and nothing due remains -> stop, not spin forever.
            if season.format not in {"knockout", "swiss"}:
                continue
            if not any((r, a, b) not in finished for r, a, b, _s in season.fixtures):
                break
            if not any(
                (r, a, b) not in finished and (sched is None or sched <= time.time())
                for r, a, b, sched in season.fixtures
            ):
                break
        return run
    finally:
        try:
            _release_season_lock(conn, season_id, owner)
        finally:
            conn.close()

def _play_fixture(
    season: Season,
    *,
    round_no: int,
    a: str,
    b: str,
    db_path: str | Path,
    agent_factory: Callable[[str], Any] | None,
) -> MatchOutcome:
    """跑一场 fixture，可断点续跑。

    日志已跑完 → 只读结果补记分（绝不重跑，否则追加第二条 match.created）；
    日志有前半段 → 重放状态继续，不重写 match.created。
    """
    match_id = f"{season.season_id}_r{round_no}_{a}_{b}"
    game = game_factory(season.game)
    config = {"maxQuestions": 21} if season.game == "twenty-questions" else {}
    existing = _existing_state(db_path, match_id)

    if existing.finished:
        return MatchOutcome(
            matchId=match_id,
            round=round_no,
            a=a,
            b=b,
            winner=existing.winner,
            reason=existing.reason,
            events=len(existing.events),
        )

    # 种子必须对任意选手名稳定：ord() 只接受单字符，中文名会直接崩。
    fresh = game.init(
        seed=_stable_seed(round_no, a, b, _season_salt(season.season_id)),
        players=[a, b],
        config=config,
    )
    state = existing.state if existing.state is not None else fresh

    log = EventLog.open(db_path, match_id)
    agents: dict[str, Any] | None = None
    try:
        # 重跑同一 fixture 时不能重置 matches 行（会抹掉 ended_at），
        # create_match 内部已是 INSERT OR IGNORE。
        log.create_match(game=game.game_id, seed=fresh["seed"], players=[a, b])
        factory = agent_factory or (lambda pid: default_agent(pid, season.game))
        agents = {a: factory(a), b: factory(b)}
        result = Runner(
            game,
            log,
            agents,
            narrator=narrator_from_env(),
            director=Director(),
            resume=bool(existing.events),
        ).play_with_budget(state)
        events = log.read()
    finally:
        if agents is not None:
            from .agents.base import close_agents

            close_agents(agents)
        log.close()

    return MatchOutcome(
        matchId=match_id,
        round=round_no,
        a=a,
        b=b,
        winner=result.winner,
        reason=result.endReason,
        events=len(events),
    )


def _stable_seed(round_no: int, a: str, b: str, season_salt: int = 0) -> int:
    """由轮次、两个选手名与赛季盐生成稳定种子（同参数必得同种子）。

    为什么需要 season_salt：只用名字哈希时，种子的奇偶性由名字决定——
    而奇偶决定谁先手。实测 6 人赛季里，固定一个名字枚举 500 个候选名，
    219 人整个赛季 5 场全后手、281 人 5 场全先手；先手次数不是 2/3，
    而是 0 或 5。赛季排名因此可以被"改名"操纵。
    加一个由赛季 id 派生的盐，让同一名字在不同赛季/不同轮次分散开。

    不用 Python 的 hash()：它每次进程启动都变，会让
    "同一赛季重跑得到同样结果"这条保证失效。
    """
    # 轮次乘 1001（奇数）而不是 1000（偶数）：偶数偏移不改变奇偶性，
    # 同一对选手每个轮次的先手会固定不变。奇数偏移让轮次交替。
    total = round_no * 1001 + season_salt
    for index, name in enumerate((a, b)):
        acc = 0
        for ch in name:
            acc = (acc * 131 + ord(ch)) % 100000
        total += acc * (17 if index == 0 else 43)
    return total % 2_147_483_647


def _season_salt(season_id: str) -> int:
    """赛季盐：由赛季 id 稳定派生，同一赛季永远相同，不同赛季不同。"""
    acc = 0
    for ch in season_id:
        acc = (acc * 131 + ord(ch)) % 1_000_003
    return acc


@dataclass
class _Existing:
    """同一 fixture 的既有日志状态，用于断点续跑。"""

    state: dict[str, Any] | None = None
    finished: bool = False
    winner: str | None = None
    reason: str = ""
    events: list[dict[str, Any]] = field(default_factory=list)


def _existing_state(db_path: str | Path, match_id: str) -> _Existing:
    """读同一 fixture 的既有事件日志。

    两种情况必须区分：
    - 日志已跑完（有 match.ended）：只补记分，绝不重跑；
    - 日志有前半段：从重放出来的状态继续，不重写 match.created。
    旧实现无条件 `game.init` 后重跑，重跑会写第二条 match.created，
    `rehydrate` 从此在同一场里看到两个种子，比赛永久损坏。
    """
    from .eventlog import read_match
    from .rehydrate import RehydrateError, rehydrate

    try:
        events = read_match(db_path, match_id)
    except Exception:  # noqa: BLE001 - 表还没建：全新库
        return _Existing()
    if not events:
        return _Existing()
    try:
        rebuilt = rehydrate(db_path, match_id)
    except RehydrateError as exc:
        # 有日志但重放不了 = 数据损坏。静默重开一局只会再追加一条
        # match.created，把日志写得更烂；这里必须让整个推进失败并暴露原因。
        raise RuntimeError(f"赛季对局 {match_id} 的日志无法重放：{exc}") from exc

    if not any(event["type"] == "match.ended" for event in events):
        return _Existing(state=rebuilt.state, events=events)

    ended = next((e for e in reversed(events) if e["type"] == "match.ended"), None)
    payload = ended["payload"] if ended else {}
    return _Existing(
        state=rebuilt.state,
        finished=True,
        winner=payload.get("winner"),
        reason=str(payload.get("reason", "")),
        events=events,
    )

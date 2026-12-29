"""Regression tests for the v2.6.3 deep audit fixes."""

from __future__ import annotations

import json
import threading

import pytest

from services.match import idempotency, language


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("zh-CN;q=0.5, en;q=0.9", "en"),
        ("en;q=0.4, zh-CN;q=0.8", "zh"),
        ("zh;q=0, en;q=0.5", "en"),
        ("fr-FR, zh;q=0.8, en;q=0.8", "zh"),
        ("en;q=0.8, zh;q=0.8", "en"),
        ("zh;q=nan, en;q=0.5", "en"),
        ("zh;q=2, en;q=0.5", "en"),
        ("", "en"),
        ("de-DE, fr-FR", "en"),
    ],
)
def test_accept_language_honours_q_values(header, expected):
    assert language.parse_accept_language(header) == expected


def test_idempotency_in_flight_conflict_replay_and_abort(tmp_path):
    db = tmp_path / "idempotency.db"
    scope, key = "POST /matches", "same-key"
    payload = {"game": "nim", "players": ["a", "b"]}

    assert idempotency.begin(db, scope, key, payload) is None
    with pytest.raises(idempotency.IdempotencyInFlight):
        idempotency.begin(db, scope, key, payload)
    with pytest.raises(idempotency.IdempotencyConflict):
        idempotency.begin(db, scope, key, {"game": "nim", "players": ["a"]})

    idempotency.complete(db, scope, key, 201, {"matchId": "m-1"})
    status, body = idempotency.begin(db, scope, key, payload)
    assert status == 201
    assert json.loads(body) == {"matchId": "m-1"}

    # abort only releases an unfinished placeholder and lets the key be reused.
    key2 = "aborted-key"
    assert idempotency.begin(db, scope, key2, payload) is None
    idempotency.abort(db, scope, key2)
    assert idempotency.begin(db, scope, key2, payload) is None


def test_idempotency_begin_serializes_concurrent_first_requests(tmp_path):
    db = tmp_path / "idempotency-concurrent.db"
    scope, key = "POST /matches", "concurrent-key"
    payload = {"game": "nim", "players": ["a", "b"]}
    barrier = threading.Barrier(4)
    results: list[object] = []
    lock = threading.Lock()

    def worker() -> None:
        barrier.wait()
        try:
            outcome: object = idempotency.begin(db, scope, key, payload)
        except Exception as exc:  # record the exception type for the assertion
            outcome = type(exc).__name__
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results.count(None) == 1
    assert results.count("IdempotencyInFlight") == 3

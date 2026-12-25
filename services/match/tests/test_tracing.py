"""分布式追踪的行为契约：HTTP → 队列 → worker → Runner 必须是同一条 trace。

为什么值得单测：只看 span 数量会漏掉"上下文断了"——worker 里重新起一条
root trace 也能产生 span，但报障时拿 X-Trace-Id 在 Jaeger 里搜不到那场比赛。
所以这里断言的是**同一个 trace_id 和父子 span 关系**，不只是"有 span"。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from services.match import api as api_module
from services.match import tracing, workqueue
from services.match.worker import MATCH_KIND, Worker, WorkerConfig


@pytest.fixture()
def exporter():
    """每个用例一套独立 provider（内存 exporter），用完彻底摘掉全局插桩。"""
    tracing.reset_tracing()
    sink = InMemorySpanExporter()
    assert tracing.configure_tracing(exporter=sink, service_name="melee-test") is True
    yield sink
    tracing.reset_tracing()


def _span_by_name(spans, name):
    matches = [span for span in spans if span.name == name]
    assert matches, f"没有找到 span：{name}（已有：{sorted({s.name for s in spans})}）"
    return matches


def test_traceparent_helpers_accept_only_valid_w3c_values():
    valid = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    assert tracing.trace_id_of(valid) == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert tracing.trace_id_of(valid.upper()) == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert tracing.context_from_traceparent(valid) is not None
    for bad in (
        None,
        "",
        "not-a-traceparent",
        "00-" + "0" * 32 + "-00f067aa0ba902b7-01",
        "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7",
        "01-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
    ):
        assert tracing.trace_id_of(bad) is None
        assert tracing.context_from_traceparent(bad) is None


def test_worker_initializes_tracing_without_an_api_process(tmp_path, monkeypatch):
    """独立 worker 进程不经过 create_app，也要自己建 provider 才能导出 runner span。"""
    tracing.reset_tracing()
    calls: list[tuple[tuple, dict]] = []

    def fake_configure(*args, **kwargs):
        calls.append((args, kwargs))
        return True

    monkeypatch.setattr(tracing, "configure_tracing", fake_configure)
    Worker(tmp_path / "standalone.db", WorkerConfig(kinds=(MATCH_KIND,), concurrency=1))
    assert calls == [((), {})]


def test_tracing_off_produces_no_trace_context(tmp_path):
    """默认关闭时队列里不写 trace_parent、不产生 traceId，也不该出现 X-Trace-Id。"""
    tracing.reset_tracing()
    db = tmp_path / "off.db"
    client = TestClient(api_module.create_app(db))
    response = client.post(
        "/matches",
        json={"game": "tic-tac-toe", "seed": 11, "players": [{"id": "A"}, {"id": "B"}]},
    )
    assert response.status_code == 201, response.text
    assert "x-trace-id" not in {key.lower() for key in response.headers}
    job = workqueue.get(db, f"job-{response.json()['matchId']}")
    assert job is not None and job.trace_parent is None
    assert job.as_dict()["traceId"] is None


def test_http_to_queue_to_runner_share_one_trace(exporter, tmp_path):
    db = tmp_path / "trace.db"
    client = TestClient(api_module.create_app(db))
    response = client.post(
        "/matches",
        json={
            "game": "tic-tac-toe",
            "seed": 11,
            "players": [{"id": "A"}, {"id": "B"}],
            # 由本测试手动调用 Worker.run_once：拒绝内嵌 worker 抢跑，否则队列已被消费。
            "inlineWorker": False,
        },
    )
    assert response.status_code == 201, response.text
    match_id = response.json()["matchId"]
    trace_id = response.headers.get("x-trace-id")
    assert trace_id and len(trace_id) == 32

    job = workqueue.get(db, f"job-{match_id}")
    assert job is not None and job.trace_parent
    assert tracing.trace_id_of(job.trace_parent) == trace_id
    # /jobs 是运维可见接口：应该能看到 traceId，而不是只存在数据库里。
    listed = client.get(f"/jobs/job-{match_id}").json()
    assert listed["traceId"] == trace_id
    assert job.trace_parent not in str(listed)  # 不把完整 traceparent 回显成载荷字段

    worker = Worker(db, WorkerConfig(kinds=(MATCH_KIND,), concurrency=1))
    assert worker.run_once() is not None
    assert worker.processed == 1
    tracing.flush_tracing()
    spans = exporter.get_finished_spans()

    http_spans = [span for span in spans if span.kind.name == "SERVER" and match_id not in span.name]
    assert http_spans, "FastAPI 的 HTTP server span 没有产生"
    server_span = _span_by_name(spans, "POST /matches")[0]
    publish_span = _span_by_name(spans, tracing.SPAN_QUEUE_PUBLISH)[0]
    job_span = _span_by_name(spans, tracing.SPAN_JOB_PROCESS)[0]
    play_span = _span_by_name(spans, tracing.SPAN_MATCH_PLAY)[0]
    turn_spans = _span_by_name(spans, tracing.SPAN_MATCH_TURN)
    act_spans = _span_by_name(spans, tracing.SPAN_AGENT_ACT)

    # 所有关键 span 都在同一条 trace 里。
    for span in (server_span, publish_span, job_span, play_span, *turn_spans, *act_spans):
        assert span.context.trace_id == int(trace_id, 16)
    assert server_span.parent is None
    assert publish_span.parent.span_id == server_span.context.span_id
    assert job_span.parent.span_id == publish_span.context.span_id
    assert play_span.parent.span_id == job_span.context.span_id
    assert all(span.parent.span_id == play_span.context.span_id for span in turn_spans)
    # 每一手至少有一次选手动作 span，父级是该手 span。
    turn_ids = {span.context.span_id for span in turn_spans}
    assert act_spans and all(span.parent.span_id in turn_ids for span in act_spans)

    # 关键属性让 Jaeger 里能直接按比赛/任务过滤。
    assert publish_span.attributes["melee.match.id"] == match_id
    assert job_span.attributes["melee.job.id"] == f"job-{match_id}"
    assert job_span.attributes["melee.job.kind"] == MATCH_KIND
    assert job_span.attributes["melee.job.outcome"] == "done"
    assert play_span.attributes["melee.game.id"] == "tic-tac-toe"
    assert play_span.attributes["melee.match.turns"] >= 1
    assert act_spans[0].attributes["melee.agent.type"] == "BoardAgent"


def test_worker_failure_marks_job_span_error(exporter, tmp_path, monkeypatch):
    from services.match import worker as worker_module

    db = tmp_path / "fail.db"

    def boom(_db, _payload):
        raise RuntimeError("故意失败")

    monkeypatch.setitem(worker_module.HANDLERS, "demo", boom)
    job_id = workqueue.enqueue(db, "demo", {"matchId": "m_fail"}, max_attempts=2)
    worker = Worker(db, WorkerConfig(kinds=("demo",), concurrency=1))
    assert worker.run_once() is not None
    assert worker.failed == 1
    tracing.flush_tracing()
    spans = exporter.get_finished_spans()
    job_span = _span_by_name(spans, tracing.SPAN_JOB_PROCESS)[0]
    assert job_span.status.status_code.name == "ERROR"
    assert any(event.name == "exception" for event in job_span.events)
    assert workqueue.get(db, job_id).status == workqueue.PENDING


def test_old_jobs_table_gains_trace_column(tmp_path):
    """1.12 及以前的库没有 trace_parent：升级后必须能读能写，不能报 no such column。"""
    db = tmp_path / "old.db"
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE jobs (job_id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL, "
        "status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0, "
        "max_attempts INTEGER NOT NULL DEFAULT 3, lease_owner TEXT, lease_until REAL, last_error TEXT, "
        "created_at REAL NOT NULL, updated_at REAL NOT NULL)"
    )
    conn.execute(
        "INSERT INTO jobs (job_id, kind, payload, created_at, updated_at) VALUES ('old-1', 'demo', '{}', 1, 1)"
    )
    conn.commit()
    conn.close()

    job = workqueue.get(db, "old-1")
    assert job is not None and job.trace_parent is None
    conn = sqlite3.connect(db)
    columns = {row[1] for row in conn.execute("PRAGMA table_info(jobs)")}
    conn.close()
    assert "trace_parent" in columns
    new_id = workqueue.enqueue(db, "demo", {"matchId": "m_x"}, trace_parent="")
    assert workqueue.get(db, new_id).trace_parent is None
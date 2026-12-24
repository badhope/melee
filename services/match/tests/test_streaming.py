from __future__ import annotations

from services.match.agents.llm import LLMAgent, LLMConfig
from services.match.engine.twenty_questions import TwentyQuestions

from .fake_stream import FakeStream


def observation(seed: int = 7):
    game = TwentyQuestions()
    state = game.init(seed=seed, players=["A", "B"], config={})
    return game.observe(state, "A")


def make_agent(server: FakeStream, *, chunk: int = 8) -> LLMAgent:
    return LLMAgent(
        "A",
        LLMConfig(
            base_url=server.base_url,
            api_key="sk-test",
            model="fake",
            timeout_s=5.0,
            stream=True,
            thought_chunk_chars=chunk,
        ),
    )


def test_streaming_emits_thought_in_chunks():
    with FakeStream() as server:
        server.reasoning_pieces = ["先缩小", "范围，", "再报答案"]
        server.content_pieces = ['{"kind":', '"guess",', '"value":"灯塔"}']
        agent = make_agent(server, chunk=4)

        thoughts: list[str] = []
        output = agent.act(observation(), [], thoughts.append)

    assert output.move.kind == "guess"
    assert output.move.value == "灯塔"
    assert len(thoughts) >= 2, thoughts
    assert "".join(thoughts) == "先缩小范围，再报答案"


def test_streaming_requests_stream_flag():
    with FakeStream() as server:
        server.reasoning_pieces = ["想一想"]
        server.content_pieces = ['{"kind":"ask","value":"place=海边"}']
        agent = make_agent(server)
        agent.act(observation(), [], lambda _t: None)

    assert server.requests[0]["body"]["stream"] is True


def test_streaming_without_reasoning_still_parses():
    with FakeStream() as server:
        server.content_pieces = ['{"kind":"ask",', '"value":"scale=小型"}']
        agent = make_agent(server)
        thoughts: list[str] = []
        output = agent.act(observation(), [], thoughts.append)

    assert output.move.kind == "ask"
    assert output.move.value == "scale=小型"
    assert thoughts == []


def test_non_streaming_path_still_works():
    with FakeStream() as server:
        server.content = '{"kind":"guess","value":"烟囱"}'
        agent = LLMAgent(
            "A",
            LLMConfig(base_url=server.base_url, api_key="k", model="m", timeout_s=5, stream=False),
        )
        output = agent.act(observation(), [], lambda _t: None)

    assert output.move.value == "烟囱"
    assert server.requests[0]["body"].get("stream") is not True


# ---------- 流式路径的重试与预算（与非流式同一套 retry_for 语义） ----------


def test_streaming_retries_on_5xx_then_succeeds():
    """429/5xx 要按 max_retries 退避重试，而不是一次就把整手判失败。"""
    with FakeStream() as server:
        server.fail_statuses = [500]
        server.content_pieces = ['{"kind":"guess","value":"灯塔"}']
        agent = make_agent(server)
        agent.config.max_retries = 2
        agent.config.retry_backoff_s = 0
        output = agent.act(observation(), [], lambda _t: None)

    assert output.move.kind == "guess"
    assert output.move.value == "灯塔"
    assert len(server.requests) == 2


def test_streaming_gives_up_after_retry_budget():
    """持续 5xx：重试到上限后如实返回 [http-500] 失败，不再多发。"""
    with FakeStream() as server:
        server.fail_statuses = [500, 500, 500]
        agent = make_agent(server)
        agent.config.max_retries = 1
        agent.config.retry_backoff_s = 0
        output = agent.act(observation(), [], lambda _t: None)

    assert output.move.value == ""
    assert output.raw.startswith("[http-500]")
    assert len(server.requests) == 2


def test_streaming_retries_transport_failure_and_keeps_stream_prefix(monkeypatch):
    """连接类失败也要重试；重试耗尽时文案保留 [stream-error] 前缀。"""
    import httpx

    real_stream = httpx.Client.stream
    calls = {"n": 0}

    def always_broken(self, *args, **kwargs):
        calls["n"] += 1
        raise httpx.ReadError("peer closed connection")

    monkeypatch.setattr(httpx.Client, "stream", always_broken)
    with FakeStream() as server:
        agent = make_agent(server)
        agent.config.max_retries = 1
        agent.config.retry_backoff_s = 0
        output = agent.act(observation(), [], lambda _t: None)
        successes = len(server.requests)

    assert output.move.value == ""
    assert output.raw.startswith("[stream-error]")
    assert "peer closed connection" in output.raw
    assert calls["n"] == 2
    assert successes == 0
    assert callable(real_stream)


def test_streaming_transport_failure_recovers_on_retry(monkeypatch):
    import httpx

    real_stream = httpx.Client.stream
    calls = {"n": 0}

    def flaky_stream(self, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("connection reset")
        return real_stream(self, *args, **kwargs)

    monkeypatch.setattr(httpx.Client, "stream", flaky_stream)
    with FakeStream() as server:
        server.content_pieces = ['{"kind":"guess","value":"灯塔"}']
        agent = make_agent(server)
        agent.config.max_retries = 1
        agent.config.retry_backoff_s = 0
        output = agent.act(observation(), [], lambda _t: None)

    assert output.move.value == "灯塔"
    assert calls["n"] == 2


def test_streaming_budget_exhaustion_is_not_swallowed():
    """预算耗尽必须抛 LLMBudgetExceeded（整场判负），不能吞成一次失败输出。"""
    import pytest

    from services.match.agents.llm import LLMBudgetExceeded

    with FakeStream() as server:
        agent = make_agent(server)
        agent.config.max_total_tokens = 1
        agent.tokens_used = 1
        with pytest.raises(LLMBudgetExceeded):
            agent.act(observation(), [], lambda _t: None)
        assert server.requests == [], "预算已满就不该发出请求"

def test_events_endpoint_honours_limit(client):
    """limit 必须真的少读，而不是查完再切。

    大对局（几千条事件）一次全量返回会把整场塞进内存和网络；
    分页的价值就在"少读"，所以 SQL 层必须带上 LIMIT。
    """
    created = client.post("/matches", json={"game": "tic-tac-toe", "seed": 3,
                                            "players": [{"id": "A"}, {"id": "B"}]}).json()
    match_id = created["matchId"]
    deadline = __import__("time").time() + 60
    while __import__("time").time() < deadline:
        events = client.get(f"/matches/{match_id}/events").json()["events"]
        if any(e["type"] == "match.ended" for e in events):
            break
        __import__("time").sleep(0.5)

    full = client.get(f"/matches/{match_id}/events").json()
    assert len(full["events"]) > 10

    part = client.get(f"/matches/{match_id}/events?limit=5").json()
    assert len(part["events"]) == 5
    assert part["events"] == full["events"][:5]

    # 游标 + 上限组合：从第 8 条起再取 3 条
    tail = client.get(f"/matches/{match_id}/events?after=7&limit=3").json()
    assert [e["seq"] for e in tail["events"]] == [8, 9, 10]


def test_events_limit_is_capped(client):
    """上限要有天花板：传 100000 不该真去读十万条。"""
    created = client.post("/matches", json={"game": "nim", "players": [{"id": "A"}, {"id": "B"}]}).json()
    response = client.get(f"/matches/{created['matchId']}/events?limit=100000")
    assert response.status_code == 422


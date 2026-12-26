
import json
from pathlib import Path

from fastapi.testclient import TestClient

from services.match import api as api_module

from .support import create, make_client, wait_finished


def test_create_returns_match_id_and_players(client):
    data = create(client)
    assert data["matchId"].startswith("m_")
    assert data["players"] == ["A", "B"]

def test_rejects_unsupported_game(client):
    response = client.post(
        "/matches",
        json={"game": "not-a-real-game", "players": [{"id": "A"}, {"id": "B"}]},
    )
    assert response.status_code == 400

def test_rejects_duplicate_players(client):
    response = client.post(
        "/matches",
        json={"game": "twenty-questions", "players": [{"id": "A"}, {"id": "A"}]},
    )
    assert response.status_code == 400

def test_unknown_match_is_404(client):
    assert client.get("/matches/nope/events").status_code == 404
    assert client.get("/matches/nope/view").status_code == 404
    assert client.get("/matches/nope/stream").status_code == 404

def test_events_are_monotonic_and_replayable(client):
    data = create(client)
    wait_finished(data["matchId"])

    payload = client.get(f"/matches/{data['matchId']}/events").json()
    seqs = [e["seq"] for e in payload["events"]]
    # 公开视图里 seq 严格递增且不重复，但**允许有空洞**：
    # 私有事件（选手思考）对观众不可见，硬要连续就得给每个观众重编号，
    # 那样同一条事件在不同身份下的 id 不同，回放与续传都会错位。
    assert seqs == sorted(set(seqs)), f"seq 必须严格递增且无重复：{seqs}"
    assert payload["nextAfter"] == seqs[-1]

    tail = client.get(f"/matches/{data['matchId']}/events", params={"after": seqs[-2]}).json()
    assert [e["seq"] for e in tail["events"]] == [seqs[-1]]

    view = client.get(f"/matches/{data['matchId']}/view").json()
    assert view["winner"] in {"A", "B"}
    assert view["turns"]

def _sse_body(response) -> str:
    """SSE 帧的换行由 sse-starlette 决定（CRLF），断言前先归一成 LF。"""
    return "".join(response.iter_text()).replace("\r\n", "\n")

def test_stream_replays_from_last_event_id(client):
    data = create(client)
    wait_finished(data["matchId"])
    match_id = data["matchId"]

    with client.stream("GET", f"/matches/{match_id}/stream", headers={"Last-Event-ID": "3"}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = _sse_body(response)

    frames = [line for line in body.split("\n") if line.startswith("id: ")]
    assert frames[0] == "id: 4", frames[:3]

def test_stream_stops_at_match_end(client):
    data = create(
        client,
        players=[
            {"id": "A", "script": ["guess:不存在的答案"]},
            {"id": "B"},
        ],
    )
    wait_finished(data["matchId"])

    with client.stream("GET", f"/matches/{data['matchId']}/stream") as response:
        body = _sse_body(response)

    events = [json.loads(chunk.split("data: ", 1)[1]) for chunk in body.split("\n\n") if "data: " in chunk]
    assert events[-1]["type"] == "match.ended"
    assert events[-1]["payload"]["winner"] == "B"

def test_seed_is_reproducible(client):
    first = create(client, seed=99)
    wait_finished(first["matchId"])
    second = create(client, seed=99)
    wait_finished(second["matchId"])

    def outcomes(match_id: str) -> list[str]:
        events = client.get(f"/matches/{match_id}/events").json()["events"]
        return [
            json.dumps(e["payload"]["action"], ensure_ascii=False)
            for e in events
            if e["type"] == "action.applied"
        ]

    assert outcomes(first["matchId"]) == outcomes(second["matchId"])

def test_events_available_immediately_after_create(tmp_path, monkeypatch):
    """建场返回后立刻拉事件不能 404：worker 可能还没领取任务。"""
    # 不能用带内嵌 worker 的 client：它可能在本次 GET 之前就把任务领走，
    # 让“还没有事件”的断言变成和调度线程赛跑（1.15.0 门禁偶发失败）。
    client = make_client(tmp_path, monkeypatch, worker=False)
    response = client.post(
        "/matches",
        json={
            "game": "twenty-questions",
            "seed": 7,
            "inlineWorker": False,
            "players": [{"id": "A"}, {"id": "B"}],
        },
    )
    assert response.status_code == 201, response.text
    match_id = response.json()["matchId"]

    payload = client.get(f"/matches/{match_id}/events")
    assert payload.status_code == 200, payload.text
    assert payload.json()["events"] == []

    with client.stream("GET", f"/matches/{match_id}/stream") as stream:
        assert stream.status_code == 200

# ---------- 安全响应头 / 请求体上限 / 探针 ----------

def test_events_tail_returns_last_page_in_order(client):
    """3D 页加载长对局取尾部事件：终局与最新局面必须在最后一页里。"""
    first = create(client)
    wait_finished(first["matchId"])
    full = client.get(f"/matches/{first['matchId']}/events").json()["events"]
    tail = client.get(f"/matches/{first['matchId']}/events?tail=1&limit=5").json()["events"]
    assert len(tail) == 5
    assert [e["seq"] for e in tail] == sorted(e["seq"] for e in tail)
    assert [e["seq"] for e in tail] == [e["seq"] for e in full[-5:]]
    assert tail[-1]["type"] == "match.ended"
    # tail 在 after >= 0 的增量续传里不生效，避免 SSE 轮询跳回旧位置。
    after = client.get(f"/matches/{first['matchId']}/events?tail=1&limit=5&after={full[0]['seq']}").json()["events"]
    assert after[0]["seq"] > full[0]["seq"]


def test_security_headers_are_present(client):
    response = client.get("/games")
    for header in ("x-content-type-options", "x-frame-options", "referrer-policy", "cross-origin-resource-policy"):
        assert response.headers.get(header), f"缺少安全响应头 {header}"

def test_oversized_body_is_rejected(client):
    """体积门禁按 Content-Length 提前拒绝，不把 2MB 以上的 body 交给解析器。"""
    payload = {
        "game": "twenty-questions",
        "players": [{"id": "A"}, {"id": "B"}],
        "inlineWorker": False,
        "padding": "x" * (3 * 1024 * 1024),
    }
    response = client.post("/matches", json=payload)
    assert response.status_code == 413, response.text[:200]

def test_script_list_has_an_item_cap(client):
    """体积上限之外还要有结构化上限：不然 2MB 以内仍能塞十万条。"""
    payload = {
        "game": "twenty-questions",
        "players": [{"id": "A", "script": ["ask:x=y"] * 5000}, {"id": "B"}],
        "inlineWorker": False,
    }
    response = client.post("/matches", json=payload)
    assert response.status_code == 422, response.text[:200]

def test_health_reports_checks(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"] == {"db": True, "queue": True}

def test_metrics_is_prometheus_text(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "melee_events_total" in response.text
    assert response.headers["content-type"].startswith("text/plain")


def test_metrics_business_keeps_recent_50_matches_and_buckets_the_rest(client):
    """每场一个 label 会无限增长：只暴露最近跑的 50 场，其余并成 _other。

    "最近"按该场最后一个事件时间排（不是 GROUP BY 的默认顺序），
    而且掉出前 50 的旧 label 要从 Gauge 注册表里真删掉，不能只增不减。
    """
    from datetime import datetime, timezone

    from services.match.eventlog import EventLog

    counts: list[tuple[str, int]] = []
    for index in range(52):
        match_id = f"m_metrics_{index:02d}"
        at = datetime(2026, 1, 1, 0, index // 60, index % 60, tzinfo=timezone.utc).isoformat()
        log = EventLog.open(api_module.DB_PATH, match_id)
        try:
            log.create_match("twenty-questions", 1, ["A", "B"])
            log.append(
                "match.created",
                {"game": "twenty-questions", "seed": 1, "players": ["A", "B"], "config": {}},
                at=at,
            )
            if index < 2:  # 最旧的两场各有两条事件 → 都归入 _other，共 4
                log.append("thought.delta", {"text": "..."}, player="A", at=at)
        finally:
            log.close()
        counts.append((match_id, 2 if index < 2 else 1))

    business = client.get("/metrics/business").json()["events"]
    assert len([key for key in business if key.startswith("m_metrics_")]) == 50
    for match_id, _ in counts[2:]:
        assert business[match_id] == 1
    assert "m_metrics_00" not in business and "m_metrics_01" not in business
    assert business["_other"] == 4

    # 再刷新一次（没有新比赛）：_other 不重复累加，被挤掉的旧 label 仍不出现
    again = client.get("/metrics/business").json()["events"]
    assert again["_other"] == 4
    assert "m_metrics_00" not in again

def test_openapi_hidden_in_token_mode(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setattr(api_module, "DB_PATH", Path(tmp_path) / "m.db")
    monkeypatch.setenv("MELEE_AUTH", "token")
    monkeypatch.setenv("MELEE_API_TOKENS", "a:t")
    client = TestClient(api_module.create_app())
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404

def test_frontend_is_served_from_same_origin(client):
    """单端口部署：根路径直接出观战页，API 仍可用。"""
    root = client.get("/")
    assert root.status_code == 200
    assert "melee" in root.text.lower()
    assert client.get("/index.html").status_code == 200
    assert client.get("/season.html").status_code == 200
    assert client.get("/games").status_code == 200
    assert client.get("/health").status_code == 200

def test_oversized_body_returns_a_readable_413(client):
    """413 必须可读，不能把连接直接断掉。

    真实缺陷：中间件看到 content-length 超限就直接 return，客户端还在写，
    内核发 RST——调用方看到的是 ConnectionResetError，不知道是自己发大了。

    修法的关键细节：必须把**声明长度的全部**读走再回 413。只读到上限就停，
    剩余字节留在内核缓冲，客户端读响应时照样被 RST（两次实测都踩过）。
    """
    huge = {"game": "nim", "players": [{"id": "A"}, {"id": "B"}], "x": "a" * (3 * 1024 * 1024)}
    response = client.post("/matches", json=huge)
    assert response.status_code == 413
    assert "上限" in response.json()["detail"]
    assert response.headers.get("connection") == "close"


def test_body_drain_has_a_time_budget():
    """慢客户端不能把工作线程挂住：排空必须有时间上限。

    这是那条 413 修复的另一半——只强调"读完"会引入 DoS：
    攻击者声明 1GB 然后一个字一个字发，服务端就一直等。
    """
    import inspect

    from services.match import api as api_module

    source = inspect.getsource(api_module._apply_security_headers)
    assert "_BODY_DRAIN_SECONDS" in source, "排空请求体没有时间上限"
    assert "_BODY_DRAIN_SECONDS" in dir(api_module) or hasattr(api_module, "_BODY_DRAIN_SECONDS")
    assert 0 < api_module._BODY_DRAIN_SECONDS <= 5, api_module._BODY_DRAIN_SECONDS


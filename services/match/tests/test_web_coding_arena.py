"""Web Coding Arena: engine, streaming protocol, previews, 3D/2D wiring."""
from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

import pytest

from services.match.agents.scripted import WebCodingAgent
from services.match.engine.base import Move
from services.match.engine.web_coding import WebCoding, prompt_for, score_submission
from services.match.eventlog import read_match
from services.match.prompting import protocol_for
from services.match.rehydrate import rehydrate
from services.match.tests.support import make_client, wait_finished
from services.match.worker import stop_inline_worker

ROOT = Path(__file__).resolve().parents[3]


def test_score_submission_is_deterministic_and_rewards_real_craft():
    prompt = prompt_for(3, "zh")
    html = WebCodingAgent("A").act({"prompt": prompt, "players": ["A", "B"]}, ["submit"]).move.value
    first = score_submission(html, prompt)
    second = score_submission(html, prompt)
    assert first == second
    assert sum(first.values()) >= 34
    bare = "<html><body><h1>hello</h1></body></html>"
    assert sum(score_submission(bare, prompt).values()) < sum(first.values())


def test_engine_validation_turn_order_and_winner():
    game = WebCoding()
    state = game.init(seed=11, players=["A", "B", "C"], config={"lang": "en"})
    assert game.current_player(state) == state["order"][0]
    current = game.current_player(state)
    other = next(p for p in state["players"] if p != current)
    rejected = game.apply(state, other, Move(kind="submit", value="<html></html>"))
    assert not rejected.legal
    bad = game.apply(state, current, Move(kind="submit", value="too short"))
    assert not bad.legal and bad.retryable

    observation = game.observe(state, current)
    agent = WebCodingAgent(current)
    thought: list[str] = []
    out = agent.act(observation, ["submit"], thought.append)
    assert thought and out.move.kind == "submit"
    result = game.apply(state, current, out.move)
    assert result.legal
    assert result.effects[0].kind == "web.submit"
    assert result.public_state["submittedCount"] == 1
    assert "html" in result.public_state["submissions"][0]
    state = result.next_state
    for _ in range(len(state["players"])):
        if state.get("finished"):
            break
        player = game.current_player(state)
        assert player is not None
        move = WebCodingAgent(player).act(game.observe(state, player), ["submit"]).move
        state = game.apply(state, player, move).next_state
    assert state["finished"] is True
    assert state["winner"] in state["players"]
    assert game.current_player(state) is None
    assert game.legal_moves(state, state["winner"]) == []


def test_live_web_coding_match_replays_previews_and_report(client):
    response = client.post(
        "/matches",
        json={
            "game": "web-coding",
            "seed": 33,
            "players": [{"id": "Model A"}, {"id": "Model B"}, {"id": "Model C"}],
        },
    )
    assert response.status_code == 201, response.text
    match_id = response.json()["matchId"]
    wait_finished(match_id)
    events = read_match(client.app.state.db_path, match_id)
    applied = [e for e in events if e["type"] == "action.applied"]
    assert len(applied) == 3
    assert all(e["payload"]["action"]["kind"] == "submit" for e in applied)
    assert sum(1 for e in events if e["type"] == "narration.line") >= 3
    assert sum(1 for e in events if e["type"] == "director.cue") >= 1
    rehydrated = rehydrate(client.app.state.db_path, match_id)
    assert rehydrated.finished and rehydrated.state["winner"]
    public = rehydrated.public_state()
    assert public["prompt"]["title"]
    assert public["submissions"][0]["html"].lstrip().lower().startswith("<!doctype html>")

    preview = client.get(f"/matches/{match_id}/preview/Model A")
    assert preview.status_code == 200
    assert preview.text.lstrip().lower().startswith("<!doctype html>")
    csp = preview.headers["content-security-policy"]
    assert "sandbox allow-scripts" in csp
    assert "default-src 'none'" in csp and "connect-src 'none'" in csp and "script-src 'unsafe-inline'" in csp
    assert preview.headers["x-frame-options"] == "SAMEORIGIN"
    missing = client.get(f"/matches/{match_id}/preview/Model Z")
    assert missing.status_code == 404

    recap = client.get(f"/matches/{match_id}/recap").json()
    assert recap["problems"] == []
    report = client.get(f"/matches/{match_id}/report").json()
    assert client.post("/reports/verify", json={"report": report}).json()["ok"] is True

    games = client.get("/games").json()
    assert any(item["gameId"] == "web-coding" for item in games["games"])
    benchmarks = client.get("/benchmarks").json()
    assert any(
        item.get("gameId") == "web-coding" and item.get("status") == "live"
        for source in benchmarks["sources"]
        for item in source["games"]
    )


def test_preview_replay_recorder_is_opt_in_and_keeps_csp(client):
    response = client.post(
        "/matches",
        json={
            "game": "web-coding",
            "seed": 34,
            "players": [{"id": "Model A"}, {"id": "Model B"}],
        },
    )
    assert response.status_code == 201, response.text
    match_id = response.json()["matchId"]
    wait_finished(match_id)
    plain = client.get(f"/matches/{match_id}/preview/Model A")
    recorded = client.get(f"/matches/{match_id}/preview/Model A?record=1")
    assert plain.status_code == recorded.status_code == 200
    assert plain.text.lstrip().lower().startswith("<!doctype html>")
    # 默认预览是原始提交的页面，不注入任何脚本。
    assert "melee-webcoding-record" not in plain.text
    assert "melee-webcoding-record" in recorded.text
    assert "rrweb" in recorded.text
    assert recorded.text.rstrip().endswith("</html>") or "</body>" in recorded.text
    assert recorded.headers["content-security-policy"] == plain.headers["content-security-policy"]
    csp = recorded.headers["content-security-policy"]
    assert "sandbox allow-scripts" in csp and "connect-src 'none'" in csp
    # 父页面与模板静态接线：vendored Replayer + 操作回放控件 + NOTICE 登记。
    page = (ROOT / "apps/web/webcoding.html").read_text(encoding="utf-8")
    script = (ROOT / "apps/web/src/webcoding.js").read_text(encoding="utf-8")
    assert 'id="wcReplayBtn"' in page and 'id="wcReplayFrame"' in page and 'id="wcReplayStage"' in page
    for marker in ("loadRrweb", "onReplayMessage", "playReplay", "record=1", "Replayer"):
        assert marker in script
    assert (ROOT / "apps/web/vendor/rrweb/rrweb.umd.min.js").is_file()
    assert "MIT" in (ROOT / "apps/web/vendor/rrweb/LICENSE").read_text(encoding="utf-8")
    assert "rrweb" in (ROOT / "NOTICE").read_text(encoding="utf-8")


def test_prompt_protocol_and_frontend_surfaces():
    text = protocol_for("web-coding")
    assert "HTML" in text and "submit" in text
    scene = (ROOT / "apps/web/src/arena3d-scenes.js").read_text(encoding="utf-8")
    models = (ROOT / "apps/web/src/arena3d-models.js").read_text(encoding="utf-8")
    render = (ROOT / "apps/web/src/watch/render.js").read_text(encoding="utf-8")
    page = (ROOT / "apps/web/webcoding.html").read_text(encoding="utf-8")
    assert "buildWebCoding" in scene and "case 'web-coding'" in scene
    assert "function buildWebCoding" in models and "webcodingPromptTexture" in models
    assert "renderWebCoding" in render and "/preview/" in render
    assert "sandbox=\"allow-scripts\"" in page and "Web Coding Arena" in page
    script = (ROOT / "apps/web/src/webcoding.js").read_text(encoding="utf-8")
    for marker in ("previewSrc", "wcAwards", "wcWinner", "sandbox", "newRound"):
        assert marker in script
    # Theme gate: new page text must not hardcode hex/rgba colours in HTML/JS.
    for name in ("webcoding.html", "webcoding.js", "embed-demo.html", "embed-sdk.js", "venues.js", "venues.html"):
        path = ROOT / "apps/web" / (name if "/" in name else name)
        if name.endswith(("embed-demo.html", "embed-sdk.js")):
            path = ROOT / "apps/web" / name
        elif name.startswith("venues.js"):
            path = ROOT / "apps/web/src/venues.js"
        elif name.startswith("webcoding.js"):
            path = ROOT / "apps/web/src/webcoding.js"
        text = path.read_text(encoding="utf-8")
        assert "rgba(" not in text


def test_web_coding_llm_prompt_uses_same_shared_brief_for_every_seat():
    game = WebCoding()
    state = game.init(seed=5, players=["Model A", "Model B", "Model C"], config={"lang": "zh"})
    observations = [game.observe(state, pid) for pid in state["players"]]
    assert len({obs["prompt"]["title"] for obs in observations}) == 1
    assert len({obs["prompt"]["brief"] for obs in observations}) == 1
    assert all(obs["prompt"]["requirements"] for obs in observations)
    assert len({obs["you"] for obs in observations}) == 3
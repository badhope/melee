"""v2.16 声明式高光故事板：结构、校验、可复现渲染与竖屏成品。"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from services.match.clips import Clip
from services.match.highlight_spec import (
    FORMAT,
    build_clip_spec,
    build_highlight_spec,
    build_storyboard,
    spec_hash,
    validate_storyboard,
    write_storyboard,
)
from services.match.render import _narration_at, draw_frame, find_ffmpeg, render_storyboard


def sample_events() -> list[dict]:
    """两条高光窗口不重叠的事件流：猜中（seq 2）与终局（seq 9）。"""
    raw = [
        {"seq": 0, "type": "match.created", "player": None, "payload": {"game": "twenty-questions", "players": ["A", "B"]}},
        {"seq": 1, "type": "narration.line", "player": None, "payload": {"text": "灰隼开始提问。"}},
        {"seq": 2, "type": "action.applied", "player": "A", "payload": {
            "action": {"kind": "guess", "value": "灯塔"},
            "effects": [{"kind": "guess", "value": "灯塔", "correct": True}],
        }},
        {"seq": 3, "type": "narration.line", "player": None, "payload": {"text": "灰隼直接报出灯塔，命中。"}},
        {"seq": 4, "type": "state.changed", "player": None, "payload": {"publicState": {"remainingPublic": 1}}},
        {"seq": 5, "type": "state.changed", "player": None, "payload": {"publicState": {"remainingPublic": 1}}},
        {"seq": 6, "type": "state.changed", "player": None, "payload": {"publicState": {"remainingPublic": 1}}},
        {"seq": 7, "type": "narration.line", "player": None, "payload": {"text": "终局确认。"}},
        {"seq": 8, "type": "state.changed", "player": None, "payload": {"publicState": {"remainingPublic": 1}}},
        {"seq": 9, "type": "match.ended", "player": None, "payload": {"winner": "A", "reason": "correct_guess", "finalState": {"remainingPublic": 1}}},
    ]
    return [{**event, "at": f"2026-12-30T00:00:{event['seq']:02d}Z"} for event in raw]


def test_storyboard_is_deterministic_and_self_contained():
    events = sample_events()
    first = build_storyboard("m_spec", events, limit=2, per_event_ms=900)
    second = build_storyboard("m_spec", events, limit=2, per_event_ms=900)
    assert first == second
    assert first["format"] == FORMAT
    assert (first["width"], first["height"], first["fps"]) == (1080, 1920, 10)
    assert first["clipCount"] == len(first["clips"]) == 2
    assert first["specHash"] == spec_hash(first)
    assert first["events"] == events
    assert validate_storyboard(first) == []
    # 单独保存成 JSON 后仍能还原出同一份数据与哈希。
    restored = json.loads(json.dumps(first, ensure_ascii=False))
    assert restored["specHash"] == first["specHash"]
    assert validate_storyboard(restored) == []


def test_storyboard_layers_transitions_and_narration():
    spec = build_storyboard("m_spec", sample_events(), limit=2, per_event_ms=900)
    first, second = spec["clips"]
    assert first["transition"] == {"name": "cut", "durationMs": 0}
    assert second["transition"]["name"] == "fade" and second["transition"]["durationMs"] > 0
    assert first["layers"][0]["type"] == "scene"
    roles = {layer.get("role") for layer in first["layers"] if layer.get("type") == "text"}
    assert roles == {"title", "subtitle"}
    event_layers = [layer for layer in first["layers"] if layer["type"] == "event"]
    assert [layer["seq"] for layer in event_layers] == [event["seq"] for event in first["events"]]
    assert event_layers[0]["startMs"] == 0 and event_layers[-1]["stopMs"] == first["durationMs"]
    narrations = [layer for layer in first["layers"] if layer["type"] == "narration"]
    assert narrations and "灰隼" in narrations[0]["text"]
    assert first["narration"][0]["seq"] == 1
    # 不同文案/参数会改变 specHash，防止“改字但没改版本”的静默漂移。
    changed = json.loads(json.dumps(spec, ensure_ascii=False))
    changed["clips"][0]["layers"][1]["text"] = "另一个标题"
    assert spec_hash(changed) != spec["specHash"]


def test_single_clip_spec_and_custom_transition():
    clip = Clip(kind="guess", title="猜中", detail="一锤定音", startSeq=1, endSeq=2,
                events=sample_events()[1:3], durationMs=1800)
    spec = build_highlight_spec(clip, per_event_ms=900, index=1, transition={"name": "cut", "durationMs": 0})
    assert spec["clipCount"] == 1
    assert spec["clips"][0]["id"].startswith("clip-02-guess")
    assert spec["clips"][0]["transition"] == {"name": "cut", "durationMs": 0}
    assert spec["width"] == 1080 and spec["height"] == 1920
    assert validate_storyboard(spec) == []
    # 首镜头默认 cut；非首镜头默认 fade。
    assert build_clip_spec(clip, index=0)["transition"]["name"] == "cut"
    assert build_clip_spec(clip, index=1)["transition"]["name"] == "fade"


def test_validate_storyboard_reports_structure_problems():
    spec = build_storyboard("m_spec", sample_events(), limit=1, per_event_ms=900)
    assert validate_storyboard("not-a-dict") == ["故事板必须是对象"]
    broken = json.loads(json.dumps(spec, ensure_ascii=False))
    broken["format"] = "other"
    broken["version"] = 99
    broken["width"] = 0
    broken["clips"][0]["layers"] = [layer for layer in broken["clips"][0]["layers"] if layer["type"] != "text"]
    broken["clips"][0]["transition"] = {"name": "wipe", "durationMs": -1}
    broken_events = [layer for layer in broken["clips"][0]["layers"] if layer["type"] == "event"]
    broken_events[0]["stopMs"] = 1
    broken["specHash"] = "deadbeef"
    problems = validate_storyboard(broken)
    assert any("格式" in item for item in problems)
    assert any("版本" in item for item in problems)
    assert any("width" in item for item in problems)
    assert any("specHash" in item for item in problems)
    assert any("转场" in item for item in problems)
    assert any("标题图层" in item for item in problems)
    assert any("时间线" in item for item in problems)


def test_validate_storyboard_edge_branches():
    assert validate_storyboard({"format": "x"})[-1] == "故事板没有镜头"
    bad_clip = {
        "format": FORMAT,
        "version": 1,
        "width": 1,
        "height": 1,
        "fps": 10,
        "clips": ["oops"],
    }
    assert "镜头 1 不是对象" in validate_storyboard(bad_clip)
    spec = build_storyboard("m_spec", sample_events(), limit=1, per_event_ms=900)
    clip = spec["clips"][0]
    # 缺字段 + 事件图层数与事件数不一致 + 转场时长非整数 + 事件时长回退
    broken = {**spec, "specHash": ""}
    broken["clips"] = [{**clip, "title": "", "layers": [], "events": clip["events"], "transition": {"name": "fade", "durationMs": "x"}}]
    problems = validate_storyboard(broken)
    assert any("缺少" in item for item in problems)
    assert any("图层缺少" in item for item in problems)
    assert any("转场时长非法" in item for item in problems)
    # 事件图层数与事件数不一致
    mismatched = {**spec, "specHash": "", "clips": [{**clip, "layers": [layer for layer in clip["layers"] if layer["type"] != "event"]}]}
    assert any("事件图层数" in item for item in validate_storyboard(mismatched))
    # 事件图层乱序/重叠
    disordered = {**spec, "specHash": "", "clips": [json.loads(json.dumps(clip, ensure_ascii=False))]}
    disordered_events = [layer for layer in disordered["clips"][0]["layers"] if layer["type"] == "event"]
    disordered_events[1]["startMs"] = 100
    disordered_events[1]["stopMs"] = 1000
    assert any("事件时间线不连续" in item for item in validate_storyboard(disordered))
    # 未覆盖镜头时长 + 事件时长为负
    short = {**spec, "specHash": "", "clips": [json.loads(json.dumps(clip, ensure_ascii=False))]}
    short["clips"][0]["durationMs"] = 1
    assert any("事件时间线未覆盖镜头时长" in item for item in validate_storyboard(short))
    short["clips"][0]["durationMs"] = clip["durationMs"]
    event_layers = [layer for layer in short["clips"][0]["layers"] if layer["type"] == "event"]
    event_layers[0]["stopMs"] = 0
    assert any("事件时长非法" in item for item in validate_storyboard(short))


def test_narration_lookup_and_vertical_frame_changes():
    spec = build_storyboard("m_spec", sample_events(), limit=1, per_event_ms=900)
    clip = spec["clips"][0]
    narration_layers = [layer for layer in clip["layers"] if layer["type"] == "narration"]
    assert narration_layers
    assert _narration_at(clip, narration_layers[0]["startMs"]) == narration_layers[0]["text"]
    assert _narration_at(clip, 0) in ("", narration_layers[0]["text"])
    assert _narration_at(clip, 10**9) == ""
    event = clip["events"][0]
    base = {"template": "vertical", "index": 0, "total": len(clip["events"])}
    plain = draw_frame(event, clip=Clip(kind="x", title=clip["title"], detail=clip["detail"], startSeq=0, endSeq=0, events=clip["events"]), context=base)
    with_narr = draw_frame(event, clip=Clip(kind="x", title=clip["title"], detail=clip["detail"], startSeq=0, endSeq=0, events=clip["events"]), context={**base, "narrationText": "旁白来了"})
    assert plain.size == (1080, 1920)
    assert plain.tobytes() != with_narr.tobytes()
    # 重叠旁白取更晚开始的那条
    layered = {"layers": [
        {"type": "narration", "text": "旧", "startMs": 0, "stopMs": 1000},
        {"type": "narration", "text": "新", "startMs": 500, "stopMs": 1500},
    ]}
    assert _narration_at(layered, 600) == "新"
    assert _narration_at(layered, 1200) == "新"
    assert _narration_at(layered, 200) == "旧"


@pytest.mark.skipif(find_ffmpeg() is None, reason="环境里没有 ffmpeg")
def test_render_storyboard_produces_vertical_short_with_fade(tmp_path):
    spec = build_storyboard("m_spec", sample_events(), limit=2, per_event_ms=100)
    out = tmp_path / "storyboard.mp4"
    result = render_storyboard(spec, out)
    assert result.path == out and out.exists() and result.bytes > 1000
    assert result.frames == sum(len(clip["events"]) for clip in spec["clips"])
    assert result.duration_ms == result.frames * 100
    json_path = write_storyboard(spec, tmp_path / "storyboard.json")
    assert json.loads(json_path.read_text(encoding="utf-8"))["specHash"] == spec["specHash"]
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        probe = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(out)],
            capture_output=True, text=True, check=True,
        )
        assert probe.stdout.strip() == "1080,1920"


def test_render_storyboard_errors(tmp_path):
    spec = build_storyboard("m_spec", sample_events(), limit=1, per_event_ms=900)
    with pytest.raises(ValueError, match="故事板无效"):
        render_storyboard({**spec, "format": "wrong"}, tmp_path / "x.mp4", ffmpeg="ffmpeg")
    with pytest.raises(RuntimeError, match="ffmpeg"):
        render_storyboard(spec, tmp_path / "x.mp4", ffmpeg="")
    # 找不到对应事件的图层
    broken = json.loads(json.dumps(spec, ensure_ascii=False))
    broken["specHash"] = ""
    event_layers = [layer for layer in broken["clips"][0]["layers"] if layer["type"] == "event"]
    event_layers[0]["seq"] = 9999
    event_layers[0]["eventIndex"] = 9999
    with pytest.raises(ValueError, match="找不到对应事件"):
        render_storyboard(broken, tmp_path / "y.mp4", ffmpeg="/bin/true")


def test_render_storyboard_fallback_index_by_seq_and_bad_spec_hash(tmp_path, monkeypatch):
    """事件图层缺 eventIndex 时按 seq 回退；无效 specHash 在自检阶段就被拦下。"""
    spec = build_storyboard("m_spec", sample_events(), limit=1, per_event_ms=100)
    broken = json.loads(json.dumps(spec, ensure_ascii=False))
    broken["specHash"] = "bad"
    with pytest.raises(ValueError, match="故事板无效"):
        render_storyboard(broken, tmp_path / "z.mp4", ffmpeg="/bin/true")
    if find_ffmpeg() is None:
        pytest.skip("no ffmpeg")
    fallback = json.loads(json.dumps(spec, ensure_ascii=False))
    fallback["specHash"] = ""
    for layer in fallback["clips"][0]["layers"]:
        if layer["type"] == "event":
            layer.pop("eventIndex", None)
    result = render_storyboard(fallback, tmp_path / "by-seq.mp4")
    assert result.frames > 0


def test_storyboard_api_and_render_route(client, monkeypatch):
    from services.match.render import RenderResult
    from services.match.routes import media as media_module
    from services.match.tests.support import create, wait_finished

    data = create(client)
    wait_finished(data["matchId"])
    match_id = data["matchId"]
    response = client.get(f"/matches/{match_id}/storyboard?limit=2&perEventMs=300")
    assert response.status_code == 200, response.text
    spec = response.json()
    assert spec["format"] == "melee.storyboard/1"
    assert (spec["width"], spec["height"], spec["fps"]) == (1080, 1920, 10)
    assert spec["clips"] and spec["specHash"] == spec_hash(spec)
    assert spec["clips"][0]["layers"][0]["type"] == "scene"
    broadcast = client.get(f"/matches/{match_id}/storyboard?template=broadcast").json()
    assert (broadcast["width"], broadcast["height"]) == (1600, 900)

    monkeypatch.setattr(media_module, "find_ffmpeg", lambda: "/usr/bin/ffmpeg")

    def fake_render(spec, out_path, **_kwargs):
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"fake-storyboard-mp4")
        assert spec["width"] == 1080 and spec["height"] == 1920
        return RenderResult(path=out_path, frames=12, duration_ms=1200, bytes=19)

    monkeypatch.setattr("services.match.render.render_storyboard", fake_render)
    rendered = client.post(f"/matches/{match_id}/storyboard/render?limit=1&perEventMs=200")
    assert rendered.status_code == 200, rendered.text
    body = rendered.json()
    assert body["file"] == "storyboard.mp4"
    assert body["videoUrl"] == f"/matches/{match_id}/clips/storyboard.mp4"
    assert body["width"] == 1080 and body["height"] == 1920 and body["frames"] == 12
    assert body["specHash"] == spec["specHash"] or len(body["specHash"]) == 64
    saved = client.get(body["storyboardUrl"])
    assert saved.status_code == 200
    assert saved.headers["content-type"].startswith("application/json")
    assert saved.json()["format"] == "melee.storyboard/1"


def test_storyboard_routes_edge_states(tmp_path, monkeypatch):
    from services.match.routes import media as media_module
    from services.match.tests.support import create, make_client

    client = make_client(tmp_path, monkeypatch, worker=False)
    data = create(client, inlineWorker=False)
    match_id = data["matchId"]
    empty = client.get(f"/matches/{match_id}/storyboard")
    assert empty.status_code == 200 and empty.json()["clipCount"] == 0
    assert client.post(f"/matches/{match_id}/storyboard/render").status_code == 404

    monkeypatch.setattr(media_module, "find_ffmpeg", lambda: None)
    assert client.post(f"/matches/{match_id}/storyboard/render").status_code == 503
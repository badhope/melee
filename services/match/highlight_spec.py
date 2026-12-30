"""声明式高光故事板（inspiration: Editly edit spec）。

把「剪什么」进一步变成一份可复现的 JSON 剪辑单：镜头（clip）、镜头内逐事件时间线、
标题/副标题/旁白图层与镜头间转场都写在数据里，渲染器只负责按单执行。

- 纯数据构建，不依赖 PIL/ffmpeg，也不读取时钟或随机数；
- `storyboard.json` 自带源事件，单独保存即可离线重渲染；
- `specHash` 覆盖除自身外的全部字段，用于比较两份剪辑单是否一致。
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .clips import Clip, build_clips

FORMAT = "melee.storyboard/1"
CLIP_FORMAT = "melee.highlight-clip/1"
SPEC_VERSION = 1
FPS = 10
VERTICAL_WIDTH = 1080
VERTICAL_HEIGHT = 1920
BROADCAST_WIDTH = 1600
BROADCAST_HEIGHT = 900
DEFAULT_TRANSITION = {"name": "fade", "durationMs": 160}
VALID_TRANSITIONS = ("cut", "fade")
NARRATION_EVENTS = ("narration.line", "thought.delta")


def dimensions_for(template: str) -> tuple[int, int]:
    if template == "vertical":
        return VERTICAL_WIDTH, VERTICAL_HEIGHT
    return BROADCAST_WIDTH, BROADCAST_HEIGHT


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def spec_hash(spec: dict[str, Any]) -> str:
    body = {key: value for key, value in spec.items() if key != "specHash"}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def _clip_id(index: int, clip: Clip) -> str:
    slug = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in clip.kind).strip("-") or "clip"
    return f"clip-{index + 1:02d}-{slug}"


def _narration_layers(clip: Clip, per_event_ms: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    layers: list[dict[str, Any]] = []
    script: list[dict[str, Any]] = []
    for index, event in enumerate(clip.events):
        if event.get("type") not in NARRATION_EVENTS:
            continue
        text = str((event.get("payload") or {}).get("text") or "").strip()
        if not text:
            continue
        start_ms = index * per_event_ms
        stop_ms = start_ms + per_event_ms
        layers.append(
            {
                "type": "narration",
                "text": text,
                "startMs": start_ms,
                "stopMs": stop_ms,
            }
        )
        script.append({"seq": event.get("seq"), "text": text, "startMs": start_ms, "stopMs": stop_ms})
    return layers, script


def build_clip_spec(
    clip: Clip,
    *,
    index: int = 0,
    template: str = "vertical",
    per_event_ms: int = 900,
    transition: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """把一个 Clip 展开成声明式镜头：事件层、文字层、旁白层与转场。"""
    template = template if template in ("vertical", "broadcast", "spotlight", "scorecard") else "vertical"
    width, height = dimensions_for(template)
    duration_ms = max(0, int(clip.durationMs))
    layers: list[dict[str, Any]] = [
        {
            "type": "scene",
            "template": template,
            "width": width,
            "height": height,
            "fps": FPS,
            "palette": "melee-dark",
        },
        {
            "type": "text",
            "role": "title",
            "text": clip.title,
            "startMs": 0,
            "stopMs": duration_ms,
        },
        {
            "type": "text",
            "role": "subtitle",
            "text": clip.detail,
            "startMs": 0,
            "stopMs": duration_ms,
        },
    ]
    for event_index, event in enumerate(clip.events):
        start_ms = event_index * per_event_ms
        layers.append(
            {
                "type": "event",
                "seq": event.get("seq"),
                "eventType": event.get("type"),
                "eventIndex": event_index,
                "startMs": start_ms,
                "stopMs": start_ms + per_event_ms,
                "progress": {"index": event_index, "total": len(clip.events)},
            }
        )
    narration_layers, narration_script = _narration_layers(clip, per_event_ms)
    layers.extend(narration_layers)

    fade = dict(DEFAULT_TRANSITION)
    transition_out = dict(transition) if transition else (fade if index > 0 else {"name": "cut", "durationMs": 0})
    return {
        "format": CLIP_FORMAT,
        "id": _clip_id(index, clip),
        "kind": clip.kind,
        "title": clip.title,
        "detail": clip.detail,
        "startSeq": clip.startSeq,
        "endSeq": clip.endSeq,
        "eventCount": len(clip.events),
        "durationMs": duration_ms,
        "transition": {
            "name": str(transition_out.get("name") or "cut"),
            "durationMs": max(0, int(transition_out.get("durationMs") or 0)),
        },
        "layers": layers,
        "narration": narration_script,
        "events": clip.events,
    }


def build_highlight_spec(
    clip: Clip,
    *,
    template: str = "vertical",
    per_event_ms: int = 900,
    index: int = 0,
    transition: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """单镜头故事板，方便 `render_storyboard` 直接吃。"""
    width, height = dimensions_for(template)
    spec: dict[str, Any] = {
        "format": FORMAT,
        "version": SPEC_VERSION,
        "matchId": "",
        "template": template,
        "width": width,
        "height": height,
        "fps": FPS,
        "clipCount": 1,
        "durationMs": int(clip.durationMs),
        "defaults": {"transition": {"name": "cut", "durationMs": 0}},
        "clips": [build_clip_spec(clip, index=index, template=template, per_event_ms=per_event_ms, transition=transition)],
        "events": list(clip.events),
    }
    spec["specHash"] = spec_hash(spec)
    return spec


def build_storyboard(
    match_id: str,
    events: list[dict[str, Any]],
    *,
    limit: int = 3,
    per_event_ms: int = 900,
    template: str = "vertical",
    lang: str = "",
) -> dict[str, Any]:
    """整场比赛的高光故事板：多镜头 + 声明式转场，默认 1080×1920 竖屏。"""
    template = template if template in ("vertical", "broadcast", "spotlight", "scorecard") else "vertical"
    width, height = dimensions_for(template)
    clips = build_clips(events, limit=limit, per_event_ms=per_event_ms, lang=lang)
    clip_specs = [
        build_clip_spec(clip, index=index, template=template, per_event_ms=per_event_ms)
        for index, clip in enumerate(clips)
    ]
    spec: dict[str, Any] = {
        "format": FORMAT,
        "version": SPEC_VERSION,
        "matchId": match_id,
        "template": template,
        "width": width,
        "height": height,
        "fps": FPS,
        "clipCount": len(clip_specs),
        "durationMs": sum(int(item["durationMs"]) for item in clip_specs),
        "defaults": {"transition": dict(DEFAULT_TRANSITION)},
        "credits": {"music": "none", "narration": "event-log"},
        "eventCount": len(events),
        "clips": clip_specs,
        "events": list(events),
    }
    spec["specHash"] = spec_hash(spec)
    return spec


def write_storyboard(spec: dict[str, Any], path: str | Path) -> Path:
    """把故事板写成可读 JSON；内容完全由 spec 决定。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def validate_storyboard(spec: dict[str, Any]) -> list[str]:
    """渲染前自检：结构、时间线、转场与哈希。"""
    problems: list[str] = []
    if not isinstance(spec, dict):
        return ["故事板必须是对象"]
    if spec.get("format") != FORMAT:
        problems.append("故事板格式不匹配")
    if spec.get("version") != SPEC_VERSION:
        problems.append("故事板版本不匹配")
    for key in ("width", "height", "fps"):
        value = spec.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            problems.append(f"{key} 必须是正整数")
    clips = spec.get("clips")
    if not isinstance(clips, list) or not clips:
        return problems + ["故事板没有镜头"]
    if spec.get("specHash") and spec["specHash"] != spec_hash(spec):
        problems.append("specHash 与内容不一致")
    known_transitions = set(VALID_TRANSITIONS)
    for clip_index, clip in enumerate(clips):
        prefix = f"镜头 {clip_index + 1}"
        if not isinstance(clip, dict):
            problems.append(f"{prefix} 不是对象")
            continue
        for key in ("id", "durationMs", "layers", "events"):
            if not clip.get(key):
                problems.append(f"{prefix} 缺少 {key}")
        transition = clip.get("transition") or {}
        if transition.get("name") not in known_transitions:
            problems.append(f"{prefix} 转场未知")
        if not isinstance(transition.get("durationMs"), int) or transition.get("durationMs", 0) < 0:
            problems.append(f"{prefix} 转场时长非法")
        layers = clip.get("layers") if isinstance(clip.get("layers"), list) else []
        types = {layer.get("type") for layer in layers if isinstance(layer, dict)}
        for required in ("scene", "text", "event"):
            if required not in types:
                problems.append(f"{prefix} 图层缺少 {required}")
        title_layers = [layer for layer in layers if isinstance(layer, dict) and layer.get("type") == "text"]
        if not any(layer.get("role") == "title" for layer in title_layers):
            problems.append(f"{prefix} 缺少标题图层")
        events = clip.get("events") if isinstance(clip.get("events"), list) else []
        event_layers = [layer for layer in layers if isinstance(layer, dict) and layer.get("type") == "event"]
        if events and len(event_layers) != len(events):
            problems.append(f"{prefix} 事件图层数与事件数不一致")
        duration = clip.get("durationMs")
        if isinstance(duration, int) and duration > 0 and event_layers:
            ordered = sorted(event_layers, key=lambda layer: layer.get("startMs", 0))
            cursor = 0
            for layer in ordered:
                if layer.get("startMs") != cursor:
                    problems.append(f"{prefix} 事件时间线不连续")
                    break
                stop = layer.get("stopMs")
                if not isinstance(stop, int) or stop <= cursor:
                    problems.append(f"{prefix} 事件时长非法")
                    break
                cursor = stop
            else:
                if cursor != duration:
                    problems.append(f"{prefix} 事件时间线未覆盖镜头时长")
    return problems
"""非棋类专用场景关键事件 → cannon-es 碎屑 / 镜头冲击 / 镜头取景。

上一轮只验证了棋盘吃子碎屑；这一层覆盖 Coup 淘汰、黑手党出局、海战棋命中/击沉、
吹牛骰掉骰、代号翻牌五类专用场景。纯函数逻辑由 apps/web/test/arena3d-cues.test.mjs 覆盖，
这里锁住模块接线、事件触发条件、镜头冲击衰减与 Web Coding/德州扑克的近距离取景。
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "apps" / "web"
SRC = WEB / "src"


def test_cues_module_is_pure_and_covers_five_special_scenes():
    src = (SRC / "arena3d-cues.js").read_text(encoding="utf-8")
    for needle in (
        "export function cueSnapshot",
        "export function specialCues",
        "export function rotateStagePoint",
        "case 'coup':",
        "case 'mafia':",
        "case 'battleship':",
        "case 'liars':",
        "case 'codenames':",
        "prev.status !== 'live'",
        "return cues.slice(0, 4)",
    ):
        assert needle in src, needle
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", src)
    assert "import " not in src, "cue 纯函数不得依赖 Three.js 或 DOM"


def test_arena3d_sync_diff_and_dispatches_special_cues_to_rigid_effects():
    js = (SRC / "arena3d.js").read_text(encoding="utf-8")
    for needle in (
        "import { cueSnapshot, specialCues, rotateStagePoint } from './arena3d-cues.js'",
        "function applySpecialCues(kind)",
        "const next = cueSnapshot(view, kind)",
        "const cues = specialCues(specialCueState, next, kind)",
        "if (specialCueKind === kind && specialCueState && rigidEffects)",
        "rigidEffects.burst(point.x, point.z, css(cue.colorToken), cue.count, {",
        "if (kindChanged) resetSpecialCues()",
        "applySpecialCues(special.kind)",
        "resetSpecialCues()",
        "stageHost.dataset.physics = 'burst'",
        "specialCueState = next",
        "specialCueKind = kind",
    ):
        assert needle in js, needle


def test_rigid_burst_accepts_special_event_options():
    src = (SRC / "arena3d-rigid.js").read_text(encoding="utf-8")
    for needle in (
        "function burst(x, z, color = null, count = 7, options = {})",
        "Number.isFinite(opts.scale) ? opts.scale : 1",
        "Number.isFinite(opts.spread) ? opts.spread : 0.24",
        "Number.isFinite(opts.up) ? opts.up : 2.6",
        "Number.isFinite(opts.ttl) ? opts.ttl : 2.2",
        "scaleBase * (0.55 + Math.random() * 0.6)",
    ):
        assert needle in src, needle


def test_camera_impact_pulse_scales_fov_and_exposure_then_restores():
    js = (SRC / "arena3d.js").read_text(encoding="utf-8")
    for needle in (
        "function triggerImpact(strength = 0.5)",
        "impactPulse = Math.max(impactPulse, value)",
        "if (impactPulse > 0.01) stageHost.dataset.impact = impactPulse.toFixed(2)",
        "const fov = cameraBaseFov + (Number(tracks.fovOffset) || 0) - impactPulse * 1.8",
        "const amplitude = Math.max(0.2, 1 + impactPulse * 0.18 + (Number(tracks.exposure) || 0))",
        "renderer.toneMappingExposure = (qualityProfile.exposure || 1.04) * amplitude",
        "if (keyLight) keyLight.intensity = keyLightBase * Math.max(0.2, 1 + (Number(tracks.light) || 0))",
        "arenaShell?.setVfxIntensity?.(Math.max(0.15, 1 + (Number(tracks.vfx) || 0)))",
        "if (impactPulse > 0.003) impactPulse *= Math.exp(-rawDt * 8.5)",
        "else if (stageHost.dataset.impact) delete stageHost.dataset.impact",
        "impact: Number(impactPulse.toFixed(2))",
    ):
        assert needle in js, needle
    # reduced-motion 下镜头冲击必须静默
    assert "if (reducedMotionQuery?.matches) return" in js


def test_special_scene_camera_gets_closer_for_webcoding_and_poker():
    js = (SRC / "arena3d.js").read_text(encoding="utf-8")
    assert "if (lastSpecialKind === 'webcoding')" in js
    assert "if (lastSpecialKind === 'poker')" in js
    assert "r * 2.05, r * 1.28" in js
    assert "r * 2.28, r * 1.38" in js
    models = (SRC / "arena3d-models.js").read_text(encoding="utf-8")
    assert "webcoding: 6.6" in models
    assert "desk.scale.setScalar(count <= 2 ? 1.16 : count === 3 ? 1.02 : 0.92)" in models
"""舞台导演序列（Theatre.js 思路）+ SMAA 抗锯齿 + VFX 强度联动。

v2.12.0 的 3D 导演层：用关键帧轨道描述 intro / winner / capture 三个舞台序列，
统一驱动 FOV、曝光、主光与 VFX 强度；medium 档在无 MSAA 时启用官方 Three r187
SMAAPass（MIT）。纯函数与采样在 apps/web/test/arena3d-sequence.test.mjs 覆盖。
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "apps" / "web"
SRC = WEB / "src"


def test_sequence_module_is_pure_with_three_presets_and_cues():
    src = (SRC / "arena3d-sequence.js").read_text(encoding="utf-8")
    for needle in (
        "export const EASINGS",
        "export function applyEasing(name, u)",
        "export function sampleTrack(keyframes, t)",
        "export function sampleSequence(sequence, t)",
        "export function sequenceCues(sequence, from, to)",
        "export function sampleTracksSum(entries)",
        "export const STAGE_SEQUENCES",
        "intro: Object.freeze({",
        "winner: Object.freeze({",
        "capture: Object.freeze({",
        "fovOffset:",
        "exposure:",
        "light:",
        "vfx:",
        "type: 'burst'",
        "export function getStageSequence(id)",
    ):
        assert needle in src, needle
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", src)
    assert "import " not in src
    # 三条序列都必须在结束时回到 0，允许任意叠加/打断而不污染基准状态。
    assert src.count("{ t: 1.6, value: 0") >= 3
    assert src.count("{ t: 3.2, value: 0") >= 3
    assert src.count("{ t: 0.9, value: 0") >= 1


def test_arena3d_runs_stage_sequences_across_all_channels_and_cues():
    js = (SRC / "arena3d.js").read_text(encoding="utf-8")
    for needle in (
        "import { getStageSequence, sampleSequence, sampleTracksSum, sequenceCues as sequenceCrossedCues } from './arena3d-sequence.js'",
        "function playStageSequence(id, options = {})",
        "function handleStageCue(cue)",
        "function stepStageSequences(dt)",
        "function applyStageState()",
        "stepStageSequences(rawDt)",
        "applyStageState()",
        "const sequence = getStageSequence(id)",
        "playStageSequence('intro')",
        "playStageSequence('winner')",
        "playStageSequence('capture', { stacking: true })",
        "if (id === 'intro' && introStagePlayed && !options.force) return false",
        "rigidEffects.burst(Number(payload.x) || 0, Number(payload.z) || 0, css(payload.colorToken || '--a3-gold')",
        "sequenceCrossedCues(item.sequence, cueFrom, to)",
        "get sequence() {",
        "active: activeStageSequences.map((item) => item.id)",
        "played: [...playedStageSequences]",
        "tracks: { ...stageTrackState }",
        "stageHost.dataset.sequence = activeStageSequences.map((item) => item.id).join(',')",
        "delete stageHost.dataset.sequence",
        "if (reducedMotionQuery?.matches) return false",
    ):
        assert needle in js, needle
    # winner 与 celebrate 同帧触发一次；setBoard 与特殊 cue 均触发 capture。
    assert js.count("playStageSequence('winner')") == 1
    assert js.count("playStageSequence('capture', { stacking: true })") == 2


def test_vfx_layer_exposes_sequence_intensity():
    vfx = (SRC / "arena3d-vfx.js").read_text(encoding="utf-8")
    for needle in (
        "let vfxIntensity = 1",
        "return { group, update() {}, setIntensity() {}, dispose() {} }",
        "beam.baseOpacity * vfxIntensity",
        "(0.52 + Math.sin(seconds * 1.1) * 0.08) * vfxIntensity",
        "(0.65 + Math.sin(seconds * 2.1) * 0.2) * vfxIntensity",
        "function setIntensity(value)",
        "vfxIntensity = Math.max(0.1, Math.min(2.2, next))",
        "return { group, update, setIntensity, dispose }",
    ):
        assert needle in vfx, needle
    shell = (SRC / "arena3d-arena.js").read_text(encoding="utf-8")
    assert "setVfxIntensity(value) {" in shell
    assert "vfx.setIntensity?.(value)" in shell


def test_smaa_pass_is_vendored_and_used_only_when_msaa_is_off():
    smaa = WEB / "vendor" / "three" / "addons" / "postprocessing" / "SMAAPass.js"
    shader = WEB / "vendor" / "three" / "addons" / "shaders" / "SMAAShader.js"
    assert smaa.is_file() and shader.is_file()
    assert "class SMAAPass extends Pass" in smaa.read_text(encoding="utf-8")
    assert "SMAABlendShader" in shader.read_text(encoding="utf-8")
    js = (SRC / "arena3d.js").read_text(encoding="utf-8")
    for needle in (
        "import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js'",
        "smaaPass = new SMAAPass()",
        "composer.addPass(smaaPass)",
        "smaaPass.enabled = Boolean(qualityProfile?.smaa) && wantMsaa === 0 && qualityLevel !== 'low'",
        "stageHost.dataset.smaa = smaaPass.enabled ? 'on' : 'off'",
        "smaa: Boolean(qualityProfile.smaa)",
    ):
        assert needle in js, needle
    quality = (SRC / "arena3d-quality.js").read_text(encoding="utf-8")
    assert "smaa: false," in quality
    assert "smaa: true," in quality
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    assert "SMAAPass" in notice
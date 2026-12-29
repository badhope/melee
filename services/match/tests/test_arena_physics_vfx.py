"""3D 赛场物理引擎与视觉特效层：cannon-es 刚体礼花/吃子碎屑、体积光/余烬/调色 Pass。

真实刚体运动由浏览器实测覆盖（礼花与吃子碎屑均触发、零报错）；这里锁住
cannon-es 许可证与 vendor、事件接线、low 档跳过重脚本，以及新 VFX 的颜色令牌口径。
"""

from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[3] / "apps" / "web"
SRC = WEB / "src"
NOTICE = Path(__file__).resolve().parents[3] / "NOTICE"


def test_cannon_es_is_vendored_with_license():
    vendor = WEB / "vendor" / "cannon-es"
    engine = vendor / "cannon-es.js"
    assert engine.is_file() and engine.stat().st_size > 100_000
    source = engine.read_text(encoding="utf-8")
    assert "class World" in source and "class Body" in source
    assert "export {" in source and "World }" in source
    license_text = (vendor / "LICENSE").read_text(encoding="utf-8")
    assert "cannon.js Authors" in license_text and "Permission is hereby granted" in license_text
    notice = NOTICE.read_text(encoding="utf-8")
    assert "cannon-es" in notice and "MIT" in notice


def test_rigid_module_uses_cannon_es_for_celebration_and_capture_burst():
    src = (SRC / "arena3d-rigid.js").read_text(encoding="utf-8")
    for needle in (
        "import * as CANNON from '../vendor/cannon-es/cannon-es.js'",
        "export function createRigidEffects",
        "new CANNON.World({ gravity: new CANNON.Vec3(0, -11.5, 0) })",
        "new CANNON.Plane()",
        "new CANNON.Box(",
        "function celebrate()",
        "function burst(",
        "reducedMotion",
        "const CAPACITY = { medium: 32, high: 64, ultra: 96 }",
        "quality === 'ultra' ? 76 : quality === 'high' ? 44 : 18",
        "world.step(1 / 60, step, 3)",
        "instancedMesh" if False else "new THREE.InstancedMesh(",
    ):
        assert needle in src, needle
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", src)


def test_arena3d_dynamically_loads_rigid_layer_only_above_low():
    js = (SRC / "arena3d.js").read_text(encoding="utf-8")
    for needle in (
        "async function ensureRigidEffects(level)",
        "rigidModulePromise = import('./arena3d-rigid.js')",
        "if (disposed || qualityLevel === 'low' || qualityLevel !== level) return",
        "function syncRigidForQuality()",
        "if (qualityLevel === 'low') {\n    disposeRigidEffects()",
        "rigidEffects.burst(item.group.position.x, item.group.position.z, css(token), 7)",
        "rigidEffects.celebrate()",
        "if (rigidEffects) rigidEffects.update(rawDt)",
        "engine: 'cannon-es'",
        "stageHost.dataset.physics = n > 0 ? 'celebrate' : 'reduced'",
        "get viewState()",
    ):
        assert needle in js, needle
    # low 档完全跳过物理模块下载：动态 import 只出现在 ensureRigidEffects，且前面先判 low。
    assert js.count("import('./arena3d-rigid.js')") == 1


def test_vfx_layer_has_beams_embers_arch_sparks_and_respects_low():
    src = (SRC / "arena3d-vfx.js").read_text(encoding="utf-8")
    for needle in (
        "export function createStudioVfx",
        "if (quality === 'low')",
        "CylinderGeometry(spec.top, spec.bottom, spec.height, 20, 1, true)",
        "const emberCount = quality === 'ultra' ? 180 : quality === 'high' ? 90 : 42",
        "const archCount = quality === 'ultra' ? 36 : quality === 'high' ? 24 : 0",
        "new THREE.PointsMaterial(",
        "function update(now)",
    ):
        assert needle in src, needle
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", src)
    shell = (SRC / "arena3d-arena.js").read_text(encoding="utf-8")
    assert "import { createStudioVfx } from './arena3d-vfx.js'" in shell
    assert "const vfx = createStudioVfx({ css, quality })" in shell
    assert "vfx.update(now)" in shell and "vfx.dispose()" in shell


def test_cinematic_grade_pass_is_wired_with_quality_scaled_uniforms():
    js = (SRC / "arena3d.js").read_text(encoding="utf-8")
    for needle in (
        "import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js'",
        "const GRADE_SHADER = {",
        "uniform float uVignette;",
        "uniform float uGrain;",
        "uniform float uChroma;",
        "gradePass = new ShaderPass(GRADE_SHADER)",
        "composer.addPass(gradePass)",
        "gradePass.uniforms.uVignette.value = qualityProfile?.vignette ?? 0",
        "gradePass.uniforms.uGrain.value = qualityProfile?.grain ?? 0",
        "gradePass.uniforms.uChroma.value = qualityProfile?.chroma ?? 0",
        "if (gradePass) gradePass.uniforms.uTime.value = seconds",
    ):
        assert needle in js, needle
    quality = (SRC / "arena3d-quality.js").read_text(encoding="utf-8")
    for needle in ("vignette: 0.42", "grain: 0.028", "chroma: 0.0022", "vignette: 0.32", "grain: 0.016"):
        assert needle in quality, needle


def test_low_floor_keeps_all_optional_effects_off():
    js = (SRC / "arena3d.js").read_text(encoding="utf-8")
    assert "if (composer && qualityProfile.composer !== false && qualityLevel !== 'low') composer.render()" in js
    assert "setArenaTextureLevel(qualityLevel)" in js
    quality = (SRC / "arena3d-quality.js").read_text(encoding="utf-8")
    assert "skyline: false" in quality
    assert "composer: false" in quality

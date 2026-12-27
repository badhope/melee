"""「环穹擂台」3D 赛场契约：环境外壳、选手舱、交锋特效与镜头交互。

真实 WebGL 渲染由 Chromium 实测覆盖；这里锁住最容易在后续改动里丢掉的
结构：环穹外壳是否仍创建并随渲染循环更新、Coup 专用座位是否用新选手舱并
注册世界锚点、点击列表/3D 座位是否仍能切到反打镜头、以及镜头补间是否
真正在渲染循环里推进（而不是靠独立的 rAF 在后台标签页失魂）。
"""

from __future__ import annotations

from pathlib import Path

WEB = Path(__file__).resolve().parents[3] / "apps" / "web"
SRC = WEB / "src"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_halo_arena_module_is_self_contained_and_has_all_layers():
    src = read(SRC / "arena3d-arena.js")
    assert "export function createHaloArena" in src
    assert "from 'three'" in src
    assert "https://" not in src and "http://" not in src
    for feature in (
        "HALO_RADIUS",
        "ARENA_RADIUS",
        "dustCount",
        "terrace",
        "haloBrass",
        "haloStrips",
        "activeArc",
        "winRing",
        "thoughtCurve",
        "QuadraticBezierCurve3",
        "TubeGeometry",
        "duelDisc",
        "setScene",
        "update(now)",
        "dispose()",
        "ARENA_METRICS",
    ):
        assert feature in src, f"arena3d-arena 缺少 {feature}"


def test_arena3d_wires_halo_shell_fx_and_in_loop_camera_tween():
    js = read(SRC / "arena3d.js")
    assert "import { createHaloArena } from './arena3d-arena.js'" in js
    assert "createArenaPod" in js
    assert "arenaShell = createHaloArena({ css, quality: qualityLevel, textures: arenaTexturePack })" in js
    assert "mountArenaShell()" in js
    assert "arenaShell?.update(now)" in js
    assert "stepCameraTween(dt)" in js
    assert "stepCameraTween" in js and "cameraTween = {" in js
    # 2.3 起镜头切换走欠阻尼弹簧进度，仍在渲染循环内推进。
    assert "posSpring: createSpring({ value: 0, target: 1, stiffness: 120, damping: 21 })" in js
    assert "targetSpring: createSpring({ value: 0, target: 1, stiffness: 120, damping: 21 })" in js
    assert "stepSpring(cameraTween.posSpring, 1, dt)" in js
    assert "springSettled(cameraTween.posSpring" in js
    assert "requestAnimationFrame(animate)" not in js
    # Coup 专用桌台注册座位世界锚点，供追光/思考流/座位聚焦使用。
    assert "registerSeat: (index, world) => seatAnchors.set(index, world.clone())" in js
    assert "teamForSeat" in js and "seatPlayerMap" in js and "playerSeatMap" in js
    assert "arenaShell.setScene({" in js
    assert "anchors: seatAnchors" in js
    # 反打镜头与 3D 座位点击。
    assert "反打机位" in js and "pointerup" in js
    assert "if (name === 'close' && focusedSeatIndex !== null)" in js
    assert "window.__arena3dDebug" in js and "get camera()" in js


def test_models_export_sculptural_arena_pod_and_coup_uses_it():
    src = read(SRC / "arena3d-models.js")
    assert "export function createArenaPod({" in src
    for feature in ("monolithTexture", "podGlowTexture", "身份石碑", "心智球", "monolith", "glow.scale.set(1.45"):
        assert feature in src, f"createArenaPod 缺少 {feature}"
    coup = src.split("function buildCoup", 1)[1].split("export function createArenaPod", 1)[0]
    assert "createArenaPod({" in coup
    assert "registerSeat" in coup and "applyAxisAngle" in coup
    assert "5.95" in coup  # 新座位半径：退到中央对局桌外圈
    assert "innerInlay" in coup and "coinSpots" in coup  # 桌面嵌线与金币
    assert "ctx?.registerSeat" not in coup  # 曾经因 ctx 未定义让直播页面报错
    assert "seatRing(" not in coup.split("const cardGeo", 1)[0]


def test_arena_css_has_brass_tokens_and_glass_atmosphere():
    css = read(SRC / "arena3d.css")
    assert "--a3-brass:" in css and "--a3-brass-hi:" in css
    assert "radial-gradient(ellipse at 50% 16%" in css
    assert ".a3-panel" in css and ".a3-cam" in css


def test_seat_focus_hint_is_bilingual():
    i18n = read(SRC / "i18n.js")
    assert "'arena3d.orbitHint': 'Drag to orbit · scroll to zoom · click a seat to focus'" in i18n
    assert "'arena3d.orbitHint': '拖动环绕 · 滚轮缩放 · 点击座位聚焦'" in i18n


def test_coup_table_is_furnished_with_cards_chips_and_animated_holo_cards():
    models = read(SRC / "arena3d-models.js")
    js = read(SRC / "arena3d.js")
    # 桌面牌具材质与贴图：牌背 / 身份牌面 / 全息牌，全部由令牌生成。
    for sig in ("function coupCardBackTexture(css)", "function coupRoleCardTexture(role, color, css)", "function coupHoloCardTexture(css)"):
        assert sig in models
    assert "CARD_BACK_TEX" in models and "ROLE_CARD_TEX" in models and "HOLO_CARD_TEX" in models
    coup = models.split("function buildCoup", 1)[1].split("export function createArenaPod", 1)[0]
    for needle in (
        "BoxGeometry(0.7, 0.04, 0.98)",          # 更大的身份牌
        "towardX * 2.42",                         # 靠近桌面中心
        "CylinderGeometry(0.125, 0.125, 0.046",   # 更大的金币堆
        "PlaneGeometry(0.62, 0.86)",              # 悬浮全息牌
        "InstancedMesh(holoGeo, holoMat, holoCount)",
        "const holoCount = 9",
        "deckTurns",
        "discardMat",
        "userData.spin = { speed: 0.24, bob: 0.05",
    ):
        assert needle in coup, f"buildCoup 缺少 {needle}"
    # 全息牌环在渲染循环里旋转/浮动，不新增独立 rAF。
    assert "specialSpinners" in js
    assert "specialGroup.traverse((child) => {" in js and "child.userData?.spin" in js
    assert "item.node.rotation.y = item.baseRot + seconds * (item.speed || 0)" in js
    # 隐藏信息边界仍在：未翻开的牌只用牌背，不用角色色卡面。
    assert "const material = card.revealed ? (cardMats[card.role] || hiddenMat) : hiddenMat" in coup

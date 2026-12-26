"""Matchday Editorial 界面契约：默认亮色编辑版 + 可交互 3D 舞台。

这些测试不替代浏览器审计，但锁住最容易被后续改动弄丢的结构：
首页 3D 舞台是否仍挂载、观战页 3D 视窗能否切换、3D 赛场是否保留
快捷键 / 沉浸 HUD / 玩家座位点击，以及轻量舞台的性能护栏。
"""

from __future__ import annotations

from pathlib import Path

WEB = Path(__file__).resolve().parents[3] / "apps" / "web"
SRC = WEB / "src"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_home_hero_3d_stage_is_wired_and_keeps_data_hooks():
    html = read(WEB / "index.html")
    js = read(SRC / "home.js")
    assert 'id="homeStage3d"' in html and 'id="posterStage"' in html
    for hook in ('id="kpis"', 'id="liveStrip"', 'id="archive"', 'id="games"', 'id="quickModal"'):
        assert hook in html, f"首页改版丢了动态入口 {hook}"
    assert "mountMiniStage(el('homeStage3d'" in js
    assert "heroStage.setState({ players: players || [], activeIndex })" in js


def test_mini_stage_has_interaction_and_performance_guards():
    src = read(SRC / "mini-stage.js")
    # 零外部依赖的 Three core 相对导入，不走 CDN（CSP 也不允许）。
    assert "../vendor/three/three.module.js" in src
    assert "https://" not in src
    for feature in (
        "IntersectionObserver",
        "visibilitychange",
        "prefers-reduced-motion",
        "ResizeObserver",
        "mini-stage-fallback",
        "dispose()",
        "maxDpr",
        "Math.min(window.devicePixelRatio || 1",
        "addEventListener('pointerdown'",
        "addEventListener('wheel'",
        "addEventListener('keydown'",
        "stats()",
    ):
        assert feature in src, f"mini-stage 缺少 {feature}"
    # DPR 必须封顶，否则 3x 手机上全屏 3D 会把 GPU 吃干。
    assert "options.maxDpr || (coarse ? 1.25 : 1.5)" in src


def test_watch_page_has_3d_pane_toggle_and_state_sync():
    html = read(WEB / "watch.html")
    render = read(SRC / "watch" / "render.js")
    main = read(SRC / "main.js")
    css = read(SRC / "watch.css")
    assert 'id="btnPane3d"' in html and 'id="btnPane2d"' in html
    assert 'id="stage3dPane"' in html and 'id="watchStage3d"' in html
    assert "melee:watch-state" in render and "melee:watch-state" in main
    assert "mountMiniStage" in main
    assert "stage3dPane" in css and "show3d" in css


def test_arena3d_keeps_hud_shortcuts_and_seat_focus():
    html = read(WEB / "arena3d.html")
    js = read(SRC / "arena3d.js")
    css = read(SRC / "arena3d.css")
    for element_id in ("a3HudToggle", "a3InfoToggle", "a3Players"):
        assert f'id="{element_id}"' in html
    assert 'class="a3-panel a3-left"' in html
    for fn in ("setupArenaExtras", "renderPlayerList", "focusSeat", "toggleZen", "togglePanel"):
        assert fn in js
    for cls in ("a3-zen", "a3-panel-open"):
        assert cls in css and cls in js
    # 1-5 切镜头、h 沉浸、p 档案、f 全屏、Esc 清理。
    assert "key === 'h'" in js and "key === 'p'" in js and "key === 'escape'" in js
    assert "arena3d.zen" in read(SRC / "i18n.js")


def test_editorial_pages_use_theme_tokens_not_page_local_systems():
    for name in ("season.html", "recap.html", "director.html", "admin.html"):
        text = read(WEB / name)
        assert "src/theme.css" in text
        assert "var(--serif)" in text, f"{name} 没有使用 editorial 衬线标题"
    assert 'class="season-kicker"' in read(WEB / "season.html")
    assert 'class="season-kicker"' in read(WEB / "admin.html")

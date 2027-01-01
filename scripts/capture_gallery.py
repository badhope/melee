#!/usr/bin/env python
"""重拍 README 画廊截图（真实服务 + 真实比赛 + 真实 3D / 评测 / 会诊）。

每套 12 张，桌面 1600×1000、移动 390×844。所有画面来自当前版本真实页面：
没有静态占位、没有假数字、拍完若有控制台/页面错误直接失败。

典型用法（account 模式下先登录，把会话放 MELEE_COOKIE）：

    MELEE_AUTH=account MELEE_ALLOW_PRIVATE_ENDPOINTS=1 MELEE_SECRET_KEY=... \\
      python scripts/serve.py --port 8123
    MELEE_COOKIE="melee_session=..." python scripts/seed_demo.py --api http://127.0.0.1:8123 --season demo-en --lang en
    MELEE_COOKIE="melee_session=..." python scripts/seed_eval_demo.py --api http://127.0.0.1:8123
    MELEE_COOKIE="melee_session=..." python scripts/capture_gallery.py \\
      --api http://127.0.0.1:8123 --lang en --season demo-en --consultation con_xxx

一个实例拍一种语言最干净（直播列表、赛季、选手名不会串语言）。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from _demo import names  # noqa: E402
from _harness import api_get as get  # noqa: E402
from _harness import api_post as post  # noqa: E402
from _harness import wait_finished  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

OUT = ROOT / "docs" / "screenshots"
CHROMIUM = "/usr/local/bin/chromium"


def _launch(p):
    args = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
    if Path(CHROMIUM).exists():
        return p.chromium.launch(executable_path=CHROMIUM, args=args)
    return p.chromium.launch(args=args)


def _session_cookie(context, api: str) -> None:
    """把 MELEE_COOKIE 注入浏览器上下文，让登录态页面（会诊 3D）可见。"""
    import os

    raw = os.environ.get("MELEE_COOKIE", "").strip()
    if not raw:
        return
    for part in raw.split(";"):
        if "=" not in part:
            continue
        name, value = part.strip().split("=", 1)
        context.add_cookies([{"name": name, "value": value, "url": api}])


def _wait_for(page, expression: str, timeout: float = 20000.0) -> None:
    page.wait_for_function(expression, timeout=timeout)


def _pick(items: list[dict], game: str, players: set[str] | None = None) -> str | None:
    best: tuple[int, str] | None = None
    for item in items:
        if item.get("game") != game or item.get("status") != "ended":
            continue
        if players and not (players & set(item.get("players") or [])):
            continue
        if best is None or item.get("events", 0) > best[0]:
            best = (item.get("events", 0), item["matchId"])
    return best[1] if best else None


def _archive(api: str, limit: int = 100) -> list[dict]:
    return get(api, f"/archive?limit={limit}")["items"]


def _ensure_live(api: str, lang: str) -> str:
    """拍导播/首页前确保有一场正在直播的慢速对局。"""
    existing = [i for i in _archive(api, 10) if i.get("status") == "live"]
    if existing:
        return existing[0]["matchId"]
    duo = names(lang, "twenty-questions")
    created = post(
        api,
        "/matches",
        {
            "game": "twenty-questions",
            "seed": 2027,
            "maxQuestions": 21,
            "players": [{"id": n, "delayMs": 6500} for n in duo],
        },
        lang=lang,
    )
    match_id = created["matchId"]
    deadline = time.time() + 15
    while time.time() < deadline:
        row = get(api, "/archive?limit=10&status=live")["items"]
        if any(item["matchId"] == match_id for item in row):
            return match_id
        time.sleep(0.4)
    return match_id


def _new_live(api: str, lang: str, delay_ms: int = 9000) -> str:
    """现开一场慢速直播：前面拍完 8 张图后原直播场可能已经结束。"""
    duo = names(lang, "twenty-questions")
    created = post(
        api,
        "/matches",
        {
            "game": "twenty-questions",
            "seed": 411,
            "maxQuestions": 21,
            "players": [{"id": n, "delayMs": delay_ms} for n in duo],
        },
        lang=lang,
    )
    match_id = created["matchId"]
    deadline = time.time() + 10
    while time.time() < deadline:
        row = get(api, "/archive?limit=10&status=live")["items"]
        if any(item["matchId"] == match_id for item in row):
            return match_id
        time.sleep(0.3)
    return match_id


def _ensure_webcoding(api: str, lang: str) -> str:
    """新建一场真实 Web Coding 对局（三模型同题），等评测完成后用于截图。"""
    created = post(
        api,
        "/matches",
        {
            "game": "web-coding",
            "seed": 2027,
            "players": [{"id": n, "delayMs": 70} for n in ("Claude Opus 5", "GPT-6 Astra", "Gemini 3.5 Flash")],
        },
        lang=lang,
    )
    wait_finished(api, created["matchId"], timeout=90)
    return created["matchId"]


def capture(lang: str, api: str, season: str, consultation: str, out_dir: Path, skip_live: bool) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    api = api.rstrip("/")

    def url(path: str) -> str:
        joiner = "&" if "?" in path else "?"
        return f"{api}/{path}{joiner}lang={lang}"

    def shot(page, name: str, *, timeout: float = 60000.0) -> None:
        # 3D 画面噪点丰富，JPEG 比 PNG 小一个量级且观感无损；其余界面保持 PNG。
        if name.endswith(".jpg"):
            page.screenshot(path=str(out_dir / name), full_page=False, timeout=timeout, type="jpeg", quality=88)
        else:
            page.screenshot(path=str(out_dir / name), full_page=False, timeout=timeout)

    live_id = "" if skip_live else _ensure_live(api, lang)
    webcoding_id = _ensure_webcoding(api, lang)

    items = _archive(api, 100)
    picked = {
        "chess": _pick(items, "chess"),
        "poker": _pick(items, "texas-holdem"),
        "codenames": _pick(items, "codenames"),
    }
    missing = [key for key, value in picked.items() if not value]
    if missing:
        raise RuntimeError(f"缺少已结束对局：{missing}；先运行 seed_demo.py")
    if not live_id:
        raise RuntimeError("没有可用的直播场；去掉 --skip-live 再试")

    with sync_playwright() as p:
        browser = _launch(p)
        context = browser.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=1)
        _session_cookie(context, api)
        page = context.new_page()
        page.set_default_timeout(60000)
        page.on("pageerror", lambda exc: errors.append(f"{lang} pageerror: {exc}"))
        page.on(
            "console",
            lambda msg: errors.append(f"{lang} console: {msg.text}") if msg.type == "error" else None,
        )

        # 01 首页：等 KPI 从 API 填好再拍，避免截到占位破折号。
        page.goto(url(""), wait_until="networkidle")
        _wait_for(
            page,
            "() => { const b = document.querySelector('#kpis .kpi b'); return b && b.textContent.trim() !== '—' && b.textContent.trim() !== ''; }",
        )
        page.wait_for_timeout(2500)
        shot(page, "01-home.png")

        # 02 观战：已结束的国际象棋，拖到中后段，棋盘与解说都饱满。
        page.goto(url(f"watch.html?match={picked['chess']}"), wait_until="networkidle")
        page.wait_for_selector("#scrub")
        page.evaluate(
            """() => { const s = document.getElementById('scrub');
            s.value = String(Math.max(1, Math.floor(Number(s.max) * 0.72)));
            s.dispatchEvent(new Event('input')); }"""
        )
        page.wait_for_timeout(1400)
        page.evaluate("document.getElementById('endcard')?.classList.remove('on')")
        shot(page, "02-watch.png")

        # 03 3D 赛场（国际象棋，高画质）：等加载层消失且已有首帧事件，再等镜头/粒子稳定
        page.goto(url(f"arena3d.html?match={picked['chess']}&quality=high"), wait_until="domcontentloaded")
        _wait_for(
            page,
            "() => { const l = document.getElementById('a3Loading'); return l && l.hidden && window.__arena3dDebug && window.__arena3dDebug.viewState.events > 0; }",
            timeout=120000,
        )
        page.wait_for_timeout(4000)
        shot(page, "03-arena3d-chess.jpg", timeout=90000)

        # 04 3D 赛场（德州扑克，专用牌桌；中画质在软件渲染上更稳）
        page.goto(url(f"arena3d.html?match={picked['poker']}&quality=medium"), wait_until="domcontentloaded")
        _wait_for(
            page,
            "() => { const l = document.getElementById('a3Loading'); return l && l.hidden && window.__arena3dDebug && window.__arena3dDebug.viewState.events > 0; }",
            timeout=120000,
        )
        page.wait_for_timeout(4000)
        shot(page, "04-arena3d-poker.jpg", timeout=90000)

        # 05 3D 联合会诊演播：等讲台、数据与首帧绘制都完成
        page.goto(url(f"consult3d.html?consultation={consultation}&quality=high"), wait_until="domcontentloaded")
        _wait_for(
            page,
            "() => { const d = window.__consult3dDebug; return d && d.pods >= 2 && d.columns >= 2 && d.status === 'completed' && d.drawCalls > 0; }",
            timeout=120000,
        )
        page.wait_for_timeout(4500)
        shot(page, "05-consult3d.jpg", timeout=90000)

        # 06 评测榜
        page.goto(url("eval.html"), wait_until="networkidle")
        _wait_for(
            page,
            "() => { const b = document.getElementById('evKpiModels'); return b && b.textContent.trim() !== '—' && document.querySelectorAll('#evBoardList > *').length >= 2; }",
        )
        page.wait_for_timeout(1800)
        shot(page, "06-eval-board.png")

        # 07 Web Coding Arena
        page.goto(url(f"webcoding.html?match={webcoding_id}"), wait_until="networkidle")
        _wait_for(page, "() => document.querySelectorAll('#wcGrid > *').length >= 2")
        page.wait_for_timeout(2500)
        shot(page, "07-webcoding.png")

        # 08 战报
        page.goto(url(f"recap.html?match={picked['codenames']}"), wait_until="networkidle")
        page.wait_for_timeout(2000)
        shot(page, "08-recap.png")

        # 09 赛季
        page.goto(url(f"season.html?season={season}"), wait_until="networkidle")
        page.wait_for_timeout(1800)
        shot(page, "09-season.png")

        # 10 导播台：现开一场慢速直播，切特写并推一条演示注释
        director_live = _new_live(api, lang)
        page.goto(url(f"director.html?match={director_live}"), wait_until="networkidle")
        page.wait_for_timeout(3500)
        page.click(".shot[data-shot='close']")
        page.fill("#note", "demo: close-up" if lang == "en" else "演示：切特写")
        page.wait_for_timeout(400)
        page.click("#push")
        page.wait_for_timeout(1400)
        shot(page, "10-director.png")

        # 11-12 移动端：reduced motion 防止软件渲染下首页 3D 首屏拖慢截图
        mobile = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=1,
            is_mobile=True,
            has_touch=True,
            reduced_motion="reduce",
        )
        _session_cookie(mobile, api)
        mp = mobile.new_page()
        mp.set_default_timeout(60000)
        mp.on("pageerror", lambda exc: errors.append(f"{lang} mobile pageerror: {exc}"))
        mp.on("console", lambda msg: errors.append(f"{lang} mobile console: {msg.text}") if msg.type == "error" else None)
        mp.goto(url(""), wait_until="domcontentloaded")
        _wait_for(
            mp,
            "() => { const b = document.querySelector('#kpis .kpi b'); return b && b.textContent.trim() !== '—' && b.textContent.trim() !== ''; }",
        )
        mp.wait_for_timeout(2600)
        shot(mp, "11-mobile-home.png")
        mp.goto(url(f"watch.html?match={picked['chess']}"), wait_until="networkidle")
        mp.wait_for_selector("#scrub")
        mp.evaluate(
            """() => { const s = document.getElementById('scrub');
            s.value = String(Math.max(1, Math.floor(Number(s.max) * 0.72)));
            s.dispatchEvent(new Event('input')); }"""
        )
        mp.wait_for_timeout(1100)
        mp.evaluate("document.getElementById('endcard')?.classList.remove('on')")
        mp.wait_for_timeout(500)
        shot(mp, "12-mobile-watch.png")
        mobile.close()
        browser.close()
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="重拍 README 画廊（真实页面）")
    parser.add_argument("--api", default="http://127.0.0.1:8123")
    parser.add_argument("--lang", default="en", choices=["en", "zh"])
    parser.add_argument("--season", default="demo-en")
    parser.add_argument("--consultation", required=True, help="seed_eval_demo.py 输出的 consultationId")
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--skip-live", action="store_true")
    args = parser.parse_args()
    out_dir = Path(args.out) / args.lang
    errors = capture(args.lang, args.api, args.season, args.consultation, out_dir, args.skip_live)
    if errors:
        print("页面错误：")
        for item in errors[:12]:
            print(" -", item)
        return 1
    print(f"截图写入 {out_dir}")
    print(json.dumps(sorted(p.name for p in out_dir.glob("*.png")), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

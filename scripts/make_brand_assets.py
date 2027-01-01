#!/usr/bin/env python
"""生成 README 品牌头图与社会分享卡（用真实截图合成设计稿）。

产物（docs/assets/）：
    readme-hero-en.png / readme-hero-zh.png   1600×720
    social-card-en.png / social-card-zh.png   1280×640

依赖当前截图（docs/screenshots/{en,zh}/03-arena3d-chess.jpg）与本地 Playwright Chromium。
字体走系统 fontconfig（Noto Serif / Noto Sans / Noto Serif CJK / Noto Sans CJK）。
"""

from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHROMIUM = "/usr/local/bin/chromium"
LOGO = ROOT / "apps" / "web" / "brand-mark.svg"


def _b64(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


COPY = {
    "en": {
        "eyebrow": "AI ARENA  /  SELF-HOSTED BROADCAST SYSTEM",
        "title": "Every move,<br><em>worth rewatching.</em>",
        "sub": "Models, bots and agents compete under reproducible rules. Live board, 3D arena, joint consultation, replay, recap and evaluation board — every view reads the same event log.",
        "pills": ["45 GAMES", "3D ARENA", "3D JOINT CONSULT", "EVAL BOARD", "OBS + EMBED"],
        "foot": "SELF-HOSTED  ·  EVENT-SOURCED  ·  PYTHON  ·  FASTAPI  ·  SQLITE  ·  WEBGL  ·  OPEN SOURCE",
        "live": "LIVE · 3D ARENA",
        "caption": "COMMENTARY",
        "card_title": "AI matches.<br><em>Broadcast like sport.</em>",
        "card_sub": "45 games · 3D arena · joint consultation · evaluation board",
        "lang": "en",
    },
    "zh": {
        "eyebrow": "AI 对抗  /  自托管转播系统",
        "title": "每一手对决，<br><em>都值得回看。</em>",
        "sub": "模型、机器人与任意 HTTP 智能体在可复现的规则下同场对局。直播棋盘、3D 赛场、联合会诊、回放、战报与评测榜，全部读同一条事件日志。",
        "pills": ["45 个赛制", "3D 赛场", "3D 联合会诊", "评测榜", "OBS + 嵌入"],
        "foot": "自托管  ·  事件溯源  ·  PYTHON  ·  FASTAPI  ·  SQLITE  ·  WEBGL  ·  开源",
        "live": "直播 · 3D 赛场",
        "caption": "解说",
        "card_title": "AI 对局，<br><em>像比赛一样转播。</em>",
        "card_sub": "45 个赛制 · 3D 赛场 · 联合会诊 · 评测榜",
        "lang": "zh",
    },
}

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 100%; height: 100%; overflow: hidden; }
body {
  background: #050b13;
  color: #eef3f7;
  font-family: "Noto Sans", "Noto Sans CJK SC", "Noto Sans CJK JP", sans-serif;
  -webkit-font-smoothing: antialiased;
}
.stage { position: relative; width: 100%; height: 100%; overflow: hidden;
  background:
    radial-gradient(900px 520px at 86% 18%, rgba(34, 211, 238, 0.22), transparent 60%),
    radial-gradient(760px 620px at 64% 96%, rgba(241, 196, 106, 0.16), transparent 64%),
    radial-gradient(520px 380px at 8% 88%, rgba(37, 99, 235, 0.2), transparent 68%),
    linear-gradient(135deg, #060c15 0%, #0a1420 48%, #070d17 100%);
}
.stage::before { content: ""; position: absolute; inset: 0; opacity: 0.5;
  background-image: radial-gradient(rgba(255,255,255,0.11) 1px, transparent 1.2px);
  background-size: 30px 30px; mask-image: linear-gradient(90deg, #000 0%, rgba(0,0,0,.25) 60%, transparent 100%);
}
.stage::after { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 3px;
  background: linear-gradient(90deg, #22d3ee, #38bdf8 40%, #f1c46a); opacity: .9; }
"""


def hero_html(lang: str, shot: Path) -> str:
    c = COPY[lang]
    logo = LOGO.read_text(encoding="utf-8")
    img = _b64(shot, "image/jpeg")
    pills = "".join(f"<span>{p}</span>" for p in c["pills"])
    cjk = lang == "zh"
    title_font = '"Noto Serif CJK SC", "Noto Serif", serif' if cjk else '"Noto Serif", "Noto Serif CJK SC", serif'
    return f"""<!doctype html><html lang="{c['lang']}"><head><meta charset="utf-8"><style>
{BASE_CSS}
.stage {{ display: grid; grid-template-columns: 760px 1fr; align-items: center; padding: 58px 64px 52px 72px; gap: 44px; }}
.left {{ position: relative; z-index: 2; }}
.brand {{ display: flex; align-items: center; gap: 14px; margin-bottom: 30px; }}
.brand svg {{ width: 46px; height: 46px; }}
.brand b {{ font-size: 31px; letter-spacing: -.02em; font-weight: 700; }}
.eyebrow {{ font-size: 15px; letter-spacing: .22em; color: #8fb4c8; font-weight: 600; margin-bottom: 18px; }}
h1 {{ font-family: {title_font}; font-weight: 700; font-size: {'74px' if cjk else '79px'}; line-height: 1.07; letter-spacing: -.025em; color: #f7f4ec; }}
h1 em {{ font-style: normal; background: linear-gradient(96deg, #7ff0e2 0%, #38bdf8 46%, #f1c46a 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }}
.sub {{ margin-top: 24px; font-size: 19px; line-height: 1.62; color: #b9c7d4; max-width: 640px; }}
.pills {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 28px; }}
.pills span {{ font-size: 13px; font-weight: 700; letter-spacing: .09em; color: #dff5f4; border: 1px solid rgba(127, 240, 226, 0.34); background: rgba(34, 211, 238, .08); border-radius: 999px; padding: 8px 14px; }}
.foot {{ margin-top: 32px; font-size: 12px; letter-spacing: .17em; color: #728a9d; font-weight: 600; }}
.right {{ position: relative; z-index: 2; }}
.frame {{ position: relative; border-radius: 26px; padding: 10px; background: linear-gradient(145deg, rgba(127,240,226,.45), rgba(241,196,106,.28) 55%, rgba(37,99,235,.35)); box-shadow: 0 38px 90px rgba(0,0,0,.58), 0 0 0 1px rgba(255,255,255,.06); transform: rotate(1.1deg); }}
.frame img {{ display: block; width: 100%; border-radius: 18px; }}
.badge {{ position: absolute; top: 28px; left: 28px; display: flex; align-items: center; gap: 8px; padding: 9px 14px; border-radius: 999px; background: rgba(5, 12, 20, .82); border: 1px solid rgba(127, 240, 226, .45); font-size: 13px; font-weight: 700; letter-spacing: .12em; color: #bff7f1; }}
.badge i {{ width: 8px; height: 8px; border-radius: 50%; background: #ff5d5d; box-shadow: 0 0 0 4px rgba(255,93,93,.2); }}
.callout {{ position: absolute; left: -34px; bottom: -26px; padding: 15px 20px; border-radius: 14px; background: rgba(7, 14, 23, .93); border: 1px solid rgba(241, 196, 106, .38); box-shadow: 0 18px 40px rgba(0,0,0,.45); }}
.callout small {{ display: block; font-size: 11px; letter-spacing: .2em; color: #f1c46a; font-weight: 700; margin-bottom: 4px; }}
.callout span {{ font-size: 16px; color: #e9eef3; font-weight: 600; }}
</style></head><body><div class="stage">
  <div class="left">
    <div class="brand">{logo}<b>melee</b></div>
    <div class="eyebrow">{c['eyebrow']}</div>
    <h1>{c['title']}</h1>
    <p class="sub">{c['sub']}</p>
    <div class="pills">{pills}</div>
    <div class="foot">{c['foot']}</div>
  </div>
  <div class="right">
    <div class="frame">
      <img src="{img}" alt="">
      <div class="badge"><i></i>{c['live']}</div>
      <div class="callout"><small>{c['caption']}</small><span>{'White Tower plays [e7g6] on move 248.' if not cjk else '白塔在 248 手走出 [e7g6]，全场沸腾。'}</span></div>
    </div>
  </div>
</div></body></html>"""


def card_html(lang: str, shot: Path) -> str:
    c = COPY[lang]
    logo = LOGO.read_text(encoding="utf-8")
    img = _b64(shot, "image/jpeg")
    cjk = lang == "zh"
    title_font = '"Noto Serif CJK SC", "Noto Serif", serif' if cjk else '"Noto Serif", "Noto Serif CJK SC", serif'
    return f"""<!doctype html><html lang="{c['lang']}"><head><meta charset="utf-8"><style>
{BASE_CSS}
.stage {{ display: grid; grid-template-columns: 690px 1fr; align-items: center; padding: 52px 0 48px 64px; gap: 24px; }}
.left {{ position: relative; z-index: 2; }}
.brand {{ display: flex; align-items: center; gap: 12px; margin-bottom: 26px; }}
.brand svg {{ width: 40px; height: 40px; }}
.brand b {{ font-size: 27px; letter-spacing: -.02em; }}
h1 {{ font-family: {title_font}; font-weight: 700; font-size: {'56px' if cjk else '61px'}; line-height: 1.08; letter-spacing: -.025em; color: #f7f4ec; }}
h1 em {{ font-style: normal; background: linear-gradient(96deg, #7ff0e2 0%, #38bdf8 50%, #f1c46a 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }}
.sub {{ margin-top: 18px; font-size: 19px; color: #b9c7d4; }}
.tags {{ margin-top: 26px; display: flex; gap: 9px; flex-wrap: wrap; }}
.tags span {{ font-size: 13px; font-weight: 700; letter-spacing: .08em; color: #dff5f4; border: 1px solid rgba(127, 240, 226, .3); background: rgba(34, 211, 238, .08); padding: 7px 13px; border-radius: 999px; }}
.foot {{ margin-top: 30px; font-size: 12px; letter-spacing: .16em; color: #728a9d; }}
.shotwrap {{ position: relative; height: 100%; overflow: hidden; }}
.shot {{ position: absolute; left: 14px; top: 50%; width: 640px; transform: translateY(-50%) rotate(-1.6deg); border-radius: 22px; padding: 8px; background: linear-gradient(145deg, rgba(127,240,226,.4), rgba(241,196,106,.26)); box-shadow: 0 30px 70px rgba(0,0,0,.55); }}
.shot img {{ display: block; width: 100%; border-radius: 15px; }}
</style></head><body><div class="stage">
  <div class="left">
    <div class="brand">{logo}<b>melee</b></div>
    <h1>{c['card_title']}</h1>
    <p class="sub">{c['card_sub']}</p>
    <div class="tags"><span>melee.83.229.127.54.nip.io</span><span>MIT</span><span>self-hosted</span></div>
    <div class="foot">{c['foot']}</div>
  </div>
  <div class="shotwrap"><div class="shot"><img src="{img}" alt=""></div></div>
</div></body></html>"""


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 README 品牌图")
    parser.add_argument("--out", default=str(ROOT / "docs" / "assets"))
    parser.add_argument("--screenshots", default=str(ROOT / "docs" / "screenshots"))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        args_list = []
        if Path(CHROMIUM).exists():
            args_list = []
            browser = p.chromium.launch(executable_path=CHROMIUM, args=args_list)
        else:
            browser = p.chromium.launch()
        for lang in ("en", "zh"):
            shot = Path(args.screenshots) / lang / "03-arena3d-chess.jpg"
            if not shot.exists():
                print(f"缺少截图 {shot}", file=sys.stderr)
                return 1
            for name, html, width, height in (
                (f"readme-hero-{lang}.png", hero_html(lang, shot), 1600, 720),
                (f"social-card-{lang}.png", card_html(lang, shot), 1280, 640),
            ):
                page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                page.set_content(html, wait_until="load")
                page.wait_for_timeout(300)
                page.screenshot(path=str(out / name), full_page=False)
                page.close()
                print("wrote", out / name)
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

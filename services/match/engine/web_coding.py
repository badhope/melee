"""Web Coding Arena: the same prompt, different models, one live 3D studio.

Each player submits a single self-contained HTML document. The server never
executes submitted markup; previews render inside sandboxed iframes on the
client. Judging is deterministic and derived only from the submitted text so a
replay produces the same scorecard every time.
"""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from .base import AppliedEffect, Game, Move, MoveResult
from .web_a11y import audit_accessibility, audit_summary

PROMPTS: list[dict[str, Any]] = [
    {
        "id": "coffee-landing",
        "title": {"zh": "独立咖啡店首页", "en": "Independent Coffee Shop Landing Page"},
        "brief": {
            "zh": "为「晨雾咖啡」做一个有记忆点的单页首页：品牌主视觉、当季菜单、门店信息与到店按钮，移动端也要好看。",
            "en": "Design a memorable single-page landing page for 'Morning Mist Coffee': hero, seasonal menu, store info and visit CTA; it must look great on mobile too.",
        },
        "requirements": {
            "zh": ["品牌名与一句主张", "至少 3 个菜单条目与价格", "到店/联系行动按钮", "响应式与清晰的视觉层级"],
            "en": ["Brand name and tagline", "At least 3 menu items with prices", "Visit/contact CTA", "Responsive layout and clear hierarchy"],
        },
        "keywords": ["晨雾", "咖啡", "menu", "菜单", "address", "地址", "button", "hero", "Morning"],
    },
    {
        "id": "focus-todo",
        "title": {"zh": "极简专注待办", "en": "Minimal Focus Todo Board"},
        "brief": {
            "zh": "做一个真正能用的专注待办板：添加任务、勾选完成、筛选全部/未完成、统计进度，并支持浅色/深色切换。",
            "en": "Build a genuinely usable focus todo board: add tasks, mark done, filter all/active, show progress, and support light/dark theme switching.",
        },
        "requirements": {
            "zh": ["添加与删除任务", "完成勾选与进度", "全部/未完成筛选", "浅色/深色主题切换", "键盘可用"],
            "en": ["Add and remove tasks", "Toggle done and show progress", "All/active filter", "Light/dark theme switch", "Keyboard accessible"],
        },
        "keywords": ["todo", "待办", "task", "任务", "filter", "筛选", "progress", "进度", "theme", "输入"],
    },
    {
        "id": "portfolio",
        "title": {"zh": "创意开发者作品集", "en": "Creative Developer Portfolio"},
        "brief": {
            "zh": "为一位创意开发者做作品集单页：个人介绍、3 个带标签的项目卡片、技能列表、联系入口，气质要大胆、不像模板。",
            "en": "Create a bold portfolio page for a creative developer: intro, three tagged project cards, skills list and contact entry — it must not look like a template.",
        },
        "requirements": {
            "zh": ["个人介绍与角色定位", "3 个项目卡片", "技能或工具列表", "联系入口", "独特但可读的视觉风格"],
            "en": ["Intro and role", "Three project cards", "Skills/tools list", "Contact entry", "Distinctive yet readable visual style"],
        },
        "keywords": ["project", "项目", "skill", "技能", "contact", "联系", "portfolio", "作品", "design", "设计"],
    },
]

PLAYER_RANGE = (2, 4)


def prompt_for(seed: int, lang: str = "zh") -> dict[str, Any]:
    base = PROMPTS[abs(int(seed)) % len(PROMPTS)]
    language = "en" if lang == "en" else "zh"
    return {
        "id": base["id"],
        "title": base["title"][language],
        "brief": base["brief"][language],
        "requirements": base["requirements"][language],
        "keywords": base["keywords"],
        "lang": language,
    }


def _title_of(html: str, fallback: str) -> str:
    """用 BeautifulSoup 解析标题，实体解码与嵌套标签都交给成熟 HTML 解析器。"""
    soup = BeautifulSoup(html, "html.parser")
    node = soup.find("title")
    if node is None or not node.get_text(strip=True):
        node = soup.find("h1")
    text = " ".join(node.get_text(" ", strip=True).split()) if node is not None else ""
    return (text or fallback)[:80]


def _grade(total: int) -> str:
    return "S" if total >= 34 else "A" if total >= 28 else "B" if total >= 22 else "C"


def evaluate_submission(html: str, prompt: dict[str, Any], *, a11y_mode: str | None = None) -> dict[str, Any]:
    """Score one submission with deterministic heuristics + objective a11y audit.

    Design / interaction / brief stay heuristic and deterministic. Accessibility
    starts from the legacy 0–10 structural heuristic and subtracts impact-weighted
    axe-core rule penalties (critical 2.4 / serious 1.4 / moderate 0.7 / minor 0.3);
    the audit summary records mode, rule IDs, passes and explicit degradation.
    """
    text = html.lower()
    soup = BeautifulSoup(html, "html.parser")
    design = 0
    design += 2 if "<style" in text else 0
    design += 1 if "var(--" in text or "--" in text else 0
    design += 1 if "gradient(" in text else 0
    design += 1 if "@keyframes" in text or "animation" in text else 0
    design += 1 if "@media" in text else 0
    design += 1 if len(soup.find_all(class_=True)) >= 4 else 0
    design += 1 if ("box-shadow" in text or "border-radius" in text) else 0
    design += 1 if ("<svg" in text or "backdrop-filter" in text or "grid-template" in text) else 0
    design += 1 if len(soup.find_all("section")) >= 2 else 0
    design = min(10, design)

    interaction = 0
    interaction += 2 if "<script" in text else 0
    interaction += 2 if "addeventlistener" in text else 0
    interaction += 1 if ("queryselector" in text or "getelementbyid" in text) else 0
    interaction += 1 if ("<input" in text or "<textarea" in text) else 0
    interaction += 1 if "<form" in text and "preventdefault" in text else 0
    interaction += 1 if ("localstorage" in text or "classlist" in text or "createlistener" in text or "onclick" in text or "addlistener" in text) else 0
    interaction += 1 if ("settimeout" in text or "requestanimationframe" in text or "toggle" in text or "filter" in text) else 0
    interaction += 1 if ("aria-pressed" in text or "aria-live" in text or "data-theme" in text) else 0
    interaction = min(10, interaction)

    heuristic_a11y = 0
    heuristic_a11y += 2 if "name=\"viewport\"" in text or "name='viewport'" in text else 0
    heuristic_a11y += 1 if "<html" in text and "lang=" in text else 0
    heuristic_a11y += 2 if ("<main" in text and ("<header" in text or "<nav" in text)) else 0
    heuristic_a11y += 1 if ("aria-" in text or 'role="' in text or "alt=" in text) else 0
    heuristic_a11y += 1 if "<label" in text else 0
    heuristic_a11y += 1 if "type=\"button\"" in text or "type='button'" in text or "<button" in text else 0
    heuristic_a11y += 1 if ("focus-visible" in text or ":focus" in text) else 0
    heuristic_a11y += 1 if "<footer" in text or "<address" in text else 0
    heuristic_a11y = min(10, heuristic_a11y)

    audit = audit_accessibility(html, mode=a11y_mode)
    accessibility = max(0, min(10, int(round(heuristic_a11y - float(audit.get("penalty") or 0.0)))))

    keywords = [str(item).lower() for item in prompt.get("keywords") or []]
    hits = sum(1 for word in keywords if word and word in text)
    coverage = hits / max(1, len(keywords))
    brief = int(round(coverage * 6))
    brief += 1 if soup.find("h1") is not None else 0
    brief += 1 if len(html) >= 1200 else 0
    brief += 1 if "@media" in text else 0
    brief += 1 if 2600 <= len(html) <= 28000 else 0
    brief = min(10, brief)

    scores = {"design": design, "interaction": interaction, "accessibility": accessibility, "brief": brief}
    total = sum(scores.values())
    return {
        "scores": scores,
        "heuristics": {"accessibility": heuristic_a11y},
        "accessibilityAudit": audit_summary(audit),
        "fullAudit": audit,
        "total": total,
        "grade": _grade(total),
    }


def score_submission(html: str, prompt: dict[str, Any], *, a11y_mode: str | None = None) -> dict[str, int]:
    """Deterministic 0–10 scores across design, interaction, accessibility and brief fit."""
    return evaluate_submission(html, prompt, a11y_mode=a11y_mode)["scores"]


class WebCoding(Game):
    game_id = "web-coding"
    player_range = PLAYER_RANGE

    def init(self, seed: int, players: list[str], config: dict[str, Any]) -> dict[str, Any]:
        language = str((config or {}).get("lang") or "zh")
        prompt = prompt_for(seed, language)
        order = list(players)
        if order and int(seed) % len(order):
            shift = int(seed) % len(order)
            order = order[shift:] + order[:shift]
        return {
            "seed": int(seed),
            "players": list(players),
            "order": order,
            "lang": language,
            "prompt": prompt,
            "submissions": {},
            "submittedOrder": [],
            "finished": False,
            "winner": None,
            "endReason": "",
        }

    def observe(self, state: dict[str, Any], player: str) -> dict[str, Any]:
        return {
            "you": player,
            "players": list(state["players"]),
            "prompt": state["prompt"],
            "submissions": [
                {
                    "player": pid,
                    "title": state["submissions"][pid]["title"],
                    "bytes": state["submissions"][pid]["bytes"],
                    "scores": state["submissions"][pid]["scores"],
                    "total": state["submissions"][pid]["total"],
                }
                for pid in state.get("submittedOrder") or []
            ],
            "instructions": (
                "Return one action: {\"kind\":\"submit\",\"value\":\"<!DOCTYPE html>...\"} with a complete, "
                "self-contained HTML document (inline CSS/JS, no external network resources, viewport meta, "
                "semantic landmarks, accessible buttons and responsive layout)."
            ),
        }

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        return {
            "prompt": state["prompt"],
            "order": list(state["order"]),
            "submissions": [
                {
                    "player": pid,
                    **state["submissions"][pid],
                }
                for pid in state.get("submittedOrder") or []
            ],
            "submittedCount": len(state.get("submittedOrder") or []),
            "playerCount": len(state["players"]),
            "finished": bool(state["finished"]),
            "winner": state.get("winner"),
            "endReason": state.get("endReason") or "",
        }

    def current_player(self, state: dict[str, Any]) -> str | None:
        if state.get("finished"):
            return None
        for pid in state.get("order") or state["players"]:
            if pid not in state["submissions"]:
                return pid
        return None

    def legal_moves(self, state: dict[str, Any], player: str) -> list[str]:
        return ["submit"] if self.current_player(state) == player else []

    def apply(self, state: dict[str, Any], player: str, move: Move) -> MoveResult:
        if state.get("finished"):
            return MoveResult(legal=False, reason="对局已结束", retryable=False)
        if self.current_player(state) != player:
            return MoveResult(legal=False, reason="还没轮到你提交", retryable=False)
        if move.kind != "submit":
            return MoveResult(legal=False, reason="Web Coding Arena 只接受 submit 动作", retryable=False)
        html = str(move.value or "").strip()
        if len(html) < 200:
            return MoveResult(legal=False, reason="HTML 文档太短（至少 200 字符）", retryable=True)
        if len(html) > 160_000:
            return MoveResult(legal=False, reason="HTML 文档超过 160 KB 上限", retryable=True)
        low = html.lower()
        if "<html" not in low and "<body" not in low:
            return MoveResult(legal=False, reason="需要提交完整的 HTML 文档（包含 html/body）", retryable=True)
        prompt = state["prompt"]
        evaluated = evaluate_submission(html, prompt)
        scores = evaluated["scores"]
        total = evaluated["total"]
        title = _title_of(html, f"{player} · {prompt['title']}")
        next_state = {
            **state,
            "order": list(state.get("order") or state["players"]),
            "submissions": {
                **state["submissions"],
                player: {
                    "html": html,
                    "title": title,
                    "bytes": len(html.encode("utf-8")),
                    "scores": scores,
                    "total": total,
                    "grade": evaluated["grade"],
                    "accessibilityAudit": evaluated["accessibilityAudit"],
                    "variant": (int(state["seed"]) + list(state["players"]).index(player)) % 3,
                },
            },
            "submittedOrder": list(state.get("submittedOrder") or []) + [player],
        }
        if len(next_state["submittedOrder"]) >= len(next_state["players"]):
            best_pid = max(
                next_state["submittedOrder"],
                key=lambda pid: (next_state["submissions"][pid]["total"], -next_state["submittedOrder"].index(pid)),
            )
            next_state["finished"] = True
            next_state["winner"] = best_pid
            next_state["endReason"] = "judging-complete"
        effect = AppliedEffect(
            "web.submit",
            {
                "title": title,
                "bytes": len(html.encode("utf-8")),
                "total": total,
                "grade": next_state["submissions"][player]["grade"],
                "scores": scores,
                "accessibilityMode": evaluated["accessibilityAudit"]["mode"],
                "accessibilityViolations": evaluated["accessibilityAudit"]["violationIds"],
            },
        )
        return MoveResult(
            legal=True,
            next_state=next_state,
            effects=[effect],
            public_state=self.public_state(next_state),
        )
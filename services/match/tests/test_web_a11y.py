"""v2.13.0 objective accessibility scoring (axe-core rule catalog + static/browser engines)."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
from pathlib import Path

import pytest

from services.match.agents.scripted import WebCodingAgent
from services.match.engine import web_a11y
from services.match.engine.base import Move
from services.match.engine.web_a11y import (
    IMPACT_PENALTY,
    STATIC_RULE_IDS,
    audit_accessibility,
    audit_summary,
    rule_catalog,
)
from services.match.engine.web_coding import WebCoding, evaluate_submission, prompt_for, score_submission
from services.match.evaluation.catalog import build_all_tasks
from services.match.evaluation.verifiers import verify

ROOT = Path(__file__).resolve().parents[3]

GOOD = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>无障碍样板页</title>
<style>
:root { --ink: #111; }
body { margin: 0; }
a:focus-visible, button:focus-visible { outline: 3px solid #f59e0b; }
</style>
</head>
<body>
<header><nav aria-label="主导航"><a href="#main">首页</a></nav></header>
<main id="main">
<h1>无障碍样板页</h1>
<section aria-label="说明"><p>用于规则测试的完整页面。</p>
<img src="hero.png" alt="示意插图">
<label for="name">名字</label><input id="name">
<button type="button">提交</button>
</section>
</main>
<footer><span>Footer</span></footer>
</body>
</html>"""


def _inject(fragment: str) -> str:
    return GOOD.replace("<h1>无障碍样板页</h1>", "<h1>无障碍样板页</h1>" + fragment)


def _audit_ids(html: str) -> dict[str, str]:
    audit = audit_accessibility(html, mode="static")
    return {item["id"]: item["impact"] for item in audit["violations"]}


def _scripted_html(seed: int = 3) -> str:
    prompt = prompt_for(seed, "zh")
    return WebCodingAgent("A").act({"prompt": prompt, "players": ["A", "B"]}, ["submit"]).move.value


def test_catalog_and_static_rule_coverage_are_complete_and_consistent():
    catalog = rule_catalog()
    assert len(catalog) == 105
    assert all(item["id"] and item["impact"] in IMPACT_PENALTY for item in catalog.values())
    assert len(STATIC_RULE_IDS) == 60
    assert set(STATIC_RULE_IDS) <= set(catalog)
    clean = audit_accessibility(GOOD, mode="static")
    assert clean["engine"] == "melee-static-axe"
    assert clean["mode"] == "static"
    assert clean["degraded"] is True
    assert clean["violationIds"] == []
    assert clean["penalty"] == 0.0
    assert clean["score"] == 100
    assert clean["passes"] >= 20
    assert clean["inapplicable"] >= 5
    assert len(clean["incomplete"]) == len(catalog) - len(STATIC_RULE_IDS)
    incomplete_ids = {item["id"] for item in clean["incomplete"]}
    assert "color-contrast" in incomplete_ids  # layout-dependent rule is explicitly deferred
    assert "target-size" in incomplete_ids
    assert clean["violationIds"] == sorted(clean["violationIds"])


def test_static_rules_cover_each_impact_level_with_rule_ids():
    cases = {
        "image-alt": ("critical", "<img src='x.png'>"),
        "button-name": ("critical", "<button type='button' aria-label=''></button>"),
        "label": ("critical", "<input id='unlabelled'>"),
        "html-has-lang": ("serious", None),
        "heading-order": ("moderate", "<h3>跳级标题</h3>"),
        "duplicate-id": ("minor", "<span id='dup'>a</span><span id='dup'>b</span>"),
        "aria-hidden-focus": ("serious", "<div aria-hidden='true'><button type='button'>x</button></div>"),
        "aria-valid-attr": ("critical", "<button type='button' aria-bogus='1'>x</button>"),
        "aria-valid-attr-value": ("critical", "<button type='button' aria-pressed='maybe'>x</button>"),
        "aria-roles": ("critical", "<div role='bogus'>x</div>"),
        "aria-hidden-body": ("critical", None),
        "video-caption": ("critical", "<video src='clip.mp4'></video>"),
        "list": ("serious", "<ul><div>bad</div></ul>"),
        "listitem": ("serious", "<li>orphan</li>"),
        "meta-viewport": ("moderate", "<meta name='viewport' content='user-scalable=no'>"),
        "tabindex": ("serious", "<button type='button' tabindex='2'>x</button>"),
        "skip-link": ("moderate", "<a href='#missing'>跳到主内容</a>"),
        "empty-heading": ("minor", "<h2></h2>"),
        "nested-interactive": ("serious", "<a href='#'><button type='button'>nested</button></a>"),
        "presentation-role-conflict": ("minor", "<div role='presentation' aria-label='x'>y</div>"),
        "accesskeys": ("serious", "<button type='button' accesskey='k'>a</button><button type='button' accesskey='k'>b</button>"),
        "frame-title": ("serious", "<iframe src='about:blank'></iframe>"),
        "select-name": ("critical", "<select><option>a</option></select>"),
        "input-image-alt": ("critical", "<input type='image' src='go.png'>"),
        "svg-img-alt": ("serious", "<svg role='img'></svg>"),
        "object-alt": ("serious", "<object data='x'></object>"),
        "role-img-alt": ("serious", "<div role='img'></div>"),
        "area-alt": ("critical", "<map name='m'><area href='#' shape='rect' coords='0,0,1,1'></map>"),
        "dlitem": ("serious", "<dt>term</dt>"),
        "definition-list": ("serious", "<dl><p>bad</p></dl>"),
        "duplicate-id-aria": ("critical", "<span id='lbl'>a</span><span id='lbl'>b</span><button type='button' aria-labelledby='lbl'>x</button>"),
        "duplicate-id-active": ("serious", "<button type='button' id='same'>a</button><a id='same' href='#'>b</a>"),
        "label-title-only": ("serious", "<input title='only title'>"),
        "form-field-multiple-labels": ("moderate", "<label for='m'>a</label><label for='m'>b</label><input id='m'>"),
        "th-has-data-cells": ("serious", "<table><tr><th>only header</th></tr></table>"),
        "td-headers-attr": ("serious", "<table><tr><th>h</th></tr><tr><td headers='missing'>v</td></tr></table>"),
        "aria-deprecated-role": ("minor", "<div role='marquee'>x</div>"),
    }
    for rule_id, (impact, fragment) in cases.items():
        if fragment is None:
            html = GOOD.replace(' lang="zh-CN"', "") if rule_id == "html-has-lang" else GOOD.replace("<body>", "<body aria-hidden='true'>")
        else:
            html = _inject(fragment)
        violations = _audit_ids(html)
        assert rule_id in violations, (rule_id, violations)
        assert violations[rule_id] == impact, (rule_id, violations[rule_id], impact)


def test_region_landmarks_and_duplicate_main_are_detected():
    outside = GOOD.replace("<footer>", "<div>landmark 外的可见内容</div><footer>")
    assert "region" in _audit_ids(outside)
    double_main = GOOD.replace("</main>", "</main><main><h1>second</h1></main>")
    ids = _audit_ids(double_main)
    assert "landmark-no-duplicate-main" in ids
    nested = GOOD.replace("<p>用于规则测试的完整页面。</p>", "<header><p>嵌套横幅</p></header><p>用于规则测试的完整页面。</p>")
    assert "landmark-banner-is-top-level" in _audit_ids(nested)


def test_impact_penalties_are_monotonic_and_flat_per_rule():
    clean = evaluate_submission(GOOD, {"keywords": []})
    assert clean["scores"]["accessibility"] == 10
    assert clean["accessibilityAudit"]["penalty"] == 0
    critical = _inject("<img src='no-alt.png'>")
    serious = _inject("<iframe src='about:blank'></iframe>")
    moderate = _inject("<h3>跳级</h3>")
    minor = _inject("<span id='dup'>a</span><span id='dup'>b</span>")
    penalties = {}
    for name, html in (("critical", critical), ("serious", serious), ("moderate", moderate), ("minor", minor)):
        audit = audit_accessibility(html, mode="static")
        penalties[name] = audit["penalty"]
    assert penalties == {
        "critical": IMPACT_PENALTY["critical"],
        "serious": IMPACT_PENALTY["serious"],
        "moderate": IMPACT_PENALTY["moderate"],
        "minor": IMPACT_PENALTY["minor"],
    }
    # More nodes of the same rule do not multiply the rule-level penalty.
    two_images = _inject("<img src='a.png'><img src='b.png'>")
    assert audit_accessibility(two_images, mode="static")["penalty"] == IMPACT_PENALTY["critical"]
    # Adding a violation never raises the accessibility score; fixing it restores it.
    clean_score = clean["scores"]["accessibility"]
    bad_score = evaluate_submission(critical, {"keywords": []})["scores"]["accessibility"]
    assert bad_score < clean_score
    assert evaluate_submission(_inject("<img src='has-alt.png' alt='ok'>"), {"keywords": []})["scores"]["accessibility"] == clean_score
    # Multiple distinct rules accumulate.
    mixed = _inject("<img src='no-alt.png'><h3>跳级</h3>")
    audit = audit_accessibility(mixed, mode="static")
    assert set(audit["violationIds"]) >= {"image-alt", "heading-order"}
    assert audit["penalty"] == pytest.approx(IMPACT_PENALTY["critical"] + IMPACT_PENALTY["moderate"])


def test_evaluate_submission_returns_audit_details_and_keeps_existing_contract():
    html = _scripted_html()
    prompt = prompt_for(3, "zh")
    first = evaluate_submission(html, prompt)
    second = evaluate_submission(html, prompt)
    assert first == second
    assert set(first["scores"]) == {"design", "interaction", "accessibility", "brief"}
    assert first["total"] >= 34
    assert first["scores"]["accessibility"] >= 7
    audit = first["accessibilityAudit"]
    assert audit["mode"] == "static" and audit["engine"] == "melee-static-axe"
    assert audit["violationIds"] == ["heading-order"]
    assert audit["violationsByImpact"]["moderate"] == 1
    assert audit["degraded"] is True
    assert json.dumps(audit, ensure_ascii=False)
    bare = score_submission("<html><body><h1>hello</h1></body></html>", prompt)
    assert bare["accessibility"] == 0
    assert sum(bare.values()) < first["total"]


def test_web_coding_apply_stores_audit_and_exposes_verifier_check():
    game = WebCoding()
    state = game.init(seed=3, players=["A", "B"], config={"lang": "zh"})
    prompt = state["prompt"]
    html = WebCodingAgent("A").act({"prompt": prompt, "players": ["A", "B"]}, ["submit"]).move.value
    player = game.current_player(state)
    result = game.apply(state, player, Move(kind="submit", value=html))
    assert result.legal
    sub = result.public_state["submissions"][0]
    assert sub["accessibilityAudit"]["mode"] == "static"
    assert sub["accessibilityAudit"]["violationIds"] == ["heading-order"]
    assert result.effects[0].detail["accessibilityMode"] == "static"
    assert result.effects[0].detail["accessibilityViolations"] == ["heading-order"]

    from services.match.tests.test_evaluation import SAMPLE_HTML

    tasks = {task.id: task for task in build_all_tasks(7)}
    task = tasks["web-kanban-state"]
    good = verify(task, SAMPLE_HTML)
    assert good.passed
    check = next(item for item in good.checks if item["name"] == "accessibility_audit")
    assert check["ok"] is True and "static" in check["detail"] and "melee-static-axe" in check["detail"] and "axe-core-browser" not in check["detail"]
    assert "a11y 审计 static/melee-static-axe" in good.detail
    bad_html = SAMPLE_HTML.replace("</main>", "<img src='x.png'></main>")
    bad = verify(task, bad_html)
    bad_check = next(item for item in bad.checks if item["name"] == "accessibility_audit")
    assert bad_check["ok"] is False and "image-alt" in bad_check["detail"]
    assert bad.score > 0  # non-gate audit violation lowers accessibility but does not zero the score


def test_static_mode_is_explicit_and_browser_mode_degrades_safely(monkeypatch):
    monkeypatch.setattr(web_a11y, "_browser_audit", lambda html: None)
    fallback = audit_accessibility(GOOD, mode="browser")
    assert fallback["mode"] == "static"
    assert fallback["engine"] == "melee-static-axe"
    assert fallback["degraded"] is True
    assert fallback["reason"] == "browser-runtime-unavailable"
    unknown = audit_accessibility(GOOD, mode="something-else")
    assert unknown["mode"] == "static" and unknown["reason"] == "unknown-mode-degraded"
    summary = audit_summary(fallback)
    assert summary["violationIds"] == [] and summary["incompleteCount"] >= 40
    assert "nodes" not in json.dumps(summary)


def _browser_ready() -> bool:
    if importlib.util.find_spec("playwright") is None:
        return False
    if web_a11y._AXE_JS.is_file() is False:
        return False
    candidates = [os.environ.get("MELEE_CHROMIUM"), "/opt/browser/chrome", shutil.which("chromium"), shutil.which("chromium-browser"), shutil.which("google-chrome")]
    return any(candidate and Path(candidate).exists() for candidate in candidates)


@pytest.mark.skipif(not _browser_ready(), reason="Playwright/Chromium unavailable on this host")
def test_browser_mode_runs_real_axe_core_with_vendored_build(monkeypatch):
    chrome = os.environ.get("MELEE_CHROMIUM") or next(
        candidate for candidate in ("/opt/browser/chrome", shutil.which("chromium"), shutil.which("chromium-browser"), shutil.which("google-chrome"))
        if candidate and Path(candidate).exists()
    )
    monkeypatch.setenv("MELEE_CHROMIUM", chrome)
    audit = audit_accessibility(_scripted_html(), mode="browser")
    assert audit["mode"] == "browser"
    assert audit["engine"] == "axe-core-browser"
    assert audit["degraded"] is False
    assert "heading-order" in audit["violationIds"]
    assert all(item["help"] for item in audit["violations"])
    assert summary_mode(audit) == "browser"


def summary_mode(audit: dict) -> str:
    return audit_summary(audit)["mode"]

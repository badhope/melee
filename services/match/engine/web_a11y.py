"""Objective accessibility audit for Web Coding submissions.

Two engines share one result contract:

* ``melee-static-axe`` — the default on servers with no browser runtime (our
  production box has no Node/Chromium). It executes a broad subset of axe-core
  4.14.1 rules that can be decided statically from the submitted HTML, and
  reports the remaining catalog rules as ``incomplete`` with an explicit reason.
  Rule IDs, impacts and help texts come from ``axe_rules.json`` (MPL-2.0
  metadata adapted from axe-core 4.14.1; see NOTICE).
* ``axe-core-browser`` — optional high-fidelity mode, enabled with
  ``MELEE_A11Y_BROWSER=1`` when Playwright and Chromium are available. It
  renders the untrusted document offline in a sandboxed page, injects the
  vendored ``vendor/axe-core/axe.min.js`` (MPL-2.0) and runs axe-core's full
  rule set.

Scoring mirrors Lighthouse's axe weighting (critical 10 / serious 7 /
moderate 3 / minor 1) for the standalone ``score`` (0–100), while
``penalty`` is what ``engine.web_coding`` subtracts from the 0–10
accessibility heuristic (critical 2.4 / serious 1.4 / moderate 0.7 /
minor 0.3 per violated rule).
"""

from __future__ import annotations

import importlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup, NavigableString, Tag

VERSION = "4.14.1"
IMPACT_WEIGHT = {"critical": 10, "serious": 7, "moderate": 3, "minor": 1}
IMPACT_PENALTY = {"critical": 2.4, "serious": 1.4, "moderate": 0.7, "minor": 0.3}
IMPACT_ORDER = ("critical", "serious", "moderate", "minor")

_RULES_PATH = Path(__file__).resolve().with_name("axe_rules.json")
_AXE_JS = Path(__file__).resolve().parent / "vendor" / "axe-core" / "axe.min.js"

_EXCLUDED_TAGS = {"script", "style", "template", "noscript", "head", "meta", "link", "title"}
_FOCUSABLE_TAGS = {"a", "button", "input", "select", "textarea", "summary"}
_INTERACTIVE_ROLES = {
    "button", "link", "checkbox", "switch", "radio", "option", "menuitem",
    "menuitemcheckbox", "menuitemradio", "tab", "slider", "spinbutton",
    "textbox", "searchbox", "combobox", "listbox", "treeitem",
}
_LANDMARK_ROLES = {"banner", "main", "navigation", "complementary", "contentinfo", "region", "search", "form"}
_ALLOWED_ROLES = {
    "alert", "alertdialog", "application", "article", "banner", "blockquote", "button",
    "caption", "cell", "checkbox", "code", "columnheader", "combobox", "complementary",
    "contentinfo", "definition", "deletion", "dialog", "directory", "document", "emphasis",
    "feed", "figure", "form", "grid", "gridcell", "group", "heading", "img",
    "insertion", "link", "list", "listbox", "listitem", "log", "main", "marquee", "math",
    "menu", "menubar", "menuitem", "menuitemcheckbox", "menuitemradio", "meter", "navigation",
    "none", "note", "option", "paragraph", "presentation", "progressbar", "radio",
    "radiogroup", "region", "row", "rowgroup", "rowheader", "scrollbar", "search", "searchbox",
    "separator", "slider", "spinbutton", "status", "strong", "subscript", "superscript",
    "switch", "tab", "table", "tablist", "tabpanel", "term", "textbox", "time", "timer",
    "toolbar", "tooltip", "tree", "treegrid", "treeitem",
}
_DEPRECATED_ROLES = {"directory", "marquee"}
_ARIA_ATTRS = {
    "aria-activedescendant", "aria-atomic", "aria-autocomplete", "aria-braillelabel",
    "aria-brailleroledescription", "aria-busy", "aria-checked", "aria-colcount",
    "aria-colindex", "aria-colindextext", "aria-colspan", "aria-controls", "aria-current",
    "aria-describedby", "aria-description", "aria-details", "aria-disabled", "aria-dropeffect",
    "aria-errormessage", "aria-expanded", "aria-flowto", "aria-grabbed", "aria-haspopup",
    "aria-hidden", "aria-invalid", "aria-keyshortcuts", "aria-label", "aria-labelledby",
    "aria-level", "aria-live", "aria-modal", "aria-multiline", "aria-multiselectable",
    "aria-orientation", "aria-owns", "aria-placeholder", "aria-posinset", "aria-pressed",
    "aria-readonly", "aria-relevant", "aria-required", "aria-roledescription", "aria-rowcount",
    "aria-rowindex", "aria-rowindextext", "aria-rowspan", "aria-selected", "aria-setsize",
    "aria-sort", "aria-valuemax", "aria-valuemin", "aria-valuenow", "aria-valuetext",
}
_BOOL_ARIA = {
    "aria-atomic", "aria-busy", "aria-disabled", "aria-expanded", "aria-hidden",
    "aria-modal", "aria-multiline", "aria-multiselectable", "aria-readonly",
    "aria-required", "aria-selected",
}
_TRI_ARIA = {"aria-checked", "aria-pressed"}
_ENUM_ARIA = {
    "aria-live": {"off", "polite", "assertive"},
    "aria-orientation": {"horizontal", "vertical", "undefined"},
    "aria-current": {"page", "step", "location", "date", "time", "true", "false"},
    "aria-autocomplete": {"inline", "list", "both", "none"},
    "aria-haspopup": {"menu", "listbox", "tree", "grid", "dialog", "true", "false"},
    "aria-sort": {"ascending", "descending", "none", "other"},
    "aria-invalid": {"grammar", "spelling", "true", "false"},
    "aria-dropeffect": {"copy", "execute", "link", "move", "none", "popup"},
}
_IDREF_ARIA = {
    "aria-activedescendant", "aria-controls", "aria-describedby", "aria-details",
    "aria-errormessage", "aria-flowto", "aria-labelledby", "aria-owns",
}
_NUM_ARIA = {
    "aria-level", "aria-colcount", "aria-colindex", "aria-colspan", "aria-rowcount",
    "aria-rowindex", "aria-rowspan", "aria-posinset", "aria-setsize", "aria-valuemax",
    "aria-valuemin", "aria-valuenow",
}
_NAME_RULE_ROLES = {
    "aria-input-field-name": {"textbox", "searchbox", "combobox", "listbox", "slider", "spinbutton"},
    "aria-toggle-field-name": {"checkbox", "switch", "radio", "menuitemcheckbox", "menuitemradio"},
    "aria-command-name": {"button", "link", "menuitem"},
    "aria-meter-name": {"meter"},
    "aria-progressbar-name": {"progressbar"},
    "aria-dialog-name": {"dialog", "alertdialog"},
    "aria-tooltip-name": {"tooltip"},
    "aria-treeitem-name": {"treeitem"},
}
_GENERIC_TAGS = {
    "div", "span", "p", "b", "i", "em", "strong", "small", "code", "pre", "blockquote",
    "u", "s", "mark", "sub", "sup", "br", "wbr",
}
_LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[a-z0-9]{1,8})*$")


@lru_cache(maxsize=1)
def rule_catalog() -> dict[str, dict[str, Any]]:
    data = json.loads(_RULES_PATH.read_text(encoding="utf-8"))
    return {item["id"]: item for item in data["rules"]}


def _tokens(value: str | None) -> list[str]:
    return [token for token in str(value or "").split() if token]


def _selector(el: Tag) -> str:
    tag = el.name.lower()
    ident = el.get("id")
    if ident:
        return f"{tag}#{str(ident)[:40]}"
    classes = _tokens(el.get("class") if isinstance(el.get("class"), str) else " ".join(el.get("class") or []))
    if classes:
        return f"{tag}.{classes[0][:32]}"
    return tag


class _Auditor:
    def __init__(self, html: str) -> None:
        self.soup = BeautifulSoup(html, "html.parser")
        self.catalog = rule_catalog()
        self.results: dict[str, dict[str, Any]] = {}
        self.hidden = self._hidden_set(include_aria_hidden=True)
        self.hidden_layout = self._hidden_set(include_aria_hidden=False)
        self._ids = self._id_map()

    # ---------- infrastructure ----------
    def _hidden_set(self, include_aria_hidden: bool = True) -> set[int]:
        hidden: set[int] = set()

        def visit(node: Any, inherited: bool) -> None:
            for child in getattr(node, "children", []):
                if not isinstance(child, Tag):
                    continue
                tag = child.name.lower()
                style = str(child.get("style") or "").lower().replace(" ", "")
                is_hidden = (
                    inherited
                    or tag in _EXCLUDED_TAGS
                    or child.has_attr("hidden")
                    or (include_aria_hidden and str(child.get("aria-hidden") or "").lower() == "true")
                    or (tag == "dialog" and not child.has_attr("open"))
                    or "display:none" in style
                    or "visibility:hidden" in style
                )
                if is_hidden:
                    hidden.add(id(child))
                visit(child, is_hidden)

        root = self.soup.find("html") or self.soup
        visit(root, False)
        return hidden

    def _id_map(self) -> dict[str, list[Tag]]:
        mapping: dict[str, list[Tag]] = {}
        for el in self.soup.find_all(True):
            ident = el.get("id")
            if ident:
                mapping.setdefault(str(ident), []).append(el)
        return mapping

    def _visible(self, el: Tag) -> bool:
        return id(el) not in self.hidden

    def _visible_all(self, name: str | None = None) -> list[Tag]:
        return [el for el in self.soup.find_all(name) if self._visible(el)]

    def _text(self, el: Tag) -> str:
        return " ".join(el.get_text(" ", strip=True).split())

    def accessible_name(self, el: Tag) -> str:
        for attr in ("aria-label",):
            value = str(el.get(attr) or "").strip()
            if value:
                return value
        for attr in ("aria-labelledby", "aria-describedby"):
            if attr == "aria-describedby":
                continue
            parts: list[str] = []
            for ident in _tokens(el.get("aria-labelledby")):
                targets = self._ids.get(ident) or []
                if targets:
                    parts.append(self._text(targets[0]))
            if any(part.strip() for part in parts):
                return " ".join(parts).strip()
        title = str(el.get("title") or "").strip()
        if title:
            return title
        tag = el.name.lower()
        if tag == "img":
            alt = str(el.get("alt") or "").strip()
            if alt:
                return alt
        if tag == "input":
            kind = str(el.get("type") or "text").lower()
            if kind in {"submit", "reset", "button"}:
                value = str(el.get("value") or "").strip()
                if value:
                    return value
                if kind in {"submit", "reset"}:
                    return kind
        text = self._text(el)
        return text

    def _is_focusable(self, el: Tag, ignore_aria_hidden: bool = False) -> bool:
        if ignore_aria_hidden:
            if id(el) in self.hidden_layout:
                return False
        elif not self._visible(el):
            return False
        if el.has_attr("disabled") or str(el.get("aria-disabled") or "").lower() == "true":
            return False
        tag = el.name.lower()
        if tag == "input":
            return str(el.get("type") or "text").lower() != "hidden"
        if tag == "a":
            return el.has_attr("href")
        if tag in _FOCUSABLE_TAGS:
            return True
        if tag in {"audio", "video"}:
            return el.has_attr("controls")
        if str(el.get("contenteditable") or "").lower() in {"", "true", "plaintext-only"} and el.has_attr("contenteditable"):
            return True
        if el.has_attr("tabindex"):
            try:
                return int(str(el.get("tabindex")).strip()) >= -1
            except ValueError:
                return False
        return False

    def _is_landmark(self, el: Tag) -> bool:
        tag = el.name.lower()
        role_attr = _tokens(el.get("role"))
        if role_attr and role_attr[0] in _LANDMARK_ROLES:
            return True
        if tag in {"main", "nav", "aside"}:
            return True
        if tag in {"header", "footer"}:
            parent = el.parent
            while isinstance(parent, Tag):
                if parent.name.lower() in {"article", "aside", "main", "nav", "section"}:
                    return False
                parent = parent.parent
            return True
        if tag in {"section", "form"}:
            return bool(_tokens(el.get("aria-label")) or _tokens(el.get("aria-labelledby")) or _tokens(el.get("title")))
        return False

    def _landmark_role(self, el: Tag) -> str:
        tag = el.name.lower()
        role_attr = _tokens(el.get("role"))
        if role_attr and role_attr[0] in _LANDMARK_ROLES:
            return role_attr[0]
        if tag == "header":
            return "banner"
        if tag == "footer":
            return "contentinfo"
        if tag == "main":
            return "main"
        if tag == "nav":
            return "navigation"
        if tag == "aside":
            return "complementary"
        if tag == "section":
            return "region"
        if tag == "form":
            return "form"
        return role_attr[0] if role_attr else ""

    def _inside_landmark(self, el: Tag) -> bool:
        node = el
        while isinstance(node, Tag):
            if self._is_landmark(node):
                return True
            node = node.parent
        return False

    def _labels_for(self, el: Tag) -> list[Tag]:
        labels: list[Tag] = []
        parent = el.parent
        while isinstance(parent, Tag):
            if parent.name.lower() == "label":
                labels.append(parent)
                break
            parent = parent.parent
        ident = el.get("id")
        if ident:
            for label in self.soup.find_all("label"):
                if str(label.get("for") or "") == str(ident) and label not in labels:
                    labels.append(label)
        return labels

    def pass_(self, rule_id: str, applicable: bool = True, fails: list[tuple[Tag, str]] | None = None) -> None:
        meta = self.catalog.get(rule_id, {})
        fails = fails or []
        if not applicable:
            status = "inapplicable"
        elif fails:
            status = "violation"
        else:
            status = "pass"
        nodes = [
            {"target": _selector(el), "summary": summary}
            for el, summary in fails[:6]
        ]
        entry = {
            "id": rule_id,
            "impact": meta.get("impact") or "moderate",
            "help": meta.get("help") or rule_id,
            "status": status,
            "count": len(fails),
            "nodes": nodes,
        }
        self.results[rule_id] = entry

    def incomplete(self, rule_id: str, reason: str = "static-runtime-cannot-verify") -> None:
        meta = self.catalog.get(rule_id, {})
        self.results.setdefault(rule_id, {
            "id": rule_id,
            "impact": meta.get("impact") or "moderate",
            "help": meta.get("help") or rule_id,
            "status": "incomplete",
            "count": 0,
            "nodes": [],
            "reason": reason,
        })

    # ---------- static rules ----------
    def run_static(self) -> None:
        soup = self.soup
        visible = self._visible_all()

        # 1. text alternatives
        fails: list[tuple[Tag, str]] = []
        applicable = False
        for el in visible:
            if el.name.lower() != "img":
                continue
            roles = _tokens(el.get("role"))
            if any(role in {"none", "presentation"} for role in roles) and not el.has_attr("tabindex"):
                continue
            applicable = True
            if not el.has_attr("alt") and not self.accessible_name(el):
                fails.append((el, "img 缺少 alt 或可访问名称"))
        self.pass_("image-alt", applicable, fails)

        fails = []
        applicable = False
        for el in visible:
            if el.name.lower() == "input" and str(el.get("type") or "").lower() == "image":
                applicable = True
                if not self.accessible_name(el):
                    fails.append((el, "input[type=image] 缺少 alt/可访问名称"))
        self.pass_("input-image-alt", applicable, fails)

        fails = []
        applicable = False
        for el in visible:
            if el.name.lower() != "area":
                continue
            if not el.has_attr("href"):
                continue
            applicable = True
            if not (el.has_attr("alt") or self.accessible_name(el)):
                fails.append((el, "活动 area 缺少 alt"))
        self.pass_("area-alt", applicable, fails)

        fails = []
        applicable = False
        for el in visible:
            if el.name.lower() == "svg" and any(role in {"img", "image", "graphics-document", "graphics-symbol"} for role in _tokens(el.get("role"))):
                applicable = True
                if not self.accessible_name(el) and not el.find("title"):
                    fails.append((el, "svg[role=img] 缺少可访问名称"))
            if el.name.lower() != "svg" and any(role in {"img", "image"} for role in _tokens(el.get("role"))):
                applicable = True
                if not self.accessible_name(el):
                    fails.append((el, "role=img 元素缺少可访问名称"))
        # role-img-alt only covers non-svg role=img elements in axe; split for rule ids.
        svg_fails = [item for item in fails if item[0].name.lower() == "svg"]
        other_fails = [item for item in fails if item[0].name.lower() != "svg"]
        self.pass_("svg-img-alt", applicable and bool(svg_fails or any(el.name.lower() == "svg" for el in visible)), svg_fails)
        self.pass_("role-img-alt", applicable and any(el.name.lower() != "svg" and any(role in {"img", "image"} for role in _tokens(el.get("role"))) for el in visible), other_fails)

        fails = []
        applicable = False
        for el in visible:
            if el.name.lower() == "object":
                applicable = True
                if not self.accessible_name(el):
                    fails.append((el, "object 缺少替代文本"))
        self.pass_("object-alt", applicable, fails)

        # 2. names, labels and frames
        fails = []
        applicable = False
        for el in visible:
            tag = el.name.lower()
            if tag == "button" or (tag == "input" and str(el.get("type") or "text").lower() in {"button", "submit", "reset"}):
                applicable = True
                if not self.accessible_name(el):
                    fails.append((el, "按钮缺少可识别文本"))
        self.pass_("button-name", applicable, fails)

        fails = []
        applicable = False
        for el in visible:
            tag = el.name.lower()
            if (tag == "a" and el.has_attr("href")) or any(role == "link" for role in _tokens(el.get("role"))):
                applicable = True
                if not self.accessible_name(el):
                    fails.append((el, "链接缺少可识别文本"))
        self.pass_("link-name", applicable, fails)

        form_controls = [
            el for el in visible
            if el.name.lower() in {"input", "select", "textarea"}
            and str(el.get("type") or "text").lower() not in {"hidden", "button", "submit", "reset", "image"}
        ]
        fails = []
        for el in form_controls:
            if el.name.lower() == "input" and str(el.get("type") or "text").lower() in {"button", "submit", "reset", "image"}:
                continue
            has_aria = bool(_tokens(el.get("aria-label")) or _tokens(el.get("aria-labelledby")))
            if self._labels_for(el) or has_aria or str(el.get("title") or "").strip():
                continue
            fails.append((el, "表单控件缺少关联 label/aria-label"))
        self.pass_("label", bool(form_controls), fails)

        selects = [el for el in visible if el.name.lower() == "select"]
        fails = [
            (el, "select 缺少可访问名称") for el in selects
            if not (self._labels_for(el) or _tokens(el.get("aria-label")) or _tokens(el.get("aria-labelledby")) or str(el.get("title") or "").strip())
        ]
        self.pass_("select-name", bool(selects), fails)

        fails = [(el, "表单控件关联了多个 label") for el in form_controls if len(self._labels_for(el)) > 1]
        self.pass_("form-field-multiple-labels", bool(form_controls), fails)

        fails = [
            (el, "控件仅以 title 提供可见标签") for el in form_controls
            if not (self._labels_for(el) or _tokens(el.get("aria-label")) or _tokens(el.get("aria-labelledby")))
            and str(el.get("title") or "").strip()
        ]
        self.pass_("label-title-only", bool(form_controls), fails)

        frames = [el for el in visible if el.name.lower() in {"iframe", "frame"}]
        fails = [
            (el, "iframe/frame 缺少 title 或可访问名称") for el in frames
            if not self.accessible_name(el)
        ]
        self.pass_("frame-title", bool(frames), fails)

        for rule_id, roles in _NAME_RULE_ROLES.items():
            candidates: list[Tag] = []
            for el in visible:
                if any(role in roles for role in _tokens(el.get("role"))):
                    candidates.append(el)
            fails = [(el, "具备 ARIA 角色但缺少可访问名称") for el in candidates if not self.accessible_name(el)]
            self.pass_(rule_id, bool(candidates), fails)

        # 3. document and landmarks
        html_tag = soup.find("html")
        lang_value = str(html_tag.get("lang") or "").strip() if html_tag else ""
        self.pass_("html-has-lang", True, [] if lang_value else [(html_tag or soup, "html 缺少 lang 属性")])
        if lang_value:
            self.pass_("html-lang-valid", True, [] if _LANG_RE.match(lang_value.lower()) else [(html_tag, f"lang={lang_value!r} 不是合法 BCP-47 值")])
        else:
            self.pass_("html-lang-valid", False, [])

        title_tag = soup.find("title")
        self.pass_("document-title", True, [] if title_tag is not None and self._text(title_tag) else [(title_tag or soup, "缺少非空 <title>")])

        meta_viewports = [el for el in soup.find_all("meta") if str(el.get("name") or "").lower() == "viewport"]
        fails = []
        for el in meta_viewports:
            content = str(el.get("content") or "").lower().replace(" ", "")
            bad = "user-scalable=no" in content or "user-scalable=0" in content
            match = re.search(r"maximum-scale=([0-9.]+)", content)
            if match:
                try:
                    bad = bad or float(match.group(1)) < 2.0
                except ValueError:
                    pass
            if bad:
                fails.append((el, "viewport 禁止或限制缩放"))
        self.pass_("meta-viewport", bool(meta_viewports), fails)

        mains = [el for el in visible if el.name.lower() == "main" or any(role == "main" for role in _tokens(el.get("role")))]
        self.pass_("landmark-one-main", True, [] if mains else [((soup.find("body") or soup), "缺少 main 地标")])
        self.pass_("landmark-no-duplicate-main", bool(mains), [(el, "存在多个 main 地标") for el in mains[1:]])

        headings = [el for el in visible if el.name.lower() in {"h1", "h2", "h3", "h4", "h5", "h6"}]
        h1s = [el for el in headings if el.name.lower() == "h1"] + [
            el for el in visible
            if any(role == "heading" for role in _tokens(el.get("role"))) and str(el.get("aria-level") or "").strip() == "1"
        ]
        self.pass_("page-has-heading-one", True, [] if h1s else [((soup.find("body") or soup), "页面缺少 h1 或 role=heading[aria-level=1]")])

        # region: every visible non-whitespace text node must sit inside a landmark.
        region_fails: list[tuple[Tag, str]] = []
        seen_containers: set[int] = set()

        def walk_region(node: Any, in_landmark: bool) -> None:
            for child in getattr(node, "children", []):
                if isinstance(child, NavigableString):
                    if in_landmark or not str(child).strip() or not isinstance(node, Tag):
                        continue
                    if id(node) in self.hidden or node.name.lower() in _EXCLUDED_TAGS:
                        continue
                    if id(node) not in seen_containers:
                        seen_containers.add(id(node))
                        region_fails.append((node, "可见内容不在任何 landmark 内"))
                elif isinstance(child, Tag):
                    if id(child) in self.hidden:
                        continue
                    walk_region(child, in_landmark or self._is_landmark(child))

        walk_region(soup.find("body") or soup, False)
        self.pass_("region", True, region_fails)

        landmarks = [el for el in visible if self._is_landmark(el)]
        grouped: dict[tuple[str, str], list[Tag]] = {}
        for el in landmarks:
            role = self._landmark_role(el)
            name = self.accessible_name(el) if role in {"region", "form", "navigation"} else str(el.get("aria-label") or el.get("title") or "")
            grouped.setdefault((role, name), []).append(el)
        fails = []
        for (role, name), group in grouped.items():
            if role and len(group) > 1:
                fails.extend((el, f"相邻/重复的 landmark：{role} {name}".strip()) for el in group[1:])
        self.pass_("landmark-unique", bool(landmarks), fails)

        for rule_id, roles, tags in (
            ("landmark-banner-is-top-level", {"banner"}, {"header"}),
            ("landmark-main-is-top-level", {"main"}, {"main"}),
            ("landmark-contentinfo-is-top-level", {"contentinfo"}, {"footer"}),
            ("landmark-complementary-is-top-level", {"complementary"}, {"aside"}),
        ):
            candidates = [
                el for el in visible
                if (el.name.lower() in tags and not any(role in roles for role in _tokens(el.get("role"))))
                or any(role in roles for role in _tokens(el.get("role")))
            ]
            nested: list[tuple[Tag, str]] = []
            for el in candidates:
                parent = el.parent
                while isinstance(parent, Tag):
                    if self._is_landmark(parent):
                        nested.append((el, "landmark 被嵌套在另一个 landmark 内"))
                        break
                    parent = parent.parent
            self.pass_(rule_id, bool(candidates), nested)

        for rule_id, role, tags in (
            ("landmark-no-duplicate-banner", "banner", {"header"}),
            ("landmark-no-duplicate-contentinfo", "contentinfo", {"footer"}),
        ):
            candidates = [
                el for el in visible
                if el.name.lower() in tags or any(r == role for r in _tokens(el.get("role")))
            ]
            self.pass_(rule_id, bool(candidates), [(el, f"存在多个 {role} landmark") for el in candidates[1:]])

        # 4. headings, lists and tables
        heading_seq: list[tuple[Tag, int]] = []
        for el in visible:
            tag = el.name.lower()
            if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                heading_seq.append((el, int(tag[1])))
            elif any(role == "heading" for role in _tokens(el.get("role"))):
                try:
                    level = int(str(el.get("aria-level") or "2"))
                except ValueError:
                    level = 2
                heading_seq.append((el, max(1, min(6, level))))
        fails = []
        previous = 0
        for el, level in heading_seq:
            if previous and level > previous + 1:
                fails.append((el, f"标题级别从 h{previous} 跳到 h{level}"))
            previous = level
        self.pass_("heading-order", bool(heading_seq), fails)
        self.pass_("empty-heading", bool(heading_seq), [(el, "标题为空") for el, _ in heading_seq if not self.accessible_name(el)])

        lists = [el for el in visible if el.name.lower() in {"ul", "ol"} or any(role == "list" for role in _tokens(el.get("role")))]
        fails = []
        for el in lists:
            is_role_list = el.name.lower() not in {"ul", "ol"}
            for child in el.children:
                if isinstance(child, NavigableString):
                    if str(child).strip():
                        fails.append((el, "列表直接包含文本节点"))
                        break
                elif isinstance(child, Tag):
                    if id(child) in self.hidden or child.name.lower() in {"script", "template"}:
                        continue
                    allowed = (child.name.lower() == "li") or any(role == "listitem" for role in _tokens(child.get("role")))
                    if is_role_list:
                        allowed = any(role == "listitem" for role in _tokens(child.get("role")))
                    if not allowed:
                        fails.append((child, "列表直接子元素不是 li"))
        self.pass_("list", bool(lists), fails)

        lis = [el for el in visible if el.name.lower() == "li"]
        fails = []
        for el in lis:
            parent = el.parent
            ok = isinstance(parent, Tag) and (parent.name.lower() in {"ul", "ol"} or any(role == "list" for role in _tokens(parent.get("role"))))
            if not ok:
                fails.append((el, "li 不在 ul/ol 内"))
        self.pass_("listitem", bool(lis), fails)

        dls = [el for el in visible if el.name.lower() == "dl"]
        fails = []
        for el in dls:
            for child in el.children:
                if isinstance(child, NavigableString):
                    if str(child).strip():
                        fails.append((el, "dl 直接包含文本节点"))
                        break
                elif isinstance(child, Tag) and child.name.lower() not in {"dt", "dd", "script", "template", "div"}:
                    fails.append((child, "dl 直接子元素不是 dt/dd"))
        self.pass_("definition-list", bool(dls), fails)

        dts = [el for el in visible if el.name.lower() in {"dt", "dd"}]
        fails = []
        for el in dts:
            parent = el.parent
            ok = isinstance(parent, Tag) and (
                parent.name.lower() == "dl"
                or (parent.name.lower() == "div" and isinstance(parent.parent, Tag) and parent.parent.name.lower() == "dl")
            )
            if not ok:
                fails.append((el, "dt/dd 不在 dl 内"))
        self.pass_("dlitem", bool(dts), fails)

        tables = [el for el in visible if el.name.lower() == "table"]
        fails = []
        headers_fail: list[tuple[Tag, str]] = []
        for table in tables:
            ths = table.find_all("th")
            data_cells = table.find_all("td") + [el for el in table.find_all(True) if any(r in {"cell", "gridcell"} for r in _tokens(el.get("role")))]
            if ths and not data_cells:
                fails.append((table, "表头没有对应的数据单元格"))
            th_ids = {str(th.get("id")) for th in ths if th.get("id")}
            for cell in table.find_all(["td", "th"]):
                if not cell.has_attr("headers"):
                    continue
                bad = [token for token in _tokens(cell.get("headers")) if token not in th_ids]
                if bad:
                    headers_fail.append((cell, f"headers 引用了不存在的 th id：{', '.join(bad[:3])}"))
        self.pass_("th-has-data-cells", bool(tables), fails)
        self.pass_("td-headers-attr", bool(tables), headers_fail)

        # 5. IDs, focus and interactive structure
        duplicates = {ident: group for ident, group in self._ids.items() if len(group) > 1}
        self.pass_("duplicate-id", bool(self._ids), [(group[1], f"重复 id={ident}") for ident, group in duplicates.items()])

        aria_refs: dict[str, set[str]] = {}
        for el in soup.find_all(True):
            for attr in ("aria-labelledby", "aria-describedby", "aria-controls", "aria-owns", "aria-activedescendant", "aria-errormessage", "aria-details", "aria-flowto"):
                for token in _tokens(el.get(attr)):
                    aria_refs.setdefault(token, set()).add(attr)
            if el.name.lower() == "label" and el.get("for"):
                aria_refs.setdefault(str(el.get("for")), set()).add("label[for]")
        aria_dup_fails = [
            (group[1], f"ARIA/label 引用的 id={ident} 不唯一")
            for ident, group in duplicates.items()
            if ident in aria_refs
        ]
        self.pass_("duplicate-id-aria", bool(aria_refs), aria_dup_fails)
        active_tags = {"a", "button", "input", "select", "textarea"}
        active_fails = []
        for ident, group in duplicates.items():
            if any(el.name.lower() in active_tags or el.has_attr("tabindex") or any(role in _INTERACTIVE_ROLES for role in _tokens(el.get("role"))) for el in group):
                active_fails.append((group[1], f"可交互元素 id={ident} 不唯一"))
        self.pass_("duplicate-id-active", bool(self._ids), active_fails)

        tabindexed = [el for el in soup.find_all(True) if el.has_attr("tabindex")]
        fails = []
        for el in tabindexed:
            try:
                if int(str(el.get("tabindex")).strip()) > 0:
                    fails.append((el, f"tabindex={el.get('tabindex')} 大于 0"))
            except ValueError:
                fails.append((el, f"tabindex={el.get('tabindex')} 不是整数"))
        self.pass_("tabindex", bool(tabindexed), fails)

        body = soup.find("body")
        self.pass_("aria-hidden-body", body is not None, [(body, "body 不可 aria-hidden=true")] if body is not None and str(body.get("aria-hidden") or "").lower() == "true" else [])

        aria_hidden = [el for el in soup.find_all(True) if str(el.get("aria-hidden") or "").lower() == "true"]
        fails = []
        for el in aria_hidden:
            if self._is_focusable(el, ignore_aria_hidden=True) or any(
                self._is_focusable(desc, ignore_aria_hidden=True) for desc in el.find_all(True)
            ):
                fails.append((el, "aria-hidden=true 容器内存在可聚焦元素"))
        self.pass_("aria-hidden-focus", bool(aria_hidden), fails)

        aria_elements = [el for el in soup.find_all(True) if any(str(attr).startswith("aria-") for attr in el.attrs)]
        fails = []
        for el in aria_elements:
            for attr in el.attrs:
                name = str(attr).lower()
                if name.startswith("aria-") and name not in _ARIA_ATTRS:
                    fails.append((el, f"未知 ARIA 属性 {name}"))
        self.pass_("aria-valid-attr", bool(aria_elements), fails)

        value_fails: list[tuple[Tag, str]] = []
        for el in aria_elements:
            for attr, raw in el.attrs.items():
                name = str(attr).lower()
                value = str(raw or "").strip()
                if name in _BOOL_ARIA and value.lower() not in {"true", "false", "undefined"}:
                    value_fails.append((el, f"{name}={value!r} 不是 true/false"))
                elif name in _TRI_ARIA and value.lower() not in {"true", "false", "mixed", "undefined"}:
                    value_fails.append((el, f"{name}={value!r} 不是 true/false/mixed"))
                elif name in _ENUM_ARIA and value.lower() not in _ENUM_ARIA[name]:
                    value_fails.append((el, f"{name}={value!r} 不在允许枚举内"))
                elif name in _NUM_ARIA and value != "":
                    try:
                        int(value)
                    except ValueError:
                        value_fails.append((el, f"{name}={value!r} 不是整数"))
                elif name in _IDREF_ARIA:
                    tokens = _tokens(value)
                    if tokens and any(token not in self._ids for token in tokens):
                        value_fails.append((el, f"{name} 引用了不存在的 id：{value}"))
        self.pass_("aria-valid-attr-value", bool(aria_elements), value_fails)

        role_elements = [el for el in soup.find_all(True) if el.has_attr("role")]
        fails = []
        for el in role_elements:
            tokens = _tokens(el.get("role"))
            if not tokens or not any(token in _ALLOWED_ROLES for token in tokens):
                fails.append((el, f"无效 role={el.get('role')!r}"))
        self.pass_("aria-roles", bool(role_elements), fails)

        deprecated = [
            el for el in role_elements
            if any(token in _DEPRECATED_ROLES for token in _tokens(el.get("role")))
        ]
        self.pass_("aria-deprecated-role", bool(role_elements), [(el, "使用了已弃用的 ARIA role") for el in deprecated])

        videos = [el for el in visible if el.name.lower() == "video"]
        fails = []
        for el in videos:
            tracks = [tr for tr in el.find_all("track") if str(tr.get("kind") or "").lower() == "captions"]
            if not tracks:
                fails.append((el, "video 缺少 captions 字幕轨"))
        self.pass_("video-caption", bool(videos), fails)

        has_bypass = bool(headings) or bool(landmarks) or any(
            el.name.lower() == "a" and str(el.get("href") or "").startswith("#") for el in visible
        )
        self.pass_("bypass", True, [] if has_bypass else [((soup.find("body") or soup), "缺少跳到主内容/标题/landmark 机制")])

        skip_links = [
            el for el in visible
            if el.name.lower() == "a"
            and str(el.get("href") or "").startswith("#")
            and len(str(el.get("href") or "")) > 1
            and re.search(r"skip|跳到|跳至|跳过|正文", self.accessible_name(el), re.I)
        ]
        fails = []
        for el in skip_links:
            target_id = str(el.get("href"))[1:]
            targets = self._ids.get(target_id) or []
            if not targets:
                fails.append((el, f"跳转链接目标 #{target_id} 不存在"))
            elif not any(self._is_focusable(target) or target.has_attr("tabindex") for target in targets):
                fails.append((el, f"跳转链接目标 #{target_id} 不可聚焦"))
        self.pass_("skip-link", bool(skip_links), fails)

        fails = []
        for el in visible:
            tag = el.name.lower()
            itself = (
                (tag == "a" and el.has_attr("href"))
                or tag in {"button", "select", "textarea", "summary"}
                or (tag == "input" and str(el.get("type") or "text").lower() != "hidden")
                or any(role in _INTERACTIVE_ROLES for role in _tokens(el.get("role")))
            )
            if not itself:
                continue
            parent = el.parent
            while isinstance(parent, Tag):
                ptag = parent.name.lower()
                if (
                    (ptag == "a" and parent.has_attr("href"))
                    or ptag in {"button", "summary"}
                    or (ptag == "input" and str(parent.get("type") or "text").lower() != "hidden")
                    or any(role in _INTERACTIVE_ROLES for role in _tokens(parent.get("role")))
                ):
                    fails.append((el, "交互控件嵌套在另一个交互控件内"))
                    break
                parent = parent.parent
        self.pass_("nested-interactive", any(el.has_attr("role") or el.name.lower() in {"a", "button", "input", "select", "textarea"} for el in visible), fails)

        presentational = [el for el in visible if any(role in {"none", "presentation"} for role in _tokens(el.get("role")))]
        fails = []
        for el in presentational:
            global_aria = [attr for attr in el.attrs if str(attr).startswith("aria-") and attr != "aria-hidden"]
            if self._is_focusable(el) or el.has_attr("tabindex") or global_aria:
                fails.append((el, "presentation/none 元素仍带可聚焦或全局 ARIA 属性"))
        self.pass_("presentation-role-conflict", bool(presentational), fails)

        accesskey_owners: dict[str, list[Tag]] = {}
        for el in soup.find_all(True):
            if el.has_attr("accesskey"):
                for token in _tokens(el.get("accesskey").lower() if isinstance(el.get("accesskey"), str) else " ".join(el.get("accesskey") or [])):
                    accesskey_owners.setdefault(token, []).append(el)
        duplicate_keys = {key: group for key, group in accesskey_owners.items() if len(group) > 1}
        self.pass_("accesskeys", bool(accesskey_owners), [(group[1], f"accesskey={key} 重复") for key, group in duplicate_keys.items()])

        # Remaining catalog rules need a real browser layout/DOM runtime.
        for rule_id in self.catalog:
            if rule_id not in self.results:
                self.incomplete(rule_id)

    # ---------- aggregate ----------
    def summarize(self, engine: str, mode: str, reason: str = "") -> dict[str, Any]:
        violations = [item for item in self.results.values() if item["status"] == "violation"]
        passes = [item for item in self.results.values() if item["status"] == "pass"]
        incomplete = [item for item in self.results.values() if item["status"] == "incomplete"]
        inapplicable = [item for item in self.results.values() if item["status"] == "inapplicable"]
        order = {impact: index for index, impact in enumerate(IMPACT_ORDER)}
        violations.sort(key=lambda item: (order.get(item["impact"], 9), item["id"]))
        total_weight = sum(IMPACT_WEIGHT.get(item["impact"], 3) for item in violations + passes)
        passed_weight = sum(IMPACT_WEIGHT.get(item["impact"], 3) for item in passes)
        score = int(round(100 * passed_weight / total_weight)) if total_weight else 0
        penalty = round(sum(IMPACT_PENALTY.get(item["impact"], 0.7) for item in violations), 2)
        by_impact = {impact: sum(1 for item in violations if item["impact"] == impact) for impact in IMPACT_ORDER}
        return {
            "engine": engine,
            "mode": mode,
            "axeVersion": VERSION,
            "score": score,
            "penalty": penalty,
            "violations": violations,
            "violationIds": [item["id"] for item in violations],
            "violationsByImpact": by_impact,
            "passes": len(passes),
            "incomplete": [{"id": item["id"], "impact": item["impact"], "reason": item.get("reason", "")} for item in incomplete],
            "inapplicable": len(inapplicable),
            "degraded": mode == "static",
            "reason": reason,
        }


def _static_audit(html: str, reason: str = "") -> dict[str, Any]:
    auditor = _Auditor(html)
    auditor.run_static()
    return auditor.summarize("melee-static-axe", "static", reason or "browser-runtime-unavailable")


def _browser_audit(html: str) -> dict[str, Any] | None:
    """Optional full axe-core run through Playwright; returns None if unavailable."""
    if not _AXE_JS.is_file():
        return None
    try:
        # Optional runtime: resolve dynamically so container dependency audits never
        # mistake it for a required import (production has no Playwright/Chromium).
        playwright_module = importlib.import_module("playwright.sync_api")
        sync_playwright = playwright_module.sync_playwright
    except Exception:
        return None
    executable = os.environ.get("MELEE_CHROMIUM") or None
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True,
                executable_path=executable,
                args=["--no-sandbox", "--disable-gpu"],
            )
            context = browser.new_context(offline=True, java_script_enabled=True)
            page = context.new_page()
            # Never let submitted markup navigate or talk to the network.
            page.route("**/*", lambda route: route.abort())
            page.set_content(html, wait_until="domcontentloaded", timeout=15000)
            page.add_script_tag(path=str(_AXE_JS))
            payload = page.evaluate(
                """async () => {
                    const res = await window.axe.run(document, {
                      resultTypes: ['violations', 'passes', 'incomplete', 'inapplicable'],
                      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] }
                    });
                    return {
                      violations: res.violations.map(v => ({
                        id: v.id, impact: v.impact || 'moderate', help: v.help || v.id,
                        nodes: (v.nodes || []).slice(0, 6).map(n => ({
                          target: (n.target && n.target.join(' ')) || '', summary: (n.failureSummary || '').slice(0, 240)
                        })),
                        count: (v.nodes || []).length
                      })),
                      passes: res.passes.length,
                      incomplete: res.incomplete.map(i => ({ id: i.id, impact: i.impact || 'moderate', reason: 'axe-needs-review' })),
                      inapplicable: res.inapplicable.length,
                    };
                }"""
            )
            browser.close()
    except Exception:
        return None
    catalog = rule_catalog()
    violations = []
    for item in payload.get("violations") or []:
        meta = catalog.get(item["id"], {})
        violations.append({
            "id": item["id"],
            "impact": item.get("impact") or meta.get("impact") or "moderate",
            "help": item.get("help") or meta.get("help") or item["id"],
            "status": "violation",
            "count": int(item.get("count") or len(item.get("nodes") or [])),
            "nodes": item.get("nodes") or [],
        })
    order = {impact: index for index, impact in enumerate(IMPACT_ORDER)}
    violations.sort(key=lambda item: (order.get(item["impact"], 9), item["id"]))
    incomplete = payload.get("incomplete") or []
    # axe does not hand back per-rule passes count weights; approximate weight by counting catalog rules that are neither violations nor incomplete nor inapplicable.
    passed_rules = max(0, len(catalog) - len(violations) - len(incomplete) - int(payload.get("inapplicable") or 0))
    passed_weight = 0
    for rule_id, meta in catalog.items():
        if any(v["id"] == rule_id for v in violations) or any(i["id"] == rule_id for i in incomplete):
            continue
        passed_weight += IMPACT_WEIGHT.get(meta.get("impact") or "moderate", 3)
    failed_weight = sum(IMPACT_WEIGHT.get(v["impact"], 3) for v in violations)
    total_weight = passed_weight + failed_weight
    score = int(round(100 * passed_weight / total_weight)) if total_weight else 0
    penalty = round(sum(IMPACT_PENALTY.get(v["impact"], 0.7) for v in violations), 2)
    return {
        "engine": "axe-core-browser",
        "mode": "browser",
        "axeVersion": VERSION,
        "score": score,
        "penalty": penalty,
        "violations": violations,
        "violationIds": [item["id"] for item in violations],
        "violationsByImpact": {impact: sum(1 for item in violations if item["impact"] == impact) for impact in IMPACT_ORDER},
        "passes": int(payload.get("passes") or passed_rules),
        "incomplete": [{"id": item["id"], "impact": item.get("impact") or "moderate", "reason": item.get("reason") or "axe-needs-review"} for item in incomplete],
        "inapplicable": int(payload.get("inapplicable") or 0),
        "degraded": False,
        "reason": "",
    }


def audit_accessibility(html: str, mode: str | None = None) -> dict[str, Any]:
    """Run the objective accessibility audit; browser mode degrades explicitly."""
    requested = (mode or os.environ.get("MELEE_A11Y_MODE") or ("browser" if os.environ.get("MELEE_A11Y_BROWSER") == "1" else "static")).lower()
    if requested == "browser":
        result = _browser_audit(html)
        if result is not None:
            return result
        return _static_audit(html, reason="browser-runtime-unavailable")
    return _static_audit(html, reason="static-mode-configured" if requested == "static" else "unknown-mode-degraded")


# Rules this engine can decide without a browser; exported for documentation/tests.
STATIC_RULE_IDS = sorted(
    {
        "image-alt", "input-image-alt", "area-alt", "svg-img-alt", "object-alt", "role-img-alt",
        "button-name", "link-name", "label", "select-name", "form-field-multiple-labels",
        "frame-title", "label-title-only", "html-has-lang", "html-lang-valid", "document-title",
        "meta-viewport", "landmark-one-main", "page-has-heading-one", "region", "landmark-unique",
        "landmark-banner-is-top-level", "landmark-main-is-top-level", "landmark-contentinfo-is-top-level",
        "landmark-complementary-is-top-level", "landmark-no-duplicate-banner",
        "landmark-no-duplicate-contentinfo", "landmark-no-duplicate-main", "heading-order",
        "empty-heading", "list", "listitem", "definition-list", "dlitem", "td-headers-attr",
        "th-has-data-cells", "duplicate-id", "duplicate-id-aria", "duplicate-id-active", "tabindex",
        "aria-hidden-body", "aria-hidden-focus", "aria-valid-attr", "aria-valid-attr-value",
        "aria-roles", "aria-deprecated-role", "video-caption", "bypass",
        "skip-link", "nested-interactive", "presentation-role-conflict", "accesskeys",
        *_NAME_RULE_ROLES.keys(),
    }
)

def audit_summary(audit: dict[str, Any]) -> dict[str, Any]:
    """Compact, replay-safe audit summary stored on submissions and event payloads."""
    return {
        "engine": audit.get("engine", "melee-static-axe"),
        "mode": audit.get("mode", "static"),
        "axeVersion": audit.get("axeVersion", VERSION),
        "degraded": bool(audit.get("degraded", True)),
        "reason": audit.get("reason", ""),
        "score": int(audit.get("score") or 0),
        "penalty": float(audit.get("penalty") or 0.0),
        "violationIds": list(audit.get("violationIds") or []),
        "violationsByImpact": dict(audit.get("violationsByImpact") or {}),
        "violations": [
            {
                "id": item.get("id", ""),
                "impact": item.get("impact", "moderate"),
                "help": item.get("help", ""),
                "count": int(item.get("count") or 0),
            }
            for item in audit.get("violations") or []
        ],
        "passes": int(audit.get("passes") or 0),
        "incompleteCount": len(audit.get("incomplete") or []),
        "inapplicable": int(audit.get("inapplicable") or 0),
    }

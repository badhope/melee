"""语言列表、回退规则与 Accept-Language 解析的唯一实现。

`request_lang`（HTTP 层）、`messages`（文案层）、二十问词表（内容层）
此前各有一套“en 开头算英文，否则中文”的判断，回退默认值还不一样。
"""

from __future__ import annotations

LANGS = ("en", "zh")
LANG_FALLBACK = "en"


def normalize_lang(value: object, *, default: str = LANG_FALLBACK) -> str:
    """把 `en-US` / `zh-Hans` / `EN` 收敛成 `en` / `zh`；未知值回退 default。"""
    text = str(value or "").strip().lower()
    if text.startswith("en"):
        return "en"
    if text.startswith("zh"):
        return "zh"
    return default


def parse_accept_language(header: str) -> str:
    """Pick the supported language with the highest q-value (ties keep order).

    Browsers/HTTP clients do not guarantee Accept-Language is sorted by weight:
    ``zh-CN;q=0.5, en;q=0.9`` must resolve to ``en``, and ``q=0`` explicitly
    excludes a language.
    """
    candidates: list[tuple[float, int, str]] = []
    for order, chunk in enumerate((header or "").split(",")):
        parts = [part.strip() for part in chunk.split(";")]
        code = normalize_lang(parts[0], default="")
        if code not in LANGS:
            continue
        quality = 1.0
        for param in parts[1:]:
            if param.lower().startswith("q="):
                try:
                    quality = float(param[2:].strip())
                except ValueError:
                    quality = 0.0
                break
        if not (0 < quality <= 1):
            continue
        candidates.append((-quality, order, code))
    if not candidates:
        return LANG_FALLBACK
    candidates.sort()
    return candidates[0][2]

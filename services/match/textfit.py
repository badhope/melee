"""文本折行：分享卡按字符数，视频/分享卡渲染按显示列宽。

两处都曾各写一份逐字符累加的循环；差别只在「中文算不算两列」和
「是否把换行压成空格」。这里把差异变成参数，宽度判定交给 ``wcwidth``，
排版结果保持一致（并正确处理组合字符与全角符号）。
"""

from __future__ import annotations

from wcwidth import wcwidth


def wrap_text(text: str, width: int, *, wide: bool = False, flatten: bool = False) -> list[str]:
    """按宽度折行。

    wide=True 时按显示列宽（CJK 算 2 列），否则按字符数；
    flatten=True 时先把换行压成空格，适合标题/单段文案。
    """
    source = str(text).replace("\n", " ") if flatten else text
    lines: list[str] = []
    current: list[str] = []
    used = 0
    threshold = width * 2 if wide else width
    for char in source:
        if wide:
            cell = wcwidth(char)
            width_here = cell if cell >= 0 else 1
        else:
            width_here = 1
        current.append(char)
        used += width_here
        if used >= threshold:
            lines.append("".join(current))
            current = []
            used = 0
    if current:
        lines.append("".join(current))
    return lines or [""]

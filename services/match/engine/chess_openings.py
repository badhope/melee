"""Chess Openings 的两回合开局表。

Kaggle Game Arena 的 Chess Openings 是"用 20 个热门人类两回合开局采样的国际象棋"：
对局在标准 Chess-v0 规则上进行，只是开局先走完一组白方+黑方的两 ply 常见着法，
再轮到白方正常落子。开局只由 seed 决定，不改棋子规则，也不引入随机性。
"""

from __future__ import annotations

from typing import Any

# 20 组合法且常见的人类两 ply 开局（UCI：白方着法、黑方应着）。
OPENINGS: list[dict[str, Any]] = [
    {"name": "Open Game", "moves": ["e2e4", "e7e5"]},
    {"name": "Sicilian Defence", "moves": ["e2e4", "c7c5"]},
    {"name": "French Defence", "moves": ["e2e4", "e7e6"]},
    {"name": "Caro-Kann Defence", "moves": ["e2e4", "c7c6"]},
    {"name": "Scandinavian Defence", "moves": ["e2e4", "d7d5"]},
    {"name": "Pirc Defence", "moves": ["e2e4", "d7d6"]},
    {"name": "Modern Defence", "moves": ["e2e4", "g7g6"]},
    {"name": "Alekhine Defence", "moves": ["e2e4", "g8f6"]},
    {"name": "Nimzowitsch Defence", "moves": ["e2e4", "b8c6"]},
    {"name": "Closed Game", "moves": ["d2d4", "d7d5"]},
    {"name": "Indian Defence", "moves": ["d2d4", "g8f6"]},
    {"name": "Dutch Defence", "moves": ["d2d4", "f7f5"]},
    {"name": "French-style d4", "moves": ["d2d4", "e7e6"]},
    {"name": "Benoni Defence", "moves": ["d2d4", "c7c5"]},
    {"name": "King's Indian-style", "moves": ["d2d4", "g7g6"]},
    {"name": "Old Indian-style", "moves": ["d2d4", "d7d6"]},
    {"name": "English, Reversed Sicilian", "moves": ["c2c4", "e7e5"]},
    {"name": "English, Symmetrical", "moves": ["c2c4", "c7c5"]},
    {"name": "Reti Opening", "moves": ["g1f3", "d7d5"]},
    {"name": "Reti, King's Indian-style", "moves": ["g1f3", "g8f6"]},
]


def opening_for(seed: int) -> dict[str, Any]:
    """按 seed 确定性地选一组两 ply 开局。"""
    return {
        "name": OPENINGS[int(seed) % len(OPENINGS)]["name"],
        "moves": list(OPENINGS[int(seed) % len(OPENINGS)]["moves"]),
    }

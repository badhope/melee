"""赛制注册表：一处决定"有哪些游戏可玩"。

两个来源：
- 内置：自己写的确定性引擎（目前是 twenty-questions）。
- 适配：TextArena 的确定性环境（没装 textarena 时不注册，服务照常启动）。

API 层只认这个注册表，不直接 import 具体引擎。
"""

from __future__ import annotations

from typing import Any, Callable

from . import textarena_adapter
from .avalon import Avalon
from .bargaining import Bargaining
from .base import Game
from .catan import Catan
from .clobber import Clobber
from .codenames import Codenames
from .coin_game import CoinGame
from .coup import Coup
from .dark_hex import DarkHex
from .diplomacy import Diplomacy
from .dots_and_boxes import DotsAndBoxes
from .five_in_a_row import FiveInARow
from .go import Go
from .nine_mens_morris import NineMensMorris
from .stratego import Stratego
from .tak import Tak
from .twenty_questions import OPTIONS as TQ_OPTIONS
from .twenty_questions import TwentyQuestions
from .web_coding import WebCoding
from .word_art import WordArt
from .word_association import WordAssociation

_REGISTRY: dict[str, Callable[[], Game]] = {
    "twenty-questions": TwentyQuestions,
    "codenames": Codenames,
    # 1.17.0 Benchmark 竞技场第三批：纯内置确定性引擎，不依赖 TextArena。
    "dots-and-boxes": DotsAndBoxes,
    "nine-mens-morris": NineMensMorris,
    "tak": Tak,
    # 1.18.0 Benchmark 竞技场第四批：Clobber 与五子连珠（Chess Openings 走 TextArena 适配器）
    "clobber": Clobber,
    "five-in-a-row": FiveInARow,
    # 1.19.0 非棋类专场：政变 Coup（3–6 人隐藏身份 bluffing）
    "coup": Coup,
    # 2.0 flagship creative benchmark: same prompt, different models, live web previews
    "web-coding": WebCoding,
    # 2.17.0 Benchmark Arena completion: every planned benchmark now has a native deterministic engine.
    "go": Go,
    "dark-hex": DarkHex,
    "bargaining": Bargaining,
    "word-association": WordAssociation,
    "word-art": WordArt,
    "coin-game": CoinGame,
    "stratego": Stratego,
    "catan": Catan,
    "diplomacy": Diplomacy,
    "avalon": Avalon,
}

_NEW_META: dict[str, dict[str, Any]] = {
    "go": {"label": "围棋", "players": [2, 2], "family": "strategy", "benchmark": "Kaggle Game Arena"},
    "dark-hex": {"label": "Dark Hex", "players": [2, 2], "family": "imperfect-info", "benchmark": "Kaggle Game Arena"},
    "bargaining": {"label": "议价 Bargaining", "players": [2, 2], "family": "negotiation", "benchmark": "Kaggle Game Arena"},
    "word-association": {"label": "联想词", "players": [4, 4], "family": "word", "benchmark": "Kaggle Game Arena"},
    "word-art": {"label": "ASCII 画猜", "players": [4, 4], "family": "word", "benchmark": "Kaggle Game Arena"},
    "coin-game": {"label": "金币协作", "players": [4, 4], "family": "coordination", "benchmark": "Kaggle Game Arena"},
    "stratego": {"label": "Stratego", "players": [2, 2], "family": "imperfect-info", "benchmark": "TextArena"},
    "catan": {"label": "卡坦岛", "players": [2, 4], "family": "strategy", "benchmark": "TextArena"},
    "diplomacy": {"label": "外交 Diplomacy", "players": [2, 4], "family": "negotiation", "benchmark": "Classic tabletop"},
    "avalon": {"label": "阿瓦隆", "players": [5, 6], "family": "social", "benchmark": "Classic tabletop"},
}


def _register_textarena() -> None:
    """注册 TextArena 环境；每个都先实测 ta.make，失败的不注册。

    is_available 只证明顶层包能 import；TextArena 的 env 是运行时动态
    装配的（打包环境里可能缺子模块），所以注册动作本身就是探测——
    宁可少报一个赛制，也不能让用户建了一场注定跑不了的比赛。
    """
    if not textarena_adapter.is_available():
        return
    for game_id in textarena_adapter.SUPPORTED:
        if textarena_adapter.env_buildable(game_id):
            _REGISTRY[game_id] = lambda gid=game_id: textarena_adapter.build(gid)


_register_textarena()


def available() -> list[str]:
    return sorted(_REGISTRY)


def get(game_id: str) -> Game:
    if game_id not in _REGISTRY:
        raise KeyError(game_id)
    return _REGISTRY[game_id]()


def player_range(game_id: str) -> tuple[int, int]:
    """该赛制允许的人数区间。

    内置赛制默认 2 人；TextArena 的从它的 SUPPORTED 表读。
    """
    if game_id in textarena_adapter.SUPPORTED:
        return tuple(textarena_adapter.SUPPORTED[game_id]["players"])  # type: ignore[return-value]
    game = _REGISTRY.get(game_id)
    if game is not None and hasattr(game, "player_range"):
        return tuple(game.player_range)  # type: ignore[return-value]
    return (2, 2)


def catalog() -> list[dict[str, Any]]:
    """给前端与 API 的赛制清单。"""
    out: list[dict[str, Any]] = []
    for game_id in available():
        if game_id in _NEW_META:
            meta = _NEW_META[game_id]
            out.append(
                {
                    "gameId": game_id,
                    "label": meta["label"],
                    "players": list(meta["players"]),
                    "source": "builtin",
                    "benchmark": meta["benchmark"],
                    "family": meta["family"],
                }
            )
        elif game_id in textarena_adapter.SUPPORTED:
            spec = textarena_adapter.SUPPORTED[game_id]
            out.append(
                {
                    "gameId": game_id,
                    "label": spec["label"],
                    "players": list(spec["players"]),
                    "source": "textarena",
                    "benchmark": spec.get("benchmark") or "TextArena",
                    "family": spec.get("family") or "board",
                }
            )
        elif game_id == "codenames":
            out.append(
                {
                    "gameId": game_id,
                    "label": "代号",
                    "players": [4, 4],
                    "source": "builtin",
                    "benchmark": "MindGames",
                    "family": "social",
                }
            )
        elif game_id == "dots-and-boxes":
            out.append(
                {
                    "gameId": game_id,
                    "label": "点格棋",
                    "players": [2, 2],
                    "source": "builtin",
                    "benchmark": "Kaggle Game Arena",
                    "family": "strategy",
                }
            )
        elif game_id == "nine-mens-morris":
            out.append(
                {
                    "gameId": game_id,
                    "label": "直棋",
                    "players": [2, 2],
                    "source": "builtin",
                    "benchmark": "Kaggle Game Arena",
                    "family": "strategy",
                }
            )
        elif game_id == "tak":
            out.append(
                {
                    "gameId": game_id,
                    "label": "Tak",
                    "players": [2, 2],
                    "source": "builtin",
                    "benchmark": "TextArena",
                    "family": "strategy",
                }
            )
        elif game_id == "clobber":
            out.append(
                {
                    "gameId": game_id,
                    "label": "Clobber",
                    "players": [2, 2],
                    "source": "builtin",
                    "benchmark": "Kaggle Game Arena",
                    "family": "strategy",
                }
            )
        elif game_id == "five-in-a-row":
            out.append(
                {
                    "gameId": game_id,
                    "label": "五子连珠",
                    "players": [2, 2],
                    "source": "builtin",
                    "benchmark": "Kaggle Game Arena",
                    "family": "strategy",
                }
            )
        elif game_id == "web-coding":
            out.append(
                {
                    "gameId": game_id,
                    "label": "Web Coding Arena",
                    "players": [2, 4],
                    "source": "builtin",
                    "benchmark": "Web Coding Arena",
                    "family": "creative",
                }
            )
        elif game_id == "coup":
            out.append(
                {
                    "gameId": game_id,
                    "label": "政变 Coup",
                    "players": [3, 6],
                    "source": "builtin",
                    "benchmark": "Classic tabletop",
                    "family": "bluffing",
                }
            )
        else:
            out.append(
                {
                    "gameId": game_id,
                    "label": "二十问",
                    "players": [2, 2],
                    "source": "builtin",
                    "benchmark": "TextArena",
                    "family": "deduction",
                    "maxQuestions": TQ_OPTIONS["maxQuestions"],
                }
            )
    return out

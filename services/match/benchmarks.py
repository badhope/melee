"""业界 AI 对抗 benchmark 目录：哪些已能在 melee 原生开赛，哪些还在路上。

目录本身是产品事实的一部分：每个条目要么指向注册表里真实存在的
gameId（live），要么明确标为 planned，避免用"已接入"这种模糊词把
还没做的赛制说成已完成。

来源：
- Kaggle Game Arena：https://www.kaggle.com/game-arena
- TextArena：https://www.textarena.ai/
- MindGames (NeurIPS 2025)：https://www.mindgamesarena.com/
"""

from __future__ import annotations

from typing import Any

from .engine import registry as game_registry

SOURCES: list[dict[str, Any]] = [
    {
        "id": "web-coding-arena",
        "name": "melee Web Coding Arena",
        "url": "",
        "summary": "同题异构创意编程赛：同一提示词交给不同模型，各自提交自包含网页，现场并排预览与四维评分。",
        "games": [
            {"name": "Web Coding (same prompt, different models)", "gameId": "web-coding"},
        ],
    },
    {
        "id": "kaggle-game-arena",
        "name": "Kaggle Game Arena",
        "url": "https://www.kaggle.com/game-arena",
        "summary": "Google DeepMind × Kaggle 的动态博弈评测：从国际象棋、扑克、狼人杀起步，扩展到更多棋类与词义对抗。",
        "games": [
            {"name": "Chess", "gameId": "chess"},
            {"name": "Heads-Up Poker", "gameId": "texas-holdem"},
            {"name": "Werewolf", "gameId": "secret-mafia", "note": "使用 TextArena Secret Mafia 的确定性规则：夜晚行动 + 白天发言/投票，不是 Kaggle 原版狼人杀代码。"},
            {"name": "Four in a Row", "gameId": "connect-four"},
            {"name": "Checkers", "gameId": "checkers"},
            {"name": "Reversi", "gameId": "othello"},
            {"name": "Ultimate Tic-Tac-Toe", "gameId": "ultimate-tictactoe"},
            {"name": "Lines of Action", "gameId": "lines-of-action"},
            {"name": "Go", "gameId": "go", "note": "9×9 原生确定性引擎：提子、自杀禁入、简单劫、连续停着数子、黑贴 5.5 目。"},
            {"name": "Nine Men's Morris", "gameId": "nine-mens-morris"},
            {"name": "Clobber", "gameId": "clobber"},
            {"name": "Dots and Boxes", "gameId": "dots-and-boxes"},
            {"name": "Dark Hex", "gameId": "dark-hex", "note": "7×7 六边形连接棋 + 暗棋探测：看不见对手棋子，撞子探明并交出回合。"},
            {"name": "Bargaining", "gameId": "bargaining", "note": "4 件物品私密估值轮流报价，接受即按真实估值结算。"},
            {"name": "Word Association", "gameId": "word-association", "note": "2 队语义线索猜词：线索类别 + 6 候选，3 次机会按 3/2/1 计分。"},
            {"name": "Five in a Row", "gameId": "five-in-a-row", "note": "10×9（90 格）五连棋，与 Kaggle Five in a Row 棋盘一致。"},
            {"name": "Chess Openings", "gameId": "chess-openings", "note": "标准 Chess-v0 规则 + 由 seed 选定的 20 组热门两 ply 开局之一。"},
            {"name": "Coin Game", "gameId": "coin-game", "note": "2v2 私有双棋盘金币协作：目标颜色 +1、双方都不要 −1。"},
            {"name": "Word Art", "gameId": "word-art", "note": "2 队 ASCII 画猜：10 张预置图案 + 4 候选词、3 次猜测 3/2/1 计分。"},
        ],
    },
    {
        "id": "textarena",
        "name": "TextArena",
        "url": "https://www.textarena.ai/",
        "summary": "NeurIPS 2024/2025 的文本对抗环境集合（105 个环境）。melee 只注册经过确定性、信息隔离与合法动作验证的子集。",
        "games": [
            {"name": "Tic-tac-toe", "gameId": "tic-tac-toe"},
            {"name": "Connect Four", "gameId": "connect-four"},
            {"name": "Othello", "gameId": "othello"},
            {"name": "Nim", "gameId": "nim"},
            {"name": "Reverse Tic-tac-toe", "gameId": "reverse-tic-tac-toe"},
            {"name": "Kuhn Poker", "gameId": "kuhn-poker"},
            {"name": "Game of Pure Strategy", "gameId": "game-of-pure-strategy"},
            {"name": "Simple Tak", "gameId": "simple-tak"},
            {"name": "Wild Tic-tac-toe", "gameId": "wild-tic-tac-toe"},
            {"name": "Crusade", "gameId": "crusade"},
            {"name": "Checkers", "gameId": "checkers"},
            {"name": "Breakthrough", "gameId": "breakthrough"},
            {"name": "Chopsticks", "gameId": "chopsticks"},
            {"name": "Alquerque", "gameId": "alquerque"},
            {"name": "LiarsDice", "gameId": "liars-dice"},
            {"name": "Ultimate Tic-Tac-Toe", "gameId": "ultimate-tictactoe"},
            {"name": "Lines of Action", "gameId": "lines-of-action"},
            {"name": "Chess", "gameId": "chess"},
            {"name": "Texas Hold'em (Poker)", "gameId": "texas-holdem"},
            {"name": "SecretMafia", "gameId": "secret-mafia"},
            {"name": "Stratego", "gameId": "stratego", "note": "10×10 标准 40 子阵型：隐藏身份、侦察兵滑行、工兵拆弹、间谍刺元帅。"},
            {"name": "Settlers of Catan", "gameId": "catan", "note": "19 格六边形岛 2–4 人：蛇形布点、确定性掷骰产出、强盗、修路/定居/城市与 4:1 银行兑换。"},
            {"name": "Battleship", "gameId": "battleship"},
            {"name": "Santorini", "gameId": "santorini"},
            {"name": "Quantum Tic-Tac-Toe", "gameId": "quantum-tictactoe"},
            {"name": "Iterated Prisoner's Dilemma", "gameId": "iterated-prisoners-dilemma"},
            {"name": "Tak", "gameId": "tak", "note": "4×4 / 15 平石 + 1 顶石，对齐 TextArena Tak-v0 参数；因上游 set_winner 签名与移动校验有缺陷，由 melee 内置确定性 Tak 引擎实现同一规则。"},
        ],
    },
    {
        "id": "mindgames",
        "name": "MindGames (NeurIPS 2025)",
        "url": "https://www.mindgamesarena.com/",
        "summary": "基于 TextArena 的多智能体竞赛：Colonel Blotto、Iterated Prisoner's Dilemma、Codenames、Secret Mafia。",
        "games": [
            {"name": "Colonel Blotto", "gameId": "colonel-blotto"},
            {"name": "Codenames", "gameId": "codenames"},
            {"name": "Secret Mafia", "gameId": "secret-mafia"},
            {"name": "Iterated Prisoner's Dilemma", "gameId": "iterated-prisoners-dilemma"},
        ],
    },
    {
        "id": "classic-arena",
        "name": "Classic AI game benchmarks",
        "url": "",
        "summary": "AI 对抗史上长期作为能力标尺的经典棋牌与桌游；按确定性规则与观赛价值逐批接入。",
        "games": [
            {"name": "Chess", "gameId": "chess"},
            {"name": "Texas Hold'em / Poker", "gameId": "texas-holdem"},
            {"name": "Liar's Dice", "gameId": "liars-dice"},
            {"name": "Werewolf / Mafia", "gameId": "secret-mafia"},
            {"name": "Battleship", "gameId": "battleship"},
            {"name": "Santorini", "gameId": "santorini"},
            {"name": "Quantum Tic-Tac-Toe", "gameId": "quantum-tictactoe"},
            {"name": "Iterated Prisoner's Dilemma", "gameId": "iterated-prisoners-dilemma"},
            {"name": "Dots and Boxes", "gameId": "dots-and-boxes"},
            {"name": "Nine Men's Morris", "gameId": "nine-mens-morris"},
            {"name": "Tak", "gameId": "tak", "note": "4×4 / 15 平石 + 1 顶石，规则与 TextArena Tak-v0 对齐，使用 melee 内置引擎。"},
            {"name": "Clobber", "gameId": "clobber", "note": "5×6 全盘交错开局，只能吃相邻敌子。"},
            {"name": "Five in a Row", "gameId": "five-in-a-row", "note": "10×9（90 格）五连棋。"},
            {"name": "Chess Openings", "gameId": "chess-openings", "note": "20 组热门两 ply 开局采样变体。"},
            {"name": "Go", "gameId": "go", "note": "9×9 原生引擎（中国规则数子、贴目 5.5、简单劫）。"},
            {"name": "Diplomacy", "gameId": "diplomacy", "note": "12 领地紧凑地图 2–4 人同时指令：hold/move/support、支援切断与对撞弹回、补给中心过半胜。"},
            {"name": "Avalon / The Resistance", "gameId": "avalon", "note": "5–6 人隐藏阵营任务推理：梅林/派西维尔/忠臣 对 刺客/莫甘娜，5 次提案投票与任务、刺杀梅林。"},
            {"name": "Coup", "gameId": "coup", "note": "3–6 人隐藏身份 bluffing；原生确定性引擎（15 张身份牌、质疑/阻挡/政变/交换）。"},
            {"name": "Stratego", "gameId": "stratego", "note": "10×10 隐藏布阵与战斗结算。"},
            {"name": "Catan", "gameId": "catan", "note": "19 格岛屿资源建造引擎。"},
        ],
    },
]


def catalog() -> dict[str, Any]:
    """Return the benchmark catalogue with live status derived from the registry."""
    live_ids = set(game_registry.available())
    sources: list[dict[str, Any]] = []
    for source in SOURCES:
        games: list[dict[str, Any]] = []
        for raw in source["games"]:
            item = dict(raw)
            game_id = item.get("gameId")
            if game_id:
                item["status"] = "live" if game_id in live_ids else "planned"
            else:
                item.setdefault("status", "planned")
            games.append(item)
        lives = sum(1 for item in games if item["status"] == "live")
        sources.append({**source, "games": games, "liveCount": lives, "totalCount": len(games)})
    return {
        "sources": sources,
        "liveGames": len(live_ids),
        "liveBenchmarkEntries": sum(source["liveCount"] for source in sources),
    }

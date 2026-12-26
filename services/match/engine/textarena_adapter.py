"""TextArena 适配器：把上游的确定性游戏接成我们的 `Game` 协议。

为什么值得接：我们只有 1 个赛制，TextArena 有 110 个游戏环境。
其中一批是**纯确定性**的（TicTacToe / ConnectFour / Othello / Nim / Mastermind
/ GuessWho / Blackjack 等），判定由代码完成，不需要 LLM 主持，正好对上
"判定必须可复现"这条硬约束。

设计要点（都是实测踩出来的，不是照抄文档）：

1. **合法性只能靠状态比对判断**。实测：非法动作时 `env.step` 不抛异常、
   不返回错误、`error_count` 也不变，只是静默忽略并把棋盘留在原状。
   所以适配器在调用前后各深拷贝一次 `game_state` 与当前玩家，两者都没变
   即判为非法。
2. **state 是可变对象**。上游的 `step` 就地修改，这与我们的"纯函数"约定冲突。
   适配器每次 `apply` 都 `deepcopy` 一份新 state 存进去，调用方拿到的旧 state
   永远不会被改。
3. **观察是 (message, type) 元组列表**，直接拼成文本给模型看即可。
4. **textarena 是可选依赖**。没装就整个模块不可用，服务照常启动；
   装了才注册这些赛制。
"""

from __future__ import annotations

import copy
import enum
import random
import re
from dataclasses import dataclass
from typing import Any

from . import textarena_legal
from .base import AppliedEffect, Move, MoveResult, PlayerId, ensure_turn, legal_result
from .chess_openings import opening_for
from .connect_four import columns_from_board
from .observations import says_no_moves

# 兼容旧测试/旧调用方的私有名；实现在新模块里。
_columns_from_board = columns_from_board
_says_no_moves = says_no_moves

try:  # 可选依赖：没装 textarena 时本模块仍可导入，只是 is_available() 为 False
    import textarena as ta

    _TEXTARENA_IMPORTED = True
    _IMPORT_ERROR: str | None = None
except Exception as exc:  # noqa: BLE001 - 任何导入失败都视为不可用
    ta = None  # type: ignore[assignment]
    _TEXTARENA_IMPORTED = False
    _IMPORT_ERROR = str(exc)


def is_available() -> bool:
    return _TEXTARENA_IMPORTED


def env_buildable(game_id: str) -> bool:
    """实测一次 ta.make(env_id)：动态装配失败就视为不可用。"""
    if not _TEXTARENA_IMPORTED:
        return False
    env_id = SUPPORTED.get(game_id, {}).get("env")
    if not env_id:
        return False
    try:
        ta.make(env_id=env_id, **(SUPPORTED.get(game_id, {}).get("envKwargs") or {}))
        return True
    except Exception:  # noqa: BLE001 - 任何装配失败都等于"这个赛制不可用"
        return False


def import_error() -> str | None:
    return _IMPORT_ERROR


# 首批接入：确定性、动作简单、观赏性够。
# key 是我们的 game_id，value 是 TextArena 的 env_id。
# 只收"重置时不需要 LLM 主持人"的环境。这条是实测出来的，不是看文档判断的：
#   Mastermind → 单人游戏（num_players 必须 1），不能当双人对局
#   GuessWho   → 重置时要 OPENROUTER_API_KEY（内部起 LLM 主持人），违反确定性
# 想加新赛制，先跑 `python -m services.match.engine.textarena_probe <env_id>` 验证。
SUPPORTED: dict[str, dict[str, Any]] = {
    "tic-tac-toe": {
        "env": "TicTacToe-v0",
        "label": "井字棋",
        "players": (2, 2),
        "actionHint": "一个格子编号，例如 [4]",
    },
    "connect-four": {
        "env": "ConnectFour-v0",
        "label": "四子棋",
        "players": (2, 2),
        "actionHint": "一列编号，例如 [3]",
    },
    "othello": {
        "env": "Othello-v0",
        "label": "黑白棋",
        "players": (2, 2),
        "actionHint": "行列坐标，例如 [2,3]",
    },
    "nim": {
        "env": "Nim-v0",
        "label": "取石子",
        "players": (2, 2),
        "actionHint": "堆号与数量，例如 [1 2]",
    },
    # 以下三个由 `textarena_probe` 全量扫描后逐个人工复核：双人、无需 LLM 主持、
    # 合法动作直接出现在观察里（Available Moves / 手牌列表）。每种用 5 个种子
    # 连跑均能正常终局，解说与镜头走通用 action 分支。
    "reverse-tic-tac-toe": {
        "env": "ReverseTicTacToe-v0",
        "label": "反井字棋",
        "players": (2, 2),
        "actionHint": "一个格子编号，例如 [4]",
    },
    "kuhn-poker": {
        "env": "KuhnPoker-v0",
        "label": "库恩扑克",
        "players": (2, 2),
        "actionHint": "下注动作，例如 [check]",
        # 隐藏信息裁剪表（公平性契约，见 _safe_game_state）：
        #   own = 观察里只保留 viewer 自己那份，公开状态里整个删掉。
        # 上游把双方的牌都放进 game_state；观察文本虽只报自己的牌，
        # 但自定义选手若读 observation["gameState"] 就能偷看对手手牌。
        "hidden": {"player_cards": "own"},
    },
    "game-of-pure-strategy": {
        "env": "GameOfPureStrategy-v0",
        "label": "纯策略博弈",
        "players": (2, 2),
        "actionHint": "一张手牌，例如 [Q]",
        # player_hands：双方手牌。own = 只看自己的。
        # pending_bids：本轮已提交的秘密出牌——**必须 own**，否则后手能看到
        # 先手的暗牌再针对性出牌，整个赛制的竞技性直接归零（实测复现）。
        # prize_deck：未来 13 轮的奖品顺序——**必须隐藏**，
        # 否则双方都能提前知道每轮奖品，赛制的信息结构等于不存在。
        "hidden": {"player_hands": "own", "pending_bids": "own", "prize_deck": "none"},
        # 秘密出牌赛制：history 里只能记"某人出了一张牌"，不能记是哪张。
        "hideHistoryValue": True,
    },
    # 以下三个由 105 个环境的全量实跑扫描筛出：每种用 5 个种子跑满整局、
    # 零犯规、正常分出胜负，且观察里直接带 Available Moves 列表。
    # 排除项示例：Chess-v0 在 200 步上限内不终局（缺少和棋/重复局面判定）；
    # HighSociety-v0 平局重拍时观察里没有可选动作（上游缺 Rebid 提示）；
    # 其余 90+ 个环境在 reset 阶段就需要 LLM 主持或单人。
    "simple-tak": {
        "env": "SimpleTak-v0",
        "label": "Simple Tak",
        "players": (2, 2),
        "actionHint": "一个空格编号，例如 [5]",
    },
    "wild-tic-tac-toe": {
        "env": "WildTicTacToe-v0",
        "label": "狂野井字棋",
        "players": (2, 2),
        "actionHint": "棋子与格子，例如 [X 4]",
    },
    "crusade": {
        "env": "Crusade-v0",
        "label": "十字军",
        "players": (2, 2),
        "actionHint": "起点与终点，例如 [a2 b4]",
    },
    # 以下四个由 1.12.0 接入：`textarena_probe` 的"观察里必须带动作编号"检查
    # 对它们不成立（观察里没有动作列表），逐个人工复核了规则、状态结构与
    # 终局条件，合法动作由 textarena_legal 的精确枚举器提供（见该模块注释）。
    # 每种用 20+ 个种子在随机/贪心/字典序三种走法下实跑：零非法、零卡死。
    "checkers": {
        "env": "Checkers-v0",
        "label": "西洋跳棋",
        "players": (2, 2),
        "actionHint": "起点与终点，例如 [2 1 3 2]",
    },
    "breakthrough": {
        "env": "Breakthrough-v0",
        "label": "突破棋",
        "players": (2, 2),
        "actionHint": "起点与终点，例如 [a2a3]",
    },
    "chopsticks": {
        "env": "Chopsticks-v0",
        "label": "手指棋",
        "players": (2, 2),
        "actionHint": "攻击 [attack 0 1] 或分拆 [split 1 2]",
    },
    "alquerque": {
        "env": "Alquerque-v0",
        "label": "阿尔克棋",
        "players": (2, 2),
        "actionHint": "起点与终点，例如 [a2 a3]",
    },
    # ---- 1.14.0 Benchmark Arena：业界知名对抗 benchmark 的确定性赛制 ----
    # 来源：Kaggle Game Arena（Chess / Poker / Werewolf）、MindGames（Colonel
    # Blotto）、以及 TextArena 里长期被用作 LLM 对抗评测的经典棋牌。
    "chess": {
        "env": "Chess-v0",
        "label": "国际象棋",
        "maxTurns": 360,
        "players": (2, 2),
        "actionHint": "UCI 坐标，例如 [e2e4]",
        "envKwargs": {"max_turns": 150},
        "benchmark": "Kaggle Game Arena",
        "family": "perfect-info",
    },
    "chess-openings": {
        "env": "Chess-v0",
        "label": "开局国际象棋",
        "maxTurns": 360,
        "players": (2, 2),
        "actionHint": "UCI 坐标，例如 [e2e4]",
        "envKwargs": {"max_turns": 150},
        "benchmark": "Kaggle Game Arena",
        "family": "perfect-info",
    },
    "texas-holdem": {
        "env": "Poker-v0",
        "label": "德州扑克",
        "maxTurns": 400,
        "players": (2, 4),
        "actionHint": "弃牌 [Fold]、跟注 [Call]、过牌 [Check]、下注 [Bet N]、加注 [Raise N]",
        "hidden": {"player_hands": "own", "community_cards": "drop"},
        "benchmark": "Kaggle Game Arena",
        "family": "imperfect-info",
    },
    "liars-dice": {
        "env": "LiarsDice-v0",
        "label": "吹牛骰",
        "maxTurns": 300,
        "players": (2, 4),
        "actionHint": "叫价 [Bid: 数量, 点数] 或开骰 [Call]",
        "hidden": {"dice_rolls": "own"},
        "benchmark": "TextArena",
        "family": "bluffing",
    },
    "ultimate-tictactoe": {
        "env": "UltimateTicTacToe-v0",
        "label": "终极井字棋",
        "maxTurns": 200,
        "players": (2, 2),
        "actionHint": "两个 0–8 的数字，例如 [4,3]",
        "benchmark": "Kaggle Game Arena",
        "family": "strategy",
    },
    "lines-of-action": {
        "env": "LinesOfAction-v0",
        "label": "行动连线",
        "maxTurns": 360,
        "players": (2, 2),
        "actionHint": "起点与终点，例如 [b1b3]",
        "benchmark": "Kaggle Game Arena",
        "family": "strategy",
    },
    "secret-mafia": {
        "env": "SecretMafia-v0",
        "label": "秘密黑手党",
        "maxTurns": 300,
        "players": (6, 8),
        "actionHint": "夜晚/投票用 [玩家编号]，白天讨论直接写发言",
        "envKwargs": {"discussion_rounds": 2},
        "hidden": {"player_roles": "own", "votes": "drop", "pending_elimination": "drop"},
        "benchmark": "Kaggle Game Arena",
        "family": "social-deduction",
    },
    "colonel-blotto": {
        "env": "ColonelBlotto-v0",
        "label": "上校博弈",
        "maxTurns": 100,
        "players": (2, 2),
        "actionHint": "例如 [A7 B7 C6]，分配总和必须为 20",
        "envKwargs": {"num_rounds": 9},
        "hidden": {"fields": "drop", "player_states": "own"},
        "benchmark": "MindGames",
        "family": "game-theory",
    },    # ---- 1.15.0 Benchmark Arena 第二批：经典棋牌与博弈论 benchmark ----
    # 来源：TextArena 里长期被用于 LLM 对抗评测、且规则可确定性判定的环境。
    "battleship": {
        "env": "Battleship-v0",
        "label": "海战棋",
        "maxTurns": 260,
        "players": (2, 2),
        "actionHint": "还没打过的坐标，例如 [A5]",
        "envKwargs": {"grid_size": 10},
        "hidden": {"board": "own", "tracking_board": "own", "ship_placements": "own"},
        "benchmark": "TextArena",
        "family": "hidden-info",
    },
    "santorini": {
        "env": "SantoriniBaseFixed-v0",
        "label": "圣托里尼",
        "maxTurns": 200,
        "players": (2, 2),
        "actionHint": "工人+起点+落点+建造点，例如 [N1C2C1B1]",
        "benchmark": "TextArena",
        "family": "strategy",
    },
    "quantum-tictactoe": {
        "env": "QuantumTicTacToe-v0",
        "label": "量子井字棋",
        "maxTurns": 40,
        "players": (2, 2),
        "actionHint": "两个不同的格号，例如 [0,4]",
        "benchmark": "TextArena",
        "family": "strategy",
    },
    "iterated-prisoners-dilemma": {
        "env": "IteratedPrisonersDilemma-v0",
        "label": "重复囚徒困境",
        "maxTurns": 100,
        "players": (2, 2),
        "actionHint": "沟通阶段自由发言；决策阶段 [Cooperate] 或 [Defect]",
        "envKwargs": {"num_rounds": 10, "communication_turns": 1},
        "hidden": {"decisions": "own"},
        "benchmark": "TextArena",
        "family": "game-theory",
    },
}


@dataclass
class _Snapshot:
    game_state: dict[str, Any]
    current_player: int | None
    done: bool
    rewards: dict[int, float]
    fingerprint: Any = None


def _canonical(value: Any) -> Any:
    """把任意 game_state 变成可比较的规范结构。

    不能直接 `before.game_state == after.game_state`：Chess-v0 的棋盘是
    `chess.Board` 对象，两个深拷贝默认按身份比较永远不等——非法动作会被
    误判成"局面变了"。这里把对象转成 FEN、集合排序、字典按键排序。
    """
    if isinstance(value, dict):
        return tuple(sorted((str(k), _canonical(v)) for k, v in value.items()))
    if isinstance(value, (set, frozenset)):
        return tuple(sorted((_canonical(v) for v in value), key=repr))
    if isinstance(value, (list, tuple)):
        return tuple(_canonical(v) for v in value)
    fen = getattr(value, "fen", None)
    if callable(fen):
        try:
            return ("fen", str(fen()))
        except Exception:  # noqa: BLE001 - 非棋类对象没有可用 fen 就按值比较
            pass
    return value


def _state_fingerprint(game_state: Any) -> Any:
    return _canonical(game_state)


def _jsonable(value: Any) -> Any:
    """公共状态必须能 JSON 序列化：set → 排序列表，enum → 名称，棋盘 → FEN。"""
    if isinstance(value, enum.Enum):
        return value.name
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        return sorted((_jsonable(item) for item in value), key=str)
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    fen = getattr(value, "fen", None)
    if callable(fen):
        try:
            return str(fen())
        except Exception:  # noqa: BLE001
            pass
    return value


_CHESS_GLYPHS = {
    "P": "♙", "N": "♘", "B": "♗", "R": "♖", "Q": "♕", "K": "♔",
    "p": "♟", "n": "♞", "b": "♝", "r": "♜", "q": "♛", "k": "♚",
}


def _chess_board_grid(board: Any) -> list[list[str]]:
    """把 chess.Board 画成 8×8 的 Unicode 棋子网格（前端 3D/2D 共用）。"""
    grid: list[list[str]] = []
    for row in range(8):
        cells: list[str] = []
        for col in range(8):
            # python-chess 的方格编号：rank 0(第1横线) 在底部，索引 = rank*8 + file
            piece = board.piece_at((7 - row) * 8 + col) if hasattr(board, "piece_at") else None
            cells.append(_CHESS_GLYPHS.get(piece.symbol(), "") if piece is not None else "")
        grid.append(cells)
    return grid


def _flatten_ultimate_board(board: Any) -> list[list[str]]:
    """把 9 个 3×3 小棋盘拼成 9×9 大棋盘，供 2D/3D 网格直接渲染。"""
    if not isinstance(board, list) or len(board) != 9:
        return []
    rows: list[list[str]] = []
    for row in range(9):
        macro_row, micro_row = divmod(row, 3)
        line: list[str] = []
        for col in range(9):
            macro_col, micro_col = divmod(col, 3)
            macro_idx = macro_row * 3 + macro_col
            cell = ""
            try:
                cell = str(board[macro_idx][micro_row][micro_col] or "").strip()
            except (IndexError, TypeError):
                cell = ""
            line.append(cell)
        rows.append(line)
    return rows


_BATTLESHIP_SHIPS = {
    "A": "Aircraft Carrier",
    "B": "Battleship",
    "S": "Submarine",
    "D": "Destroyer",
    "P": "Patrol Boat",
}


def _seat_value(mapping: Any, seat: int) -> Any:
    """按席位取 dict 里的值；JSON 往返后整数键会变成字符串键。"""
    if not isinstance(mapping, dict):
        return None
    if seat in mapping:
        return mapping[seat]
    return mapping.get(str(seat))


def _battleship_summary(raw: dict[str, Any]) -> dict[str, Any]:
    """海战棋公开视图：只给双方已经落下的弹着点与沉没舰船，绝不提前亮舰队。

    waters[seat] 是 **seat 的水域**（对手打在 seat 身上的弹着点），
    直接取 tracking_board[1 - seat]（对手的射击记录）得到。
    未命中的格子保持 '~'，观战端无法从中还原未击中的舰船位置。
    """
    boards = raw.get("board") or {}
    tracking = raw.get("tracking_board") or {}
    size = 0
    for seat in (0, 1):
        board = _seat_value(boards, seat)
        if isinstance(board, list) and board and isinstance(board[0], list):
            size = len(board)
            break
    waters: list[Any] = []
    afloat: list[int] = []
    sunk: list[list[str]] = []
    for seat in (0, 1):
        board = _seat_value(boards, seat)
        incoming = _seat_value(tracking, 1 - seat)
        waters.append(_jsonable(incoming) if isinstance(incoming, list) else [])
        present: set[str] = set()
        if isinstance(board, list):
            for row in board:
                if isinstance(row, list):
                    for cell in row:
                        if isinstance(cell, str) and cell in _BATTLESHIP_SHIPS:
                            present.add(cell)
        sunk_names = [_BATTLESHIP_SHIPS[k] for k in _BATTLESHIP_SHIPS if k not in present]
        sunk.append(sunk_names)
        afloat.append(len(_BATTLESHIP_SHIPS) - len(sunk_names))
    return {"size": size, "waters": waters, "afloat": afloat, "sunk": sunk}


def _santorini_cells(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """把上游 [[(高度, (席位, 工人号)|None), …], …] 摊平成 25 个可渲染格子。"""
    board = raw.get("board")
    cells: list[dict[str, Any]] = []
    if not isinstance(board, list):
        return cells
    for row_index, row in enumerate(board):
        if not isinstance(row, list):
            continue
        for col_index, raw_cell in enumerate(row):
            height = 0
            worker: int | None = None
            worker_num: int | None = None
            if isinstance(raw_cell, (list, tuple)) and raw_cell:
                try:
                    height = int(raw_cell[0])
                except (TypeError, ValueError):
                    height = 0
                occupant = raw_cell[1] if len(raw_cell) > 1 else None
                if isinstance(occupant, (list, tuple)) and len(occupant) >= 2:
                    try:
                        worker = int(occupant[0])
                        worker_num = int(occupant[1])
                    except (TypeError, ValueError):
                        worker, worker_num = None, None
            cells.append(
                {
                    "row": row_index,
                    "col": col_index,
                    "height": height,
                    "worker": worker,
                    "workerNum": worker_num,
                }
            )
    return cells


def _quantum_cells(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """量子井字棋：9 个格子的经典子 + 幽灵子标签（O1 / X2 …）。"""
    board = raw.get("board")
    if not isinstance(board, list) or len(board) != 3:
        return []
    marks: dict[int, list[str]] = {index: [] for index in range(9)}
    superpositions = raw.get("superpositions") or {}
    if isinstance(superpositions, dict):
        for key, value in superpositions.items():
            if not isinstance(value, (list, tuple)) or len(value) < 3:
                continue
            try:
                player_id = int(value[0])
                first = value[1]
                second = value[2]
                a = first[0] * 3 + first[1] if isinstance(first, (list, tuple)) else int(first)
                b = second[0] * 3 + second[1] if isinstance(second, (list, tuple)) else int(second)
                move_no = int(key) + 1
            except (TypeError, ValueError, IndexError):
                continue
            label = f"{'X' if player_id == 1 else 'O'}{move_no}"
            for cell in (a, b):
                if 0 <= cell < 9:
                    marks[cell].append(label)
    cells: list[dict[str, Any]] = []
    for index in range(9):
        r, c = divmod(index, 3)
        row = board[r] if r < len(board) and isinstance(board[r], list) else []
        classic = row[c] if c < len(row) and row[c] is not None else ""
        cells.append({"index": index, "classic": str(classic), "marks": marks[index]})
    return cells


def _ipd_scores(mapping: Any) -> list[int]:
    out: list[int] = []
    for seat in (0, 1):
        try:
            out.append(int(_seat_value(mapping, seat) or 0))
        except (TypeError, ValueError):
            out.append(0)
    return out


def _ipd_decided(raw: dict[str, Any]) -> list[bool]:
    decisions = raw.get("decisions")
    if not isinstance(decisions, dict):
        return [False, False]
    return [_seat_value(decisions, seat) is not None for seat in (0, 1)]


def _snapshot(env: Any) -> _Snapshot:
    """抓一份可用于比较与判定的快照。

    实测：上游没有 `state.outcome`，终局结果在 `state.rewards`
    （`{player_id: 1|-1}`，胜者为 1，败者为 -1，平局全 0）。
    """
    state = env.state
    rewards = getattr(state, "rewards", None) or {}
    raw_state = copy.deepcopy(getattr(state, "game_state", {}))
    return _Snapshot(
        game_state=raw_state,
        current_player=getattr(state, "current_player_id", None),
        done=bool(getattr(state, "done", False)),
        rewards={int(k): v for k, v in rewards.items()} if isinstance(rewards, dict) else {},
        fingerprint=_state_fingerprint(raw_state),
    )


def _observations(env: Any) -> list[str]:
    """把上游的 (message, type) 列表拼成纯文本。"""
    raw = env.state.get_current_player_observation()
    if isinstance(raw, str):
        return [raw]
    parts: list[str] = []
    for item in raw or []:
        # 实测结构是 (from_id, message, observation_type) 三元组；
        # 早期版本取 item[0] 会拿到 -1，导致模型看到的是 "-1"。
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            parts.append(str(item[1]))
        elif isinstance(item, (list, tuple)) and len(item) == 1:
            parts.append(str(item[0]))
        else:
            parts.append(str(item))
    return parts


_BRACKET = re.compile(r"\[[^\[\]]*\]")
_MOVE_HINT = re.compile(r"(?:Available Moves|Valid moves|Valid targets|Available|available actions are|available actions|Valid actions are|Valid actions):\s*(.+)")


def _parse_available(observations: list[str]) -> list[str]:
    """从观察里解析可用动作。

    实测各赛制写法不同：井字棋/黑白棋/取石子带 `Available Moves: '[1]'`，
    四子棋只给棋盘。只看最后一条观察——历史里的动作已经不可用了。
    """
    latest = [str(item) for item in observations[-1:]]
    found = _dedupe(
        bracket
        for text in latest
        for hint in _MOVE_HINT.finditer(text)
        for bracket in _BRACKET.findall(hint.group(1))
    )
    if found:
        return found
    return _dedupe(
        bracket
        for text in latest
        for bracket in _BRACKET.findall(text)
        if re.fullmatch(r"\[[0-9\s,\.-]+\]", bracket)
    )


def _dedupe(values: Any) -> list[str]:
    """保序去重。"""
    return list(dict.fromkeys(values))


_FACE = {1: "A", 11: "J", 12: "Q", 13: "K"}


def _hand_moves(state: dict[str, Any], player: PlayerId) -> list[str]:
    """手牌类赛制：合法动作 = 自己手里尚未打出的牌。

    读的是**已裁剪过的** gameState（只含自己的那份），所以不会看到对手手牌；
    用一个短生命周期实例方法即可——这里做成模块函数，接收 state 与 player。
    """
    seats = state.get("seats") or state["players"]
    if player not in seats:
        return []
    seat = seats.index(player)
    hands = (state.get("gameState") or {}).get("player_hands")
    if not isinstance(hands, dict):
        return []
    hand = hands.get(seat) or hands.get(str(seat))
    if not isinstance(hand, list):
        return []
    out = []
    for value in hand:
        try:
            number = int(value)
        except (TypeError, ValueError):
            continue
        face = _FACE.get(number, str(number))
        out.append(f"[{face}]")
    return out


def _nim_moves(game_state: dict[str, Any]) -> list[str]:
    """取石子：枚举每堆可取的每一个数量。

    旧实现只给"每堆取 1 个"，模型回 `[0 2]`（从第 0 堆取 2 个，规则允许）
    时不在候选里，被当成格式犯规——真实模型联调时就是这么弃权的。
    """
    piles = game_state.get("piles") or []
    moves: list[str] = []
    for index, count in enumerate(piles):
        total = int(count or 0)
        for take in range(1, total + 1):
            moves.append(f"[{index} {take}]")
    return moves


def normalize_action(value: str) -> str | None:
    """把模型输出归一成上游要的 `[...]` 形式。

    每个赛制的动作语法不同（井字棋 `[4]`、黑白棋 `[2,3]`、取石子 `[1 2]`），
    所以这里**不做语义解析**，只做形式归一：
    - 已经带方括号 → 原样返回
    - 纯数字/坐标/空格分隔 → 套上括号
    真正的合法性由上游判定，不由我们猜。
    """
    text = (value or "").strip()
    if not text:
        return None
    # 已经带括号：原样交给上游。各赛制语法差异很大（[4] / [col 1] / [2,3]），
    # 这里不做语义判断，合法性由上游决定。
    if _BRACKET.fullmatch(text):
        return text
    if re.fullmatch(r"[0-9\s,\.-]+", text):
        return f"[{text}]"
    # 无括号的坐标/命令写法：突破棋与阿尔克棋的坐标、手指棋的 attack/split。
    # 与上面一样只补方括号、不判断语义，合法性仍由上游判定。
    lowered = text.lower()
    if re.fullmatch(r"[a-h][1-8][a-h][1-8]", lowered):
        return f"[{lowered}]"
    if re.fullmatch(r"[a-e][1-5]\s+[a-e][1-5]", lowered):
        return f"[{lowered}]"
    if re.fullmatch(r"(?:attack|split)\s+\d+\s+\d+", lowered):
        return f"[{lowered}]"
    # 跳过回合：上游对"无子可下"会自动 _handle_skip，这里只负责把动作送到。
    if text.lower() in {"[pass]", "pass", "[skip]", "skip"}:
        return "[pass]"
    return None


class TextArenaGame:
    """一个 TextArena 环境的 `Game` 适配。

    每个实例绑定一个 env_id；registry 里按 game_id 建实例。
    """

    def __init__(
        self,
        game_id: str,
        env_id: str,
        label: str,
        player_range: tuple[int, int],
        env_kwargs: dict[str, Any] | None = None,
        max_turns: int = 200,
    ) -> None:
        if not _TEXTARENA_IMPORTED:
            raise RuntimeError(f"未安装 textarena：{_IMPORT_ERROR}")
        self.game_id = game_id
        self.env_id = env_id
        self.label = label
        self.player_range = player_range
        self.env_kwargs = dict(env_kwargs or {})
        self.max_turns = int(max_turns or 200)

    # ---- Game 协议 ----

    def init(self, seed: int, players: list[PlayerId], config: dict[str, Any]) -> dict[str, Any]:
        low, high = self.player_range
        if not (low <= len(players) <= high):
            raise ValueError(f"{self.label} 需要 {low}–{high} 名选手，收到 {len(players)}")

        # 公平性：上游环境的先手永远坐在 0 号位（六个种子实测全部相同），
        # 直接把选手列表传进去，等于让 players[0] 永远执先——结构性偏袒。
        #
        # 做法：`players` 保持传入顺序不变（它是身份与持久化的事实），
        # 另存一份 `seats`（席位 → 选手）。谁坐 0 号位由 seed 决定，
        # 传入顺序不决定任何东西。只依赖 seed，重放天然可复现。
        seats = [players[(seed + index) % len(players)] for index in range(len(players))]

        env = ta.make(env_id=self.env_id, **self.env_kwargs)
        # 上游个别环境（Battleship 的布舰）用模块级 random 而不是 state.seed。
        # 只在本局 reset 期间用同一 seed 播种，再恢复全局状态：同 seed 必得
        # 同一开局，同时不污染进程里其它随机调用。
        rng_state = random.getstate()
        try:
            random.seed(seed)
            env.reset(num_players=len(players), seed=seed)
        finally:
            random.setstate(rng_state)
        opening: dict[str, Any] | None = None
        if self.game_id == "chess-openings":
            # Kaggle Chess Openings：先走完一组由 seed 选定的两 ply 热门开局，
            # 再让白方（当前玩家）正常落子；开局不计入本局手数与历史。
            opening = opening_for(seed)
            for uci in opening["moves"]:
                env.step(f"[{uci}]")
        snap = _snapshot(env)

        return {
            "seed": seed,
            "players": list(players),
            "seats": seats,
            "env": env,
            "gameState": snap.game_state,
            "finished": snap.done,
            "winner": None,
            "endReason": "",
            "opening": opening,
            "turnIndex": 0,
            "history": [],
            # 开局的观察同样一次性：reset 后立刻抓，别等 observe()。
            "observations": _observations(env),
        }

    @staticmethod
    def _phase_name(state: dict[str, Any]) -> str:
        raw = state.get("gameState") or {}
        phase = raw.get("phase") if isinstance(raw, dict) else None
        name = getattr(phase, "name", None) or str(phase or "")
        return name.split(".")[-1].upper()

    def _public_game_state(
        self,
        state: dict[str, Any],
        *,
        viewer_index: int | None = None,
        reveal: bool = False,
    ) -> dict[str, Any]:
        """观众/选手共用的安全状态：先按 hidden 表裁剪，再做 JSON 序列化。"""
        raw = state.get("gameState") or {}
        out = self._safe_game_state(state, viewer_index=viewer_index, reveal=reveal)
        if self.game_id in {"chess", "chess-openings"}:
            board = raw.get("board")
            if hasattr(board, "piece_at"):
                grid = _chess_board_grid(board)
            else:
                grid = out.get("board") if isinstance(out.get("board"), list) else []
            payload = {
                "board": grid,
                "fen": str(board.fen()) if hasattr(board, "fen") else str(out.get("fen") or ""),
                "valid_moves": str(out.get("valid_moves") or ""),
                "turn": "white" if getattr(board, "turn", True) else "black",
                "inCheck": bool(board.is_check()) if hasattr(board, "is_check") else False,
            }
            if self.game_id == "chess-openings":
                opening = state.get("opening") or {}
                payload["opening"] = str(opening.get("name") or "")
                payload["openingMoves"] = [str(m) for m in (opening.get("moves") or [])]
            return payload
        if self.game_id == "ultimate-tictactoe":
            return {
                "board": _flatten_ultimate_board(raw.get("board")),
                "macro_board": _jsonable(out.get("macro_board") or []),
                "next_micro_board": out.get("next_micro_board"),
            }
        if self.game_id == "battleship":
            summary = _battleship_summary(raw)
            if reveal:
                return {
                    **summary,
                    "boards": [_jsonable(_seat_value(raw.get("board"), seat) or []) for seat in (0, 1)],
                    "tracking_board": [_jsonable(_seat_value(raw.get("tracking_board"), seat) or []) for seat in (0, 1)],
                    "ship_placements": _jsonable(raw.get("ship_placements") or {}),
                }
            if viewer_index is None:
                return summary
            safe_view = _jsonable(self._safe_game_state(state, viewer_index=viewer_index, reveal=False))
            if not isinstance(safe_view, dict):
                safe_view = {}
            safe_view.update(summary)
            return safe_view
        if self.game_id == "santorini":
            return {
                "board": _jsonable(out.get("board")) if isinstance(out, dict) else [],
                "cells": _santorini_cells(raw),
                "valid_moves": _jsonable(out.get("valid_moves") or "") if isinstance(out, dict) else "",
            }
        if self.game_id == "quantum-tictactoe":
            board = raw.get("board")
            return {
                "board": _jsonable(board) if isinstance(board, list) else [],
                "cells": _quantum_cells(raw),
                "moveCount": len(raw.get("move_log") or []),
                "superpositions": _jsonable(out.get("superpositions") or {}) if isinstance(out, dict) else {},
            }
        if not isinstance(out, dict):
            return _jsonable(out) if isinstance(out, (list, tuple, set)) else {}
        safe = _jsonable(out)
        if self.game_id in {"texas-holdem", "secret-mafia"} and isinstance(safe, dict):
            # 上游内部字段（已裁剪的隐藏键）保持公开状态干净；阶段名单独给前端。
            safe["phase"] = self._phase_name(state)
        if self.game_id == "iterated-prisoners-dilemma" and isinstance(safe, dict):
            # 只公开"谁已经提交了决策"这个布尔值，不公开 pending 决策内容。
            # 双方都提交后由 apply() 写入 lastRound，观战端与复盘才能看到
            # 这一轮的真实选择（它是已结算的公开事实，不是待定秘密）。
            safe["decided"] = _ipd_decided(raw)
            if isinstance(state.get("lastRound"), dict):
                safe["lastRound"] = _jsonable(state["lastRound"])
        return safe

    def public_state(self, state: dict[str, Any]) -> dict[str, Any]:
        out = {
            # 观众视角：对局中隐藏信息一律裁掉——公开事件流所有观众都能读。
            # 终局后摊牌（showdown）：这是转播的收尾时刻，也是赛后揭秘的数据源。
            "gameState": self._public_game_state(state, reveal=state.get("finished", False)),
            "finished": state["finished"],
            "winner": state["winner"],
            "endReason": state["endReason"],
            # 席位 → 选手的映射。手势、手牌、筹码按物理席位编号索引；不给
            # 这层映射，观众端只能猜序号对应哪位选手。席位本身不是秘密。
            "seats": list(state.get("seats") or state["players"]),
            # 棋类没有"提问数"，但前端需要"第几步"，所以统一给 turnIndex
            "turnIndex": state.get("turnIndex", 0),
            "history": self._public_history(state),
        }
        phase = self._phase_name(state)
        if phase:
            out["phase"] = phase
        return out

    def _public_history(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        """公开历史里的动作值：秘密出牌赛制必须抹掉具体牌面。

        `history` 会进 public_state、解说、导出与所有读事件流的人。
        GOPS 的先手出牌如果带 `"[2]"`，后手在轮到自己之前就能看到对方暗牌，
        `pending_bids` 的裁剪也就白做了。
        """
        rows = list(state.get("history") or [])
        if SUPPORTED.get(self.game_id, {}).get("hideHistoryValue"):
            return [{**row, "value": "[hidden]"} for row in rows]
        if self.game_id == "iterated-prisoners-dilemma" and not state.get("finished"):
            # 同时决策：先手提交后到后手提交前，历史里的 [Cooperate]/[Defect]
            # 不能提前公开；结算后由 gameState.lastRound 统一揭晓。
            scrubbed: list[dict[str, Any]] = []
            for row in rows:
                value = str(row.get("value") or "").strip().lower()
                if value in {"[cooperate]", "[defect]"}:
                    scrubbed.append({**row, "value": "[hidden]"})
                else:
                    scrubbed.append(row)
            return scrubbed
        return rows

    def _is_free_text(self, state: dict[str, Any], player: PlayerId) -> bool:
        """自由文本阶段：狼人杀白天讨论、囚徒困境的沟通阶段。"""
        if self.current_player(state) != player:
            return False
        phase = self._phase_name(state)
        if self.game_id == "secret-mafia":
            return phase == "DAY_DISCUSSION"
        if self.game_id == "iterated-prisoners-dilemma":
            return phase == "CONVERSATION"
        return False

    def observe(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        """按当前局面重建一个玩家视角。

        上游的 `get_current_player_observation()` 是**一次性队列**：读一次就清空。
        所以观察必须在拿到的那一刻缓存到 state 里，否则紧接着调用 `legal_moves()`
        会读到空列表，退化成"格式提示"，模型看到的就是 `['一个格子编号，例如 [4]']`
        ——真实模型联调时两次犯规弃权就是这么来的。
        """
        env = state["env"]
        players = state["players"]
        if player not in players:
            raise KeyError(f"unknown player {player}")

        # 席位而非身份：先手轮转之后，"我"在上游环境里的编号由 seats 决定。
        seat = self._seat_of(state, player)
        current = getattr(env.state, "current_player_id", None)
        free_text = self._is_free_text(state, player)

        if current == seat:
            observations = self._cached_observations(state)
            out = {
                "you": player,
                "opponent": [p for p in players if p != player],
                "isYourTurn": True,
                "observations": observations,
                # 选手视角：只保留自己的隐藏信息。这堵死了"自定义选手读
                # gameState 偷看对手手牌"这条作弊通道（Kuhn/GOPS 实测可复现）。
                "gameState": self._public_game_state(state, viewer_index=seat),
                "phase": self._phase_name(state),
            }
            if free_text:
                out["freeText"] = True
                out["freeTextKind"] = "mafia" if self.game_id == "secret-mafia" else "prisoners"
            return out

        return {
            "you": player,
            "opponent": [p for p in players if p != player],
            "isYourTurn": False,
            "observations": [],
            # 非当前玩家同样只看自己的：GOPS 里轮空一方的手牌属于他自己，
            # 不该因为"还没轮到他"就消失，也绝不能看到别人的。
            "gameState": self._public_game_state(state, viewer_index=seat),
            "phase": self._phase_name(state),
        }

    @staticmethod
    def _seat_of(state: dict[str, Any], player: PlayerId) -> int:
        """选手身份 → 上游物理席位。

        `seats` 由 init 按 seed 轮转生成；旧日志没有这个字段时退化为按
        `players` 顺序（那时还没有轮转，语义一致）。
        """
        seats = state.get("seats") or state["players"]
        return seats.index(player)

    def _safe_game_state(
        self, state: dict[str, Any], *, viewer_index: int | None, reveal: bool = False
    ) -> dict[str, Any]:
        """按赛制的 hidden 表裁剪 game_state。

        三种模式：
        - 未声明 → 完全公开（棋盘类，本就是完美信息博弈）；
        - "own"  → 观察里只保留 viewer 自己那份（dict 按玩家编号索引），
                   公开状态（viewer_index=None）里整个删除；
        - "drop" → 任何视角都不给。

        `reveal=True`（终局摊牌）时 own 字段恢复完整：扑克在摊牌前不给看牌，
        摊牌后必须给——否则观众连"谁诈唬了"都看不出来。

        为什么必须做：上游把所有隐藏字段都放进 game_state，观察文本虽然只
        报自己的牌，但 `observation["gameState"]` 是完整的——任何读它的选手
        （自定义 agent、复盘脚本）都能拿到对手手牌。Kuhn Poker 的双方手牌、
        GOPS 的双方手牌与本轮秘密出牌，全部实测可复现。
        """
        raw = state["gameState"]
        spec = SUPPORTED.get(self.game_id, {}).get("hidden") or {}
        if not spec or reveal:
            return copy.deepcopy(raw)
        out = copy.deepcopy(raw)
        for key, mode in spec.items():
            if key not in out:
                continue
            if mode == "own" and viewer_index is not None:
                value = out[key]
                if isinstance(value, dict) and viewer_index in value:
                    out[key] = {viewer_index: value[viewer_index]}
                elif isinstance(value, dict) and str(viewer_index) in value:
                    out[key] = {str(viewer_index): value[str(viewer_index)]}
                else:
                    out[key] = {}
            else:
                out.pop(key, None)
        return out

    @staticmethod
    def _cached_observations(state: dict[str, Any]) -> list[str]:
        """读一次、存一份。state 是每次 apply 后的新对象，缓存不会跨回合串味。"""
        cached = state.get("observations")
        if isinstance(cached, list) and cached:
            return list(cached)
        return _observations(state["env"])

    def current_player(self, state: dict[str, Any]) -> PlayerId | None:
        if state["finished"]:
            return None
        env = state["env"]
        current = getattr(env.state, "current_player_id", None)
        if current is None:
            return None
        # 席位 → 选手，不是 players[current]：先手轮转后两者不再同序。
        seats = state.get("seats") or state["players"]
        if 0 <= current < len(seats):
            return seats[current]
        return None

    def legal_moves(self, state: dict[str, Any], player: PlayerId) -> list[str]:
        """尽量枚举真实合法动作，枚举不出才退回格式提示。

        只给格式提示时，模型会挑已被占用的格子/列，两次犯规就弃权。
        上游观察里通常带 `Available Moves:` / `Valid moves:`，可直接解析；
        四子棋只给棋盘，就按最上面一行的空位推导；取石子给的是每堆数量，
        按"从某堆拿 1 个"枚举（更复杂的拿法仍由上游判定）。

        `[pass]` 是特殊动作：黑白棋等赛制在"无子可下"时由上游自动跳过
        （Othello `_handle_skip`），但若不把跳过作为可选项交给选手，
        选手只会看到一条格式提示、永远无法推进——实测第 18 步就卡死。
        """
        current = self.current_player(state)
        if current != player:
            return []
        # 有精确枚举器的赛制（1.12 接入的四个棋类）先用它：它们的观察里没有
        # 动作列表，通用解析只会把说明示例或整盘格号当成合法动作。
        exact = textarena_legal.moves_for(
            self.game_id, state.get("gameState") or {}, self._seat_of(state, player)
        )
        if exact is not None:
            return exact
        env = state.get("env")
        observations = self._cached_observations(state) if env is not None else []
        moves = _parse_available(observations)
        if not moves and self.game_id == "connect-four":
            moves = columns_from_board(observations, board=(state.get("gameState") or {}).get("board"))
        if not moves and self.game_id == "nim":
            moves = _nim_moves(state.get("gameState") or {})
        if not moves:
            # 手牌类赛制（GOPS 等）：合法动作就是"自己手里还没打出的牌"。
            # 上游观察只在回合开始时印一次手牌，且不提供 Available Moves 列表；
            # 不推导就会在牌快打完时退化成格式提示，选手只能弃权——
            # 实测第 18 步就把比赛判给了对手，胜负不是规则决定的。
            moves = _hand_moves(state, current)
        if moves:
            return moves
        # 观测里明确写了"无子可下/必须跳过"时，给出唯一的合法选择。
        if says_no_moves(observations):
            return ["[pass]"]
        hint = SUPPORTED.get(self.game_id, {}).get("actionHint")
        return [hint] if hint else []

    def apply(self, state: dict[str, Any], player: PlayerId, move: Move) -> MoveResult:
        guard = ensure_turn(state, player, self.current_player(state))
        if guard is not None:
            return guard

        if move.kind == "forfeit":
            next_state = self._forfeit_state(state, player)
            return legal_result(
                self.public_state,
                next_state,
                [AppliedEffect(kind="forfeit", detail={"by": player})],
            )

        free_text = self._is_free_text(state, player)
        if free_text:
            action = str(move.value or "").strip()[:1200]
            if not action:
                return MoveResult(legal=False, reason="自由发言阶段需要先说一句话", retryable=True)
        else:
            action = normalize_action(move.value)
        if action is None:
            hint = SUPPORTED.get(self.game_id, {}).get("actionHint", "例如 [4]")
            return MoveResult(legal=False, reason=f"动作格式不对：{hint}", retryable=True)

        # 关键：在克隆体上推进。
        # env 是可变对象，直接在原实例上 step 会让调用方持有的旧 state 一起变化，
        # 违反"apply 纯函数"。deepcopy 一个 env 是可行的（实测通过）。
        env = copy.deepcopy(state["env"])
        before = _snapshot(env)
        moved_seat = self._seat_of(state, player)
        before_phase = self._phase_name(state)
        secret_decision = self.game_id == "iterated-prisoners-dilemma" and before_phase == "DECISION"

        try:
            env.step(action)
        except TypeError as exc:
            # textarena 0.7.4 的 Checkers 在“己方无子可走”分支调用了
            # `set_winners(player_id=...)`：TwoPlayerState 没有这个签名，而真正
            # 的 `set_winners(player_ids, reason)` 自己还会去写不存在的 `self.info`。
            # 抛错时棋盘已经落子，但 `state.step()` 的收尾（回合数、轮转、棋盘
            # 观察）还没做——而且它查的是刚走子的一方，本来就查错了对象。
            # 这里按其本意补完收尾，胜负交给后面的 `_settle_stalemate` 按
            # “轮到走的一方无子可走才算输”重新判。
            if self.game_id != "checkers" or "set_winners" not in str(exc):
                return MoveResult(legal=False, reason=f"上游拒绝：{exc}", retryable=True)
            self._complete_checkers_turn(env, moved_seat)
        except Exception as exc:  # noqa: BLE001 - 上游可能抛，统一转成非法动作
            return MoveResult(legal=False, reason=f"上游拒绝：{exc}", retryable=True)

        after = _snapshot(env)

        # 判非法的唯一可靠依据：局面和当前玩家都没动（上游会静默忽略非法动作）。
        # 例外：`[pass]` 的语义就是"跳过一手"，棋盘必然不变——此时只看
        # 当前玩家是否发生了轮转，轮转了就算成功。
        unchanged = after.fingerprint == before.fingerprint and after.current_player == before.current_player
        if unchanged:
            reason = "当前没有可跳过的回合" if action == "[pass]" else "这个位置不合法"
            return MoveResult(legal=False, reason=reason, retryable=True)

        if self.game_id in textarena_legal.STALEMATE_FIXUPS:
            self._settle_stalemate(env, moved_seat)
            after = _snapshot(env)
        if self.game_id == "quantum-tictactoe" and not after.done:
            # 上游只处理了"成环固化"与回合上限，没处理棋盘剩不下两个空格
            # 的边界：此时轮到的一方没有任何合法动作，对局会空转到 25 手。
            # 实测多个种子在这里卡住；按无子可下判和，保证能干净终局。
            next_seat = getattr(env.state, "current_player_id", None)
            if next_seat in (0, 1) and not textarena_legal.quantum_tictactoe_moves(
                env.state.game_state, next_seat
            ):
                env.state.set_draw("棋盘上已没有两个可放置的格子，判和。")
                after = _snapshot(env)

        finished = after.done
        # 结算按席位给奖励，先手轮转后必须用 seats 翻译回选手身份。
        seats = state.get("seats") or state["players"]
        winner, end_reason = _outcome(
            after, seats, game_id=self.game_id, game_state=after.game_state
        ) if finished else (None, "")

        next_state = {
            **state,
            "env": env,
            "gameState": after.game_state,
            "finished": finished,
            "winner": winner,
            "endReason": end_reason,
            "turnIndex": state.get("turnIndex", 0) + 1,
            "history": (state.get("history") or [])
            + [{"by": player, "kind": "move",
                # 秘密出牌赛制：连"刚出的这张"也不能记具体牌面。
                "value": "[hidden]"
                if secret_decision or SUPPORTED.get(self.game_id, {}).get("hideHistoryValue")
                else action}],
            # 上游的新观察必须在这里抓一次并缓存：它是消费型队列，
            # 等 observe() 时再读就已经空了。
            "observations": [] if finished else _observations(env),
        }
        if self.game_id == "iterated-prisoners-dilemma":
            before_gs = state.get("gameState") or {}
            after_gs = after.game_state or {}
            before_scores = _ipd_scores(before_gs.get("scores"))
            after_scores = _ipd_scores(after_gs.get("scores"))
            if after_scores != before_scores:
                # 一轮结算完成：此刻双方选择才成为公开事实。先手提交时留下的
                # action.proposed / history 是 [hidden]，由 lastRound 统一揭晓。
                before_decisions = before_gs.get("decisions") or {}
                decisions: dict[str, str | None] = {}
                for seat in (0, 1):
                    if seat == moved_seat:
                        decisions[str(seat)] = "defect" if "defect" in action.lower() else "cooperate"
                    else:
                        value = _seat_value(before_decisions, seat)
                        decisions[str(seat)] = str(value).lower() if value else None
                next_state["lastRound"] = {
                    "round": int(before_gs.get("round") or 1),
                    "decisions": decisions,
                    "scores": after_scores,
                    "delta": [after_scores[i] - before_scores[i] for i in range(2)],
                }

        effect = (
            AppliedEffect(kind="secret_action", detail={"seat": moved_seat})
            if secret_decision
            else AppliedEffect(kind="action", detail={"action": action})
        )
        return legal_result(self.public_state, next_state, [effect])

    def public_move_value(self, state: dict[str, Any], player: PlayerId, move: Move) -> str:
        """公开事件里能写出的动作值。IPD 的待定决策隐藏到本轮结算。"""
        if self.game_id == "iterated-prisoners-dilemma" and self._phase_name(state) == "DECISION":
            return "[hidden]"
        return str(move.value or "")

    def thought_visibility(self, state: dict[str, Any], player: PlayerId) -> dict[str, Any] | None:
        """同时决策阶段的内心戏只对作者可见，避免思考里带出未结算的选择。"""
        if self.game_id == "iterated-prisoners-dilemma" and self._phase_name(state) == "DECISION":
            return {"players": [player]}
        return None

    @staticmethod
    def _complete_checkers_turn(env: Any, moved_seat: int) -> None:
        """补上 Checkers 在 `_check_gameover` 抛 TypeError 时没走完的 `state.step()`。

        顺序对齐上游 `TwoPlayerState.step()`：先按加回合前的计数判步数上限
        （上游是在 `step()` 自增之前查的），再自增回合、把当前玩家轮转到对手；
        上限已到就判和，不轮转。最后补一行当前棋盘观察——上游原本在
        `_check_gameover` 之后写，抛错时被跳过了，不补的话模型会看到上一手
        的旧棋盘。胜负由 `_settle_stalemate` 另行判定，这里不设赢家。
        """
        st = env.state
        hit_limit = st.check_turn_limit()
        st.turn += 1
        st.game_info[moved_seat]["turn_count"] += 1
        st.error_count = 0
        if hit_limit:
            st.set_draw("The turn limit has been reached.")
            return
        st.current_player_id = 1 - moved_seat
        import textarena as ta  # noqa: PLC0415 - 可选依赖，只在已构造出 env 的分支里用

        st.add_observation(
            message=f"Current board:\n{env.get_board_str()}",
            observation_type=ta.ObservationType.GAME_BOARD,
        )

    def _settle_stalemate(self, env: Any, moved_seat: int) -> None:
        """补上上游对“无子可走”的漏判（Checkers / Breakthrough，textarena 0.7.4）。

        - Checkers：`_check_gameover` 在走子后检查的是**刚走子的一方**有没有棋走
          （`_has_legal_move(current_player_id)`），而不是轮到走的对手——于是
          “把对手走死”的棋不会结束对局，下一回合卡在没有任何合法动作；
          它真触发时又因为 `set_winners(player_id=…)` 的签名错误抛 TypeError
          （`apply` 的 except 分支只补完 `state.step()` 的收尾，胜负仍由此处判）。
        - Breakthrough：上游 `_check_winner` 只看底线突破与吃光，完全没查
          无子可走；被堵死的一方轮到走时没有任何合法动作，对局永远悬着。
        两家的规则都是“无子可走者负”：走子后若轮到的一方没有任何合法动作，
        判刚走子的一方胜。终局已由上游落定（吃光、到达底线、步数上限）时不碰。
        """
        if env.state.done or not isinstance(env.state.game_state, dict):
            return
        next_seat = getattr(env.state, "current_player_id", None)
        if next_seat == moved_seat:
            # 正常 step 会把 current_player_id 轮转到对手；没轮转说明
            # current_player_id 仍是刚走子的一方，用另一边算。
            next_seat = 1 - moved_seat
        moves = textarena_legal.moves_for(self.game_id, env.state.game_state, next_seat) or []
        if not moves:
            env.state.set_winner(moved_seat, reason=f"Player {next_seat} has no moves left.")

    @staticmethod
    def _forfeit_state(state: dict[str, Any], player: PlayerId) -> dict[str, Any]:
        # 不能再用 players.index 做 1-index 取反：先手轮转后身份顺序与席位不同序。
        others = [p for p in state["players"] if p != player]
        winner = others[0] if len(others) == 1 else None
        return {**state, "finished": True, "winner": winner, "endReason": "弃权"}


def _outcome(
    after: Any,
    players: list[str],
    *,
    game_id: str = "",
    game_state: dict[str, Any] | None = None,
) -> tuple[str | None, str]:
    """从上游结算里读出胜者与结束原因。

    注意几类不同的奖励结构：
    - 普通胜负：胜者 +1、败者 -1、平局全 0；
    - 多人排名（LiarsDice / Poker）：线性奖励，最高分就是第一名；
    - 团队赛（SecretMafia）：胜方整队 +1 / 败方 -1，必须按阵营报 winner，
      不能把多个获胜席位当成"没有胜者"。
    """
    rewards = after.rewards or {}
    if not rewards:
        return (None, "对局结束") if after.done else (None, "")

    def seat_player(seat: int) -> str | None:
        return players[seat] if 0 <= seat < len(players) else None

    if game_id == "secret-mafia":
        winners = [seat for seat, reward in rewards.items() if reward > 0]
        if winners:
            roles = (game_state or {}).get("player_roles") or {}
            role = roles.get(winners[0], roles.get(str(winners[0]), ""))
            team = "mafia" if str(role).lower() == "mafia" else "village"
            label = "黑手党阵营获胜" if team == "mafia" else "村民阵营获胜"
            return team, label
        return None, "平局"

    if game_id in {"liars-dice", "texas-holdem"}:
        best = max(rewards.values())
        if best <= 0:
            return None, "平局"
        winners = [seat for seat, reward in rewards.items() if reward == best]
        if len(winners) == 1:
            name = seat_player(winners[0])
            if name is not None:
                return name, f"{name} 获胜"
        return None, "对局结束"

    winners = [seat for seat, reward in rewards.items() if reward > 0]
    if len(winners) == 1:
        name = seat_player(winners[0])
        if name is not None:
            return name, f"{name} 获胜"
    if len(winners) > 1:
        top = max(rewards[seat] for seat in winners)
        best = [seat for seat in winners if rewards[seat] == top]
        if len(best) == 1:
            name = seat_player(best[0])
            if name is not None:
                return name, f"{name} 获胜"
        return None, "对局结束"
    if rewards and all(reward == 0 for reward in rewards.values()):
        return None, "平局"
    return None, "对局结束"


def build(game_id: str) -> TextArenaGame:
    spec = SUPPORTED[game_id]
    return TextArenaGame(
        game_id,
        spec["env"],
        spec["label"],
        spec["players"],
        env_kwargs=spec.get("envKwargs") or {},
        max_turns=spec.get("maxTurns") or 200,
    )


def catalog() -> list[dict[str, Any]]:
    """给 API 用的赛制目录。"""
    if not is_available():
        return []
    return [
        {
            "gameId": gid,
            "label": spec["label"],
            "players": list(spec["players"]),
            "source": "textarena",
            "benchmark": spec.get("benchmark") or "TextArena",
            "family": spec.get("family") or "board",
        }
        for gid, spec in SUPPORTED.items()
    ]

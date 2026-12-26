"""四个棋类赛制的合法动作枚举：西洋跳棋 / 突破棋 / 手指棋 / 阿尔克棋。

为什么单独成文件、而不是复用观察文本解析：这四个上游环境的观察里没有
`Available Moves:` 列表，通用解析会拿错东西——

- 西洋跳棋的说明文字里带示例 `[2 1 3 2]`，正则会把示例当成"唯一合法动作"；
- 突破棋只印棋盘，一个动作文本也不给；
- 手指棋的说明写的是 `[attack M O]` 占位符，既不是数字也不是合法动作；
- 阿尔克棋同样只给棋盘。

所以每个函数直接从**选手可见的 gameState**（棋盘 / 手牌）推导动作，规则逐条
对照上游环境源码实现，返回值就是上游 `step` 一定接受的动作字符串。全部是
纯函数、不读时钟不用随机数，重放与直播逐条一致。

座位号（seat）是上游物理席位，不是选手身份：适配器已按 seed 轮转 seats，
这里只认 0/1 两个席位（0 号位对应各赛制的先手：红棋 / 白方 / Player 0）。
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

# ---------------------------------------------------------------------------
# 西洋跳棋（Checkers-v0）
#   棋盘 8×8，行 0 在顶；'r'/'b' 为普通子，'R'/'B' 为王。
#   0 号位执红（'r'/'R'，向上走，行号递减），1 号位执黑（'b'/'B'，向下走）。
#   规则是上游的简化版：不强制吃子、一次只跳一枚、不能连跳。
# ---------------------------------------------------------------------------

_CHECKERS_OWN = {0: ("r", "R"), 1: ("b", "B")}
_CHECKERS_OPPONENT = {0: ("b", "B"), 1: ("r", "R")}
_CHECKERS_KNIGHT_DIRS = ((-1, -1), (-1, 1), (1, -1), (1, 1))
_CHECKERS_RED_DIRS = ((-1, -1), (-1, 1))
_CHECKERS_BLACK_DIRS = ((1, -1), (1, 1))


def checkers_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    """所有合法的 `[行 列 行 列]`：一步斜走，或跳过相邻敌子落到空格。"""
    board = game_state.get("board")
    if not isinstance(board, list) or len(board) != 8:
        return []
    own = _CHECKERS_OWN.get(seat, ())
    opponent = _CHECKERS_OPPONENT.get(seat, ())
    moves: list[str] = []
    for r in range(8):
        row = board[r]
        if not isinstance(row, list) or len(row) != 8:
            continue
        for c in range(8):
            piece = row[c]
            if piece not in own:
                continue
            if piece in ("R", "B"):
                directions = _CHECKERS_KNIGHT_DIRS
            elif piece == "r":
                directions = _CHECKERS_RED_DIRS
            else:
                directions = _CHECKERS_BLACK_DIRS
            for dr, dc in directions:
                r1, c1 = r + dr, c + dc
                if not (0 <= r1 < 8 and 0 <= c1 < 8):
                    continue
                if board[r1][c1] == ".":
                    moves.append(f"[{r} {c} {r1} {c1}]")
                r2, c2 = r + 2 * dr, c + 2 * dc
                if (
                    0 <= r2 < 8
                    and 0 <= c2 < 8
                    and board[r2][c2] == "."
                    and board[r1][c1] in opponent
                ):
                    moves.append(f"[{r} {c} {r2} {c2}]")
    return moves


# ---------------------------------------------------------------------------
# 突破棋（Breakthrough-v0）
#   棋盘 8×8，行 0 在底（白方底线），行 7 在顶（黑方底线）。
#   0 号位执白 'W'（向上，行号 +1），1 号位执黑 'B'（向下，行号 -1）。
#   走法：直进一步到空格，或斜进一步吃敌子；先到底线或吃光对方获胜。
# ---------------------------------------------------------------------------

def breakthrough_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    """所有合法的 `[e2e3]`（起点终点，a 列在最左、1 行在最底）。"""
    board = game_state.get("board")
    if not isinstance(board, list) or len(board) != 8:
        return []
    mine, opp = ("W", "B") if seat == 0 else ("B", "W")
    step = 1 if seat == 0 else -1
    moves: list[str] = []
    for r in range(8):
        row = board[r]
        if not isinstance(row, list) or len(row) != 8:
            continue
        for c in range(8):
            if row[c] != mine:
                continue
            nr = r + step
            if not (0 <= nr < 8):
                continue
            origin = f"{chr(ord('a') + c)}{r + 1}"
            if board[nr][c] == "":
                moves.append(f"[{origin}{chr(ord('a') + c)}{nr + 1}]")
            for dc in (-1, 1):
                nc = c + dc
                if 0 <= nc < 8 and board[nr][nc] == opp:
                    moves.append(f"[{origin}{chr(ord('a') + nc)}{nr + 1}]")
    return moves


# ---------------------------------------------------------------------------
# 手指棋（Chopsticks-v0）
#   每人两只手，数值 0–4（判定用 >=5 归零，所以 0 表示这只手死掉）。
#   动作两种：`[attack 我的手 对手的手]` 或 `[split 左手 右手]`。
#   gameState.hands 的键在直播进程里是整数 0/1，JSON 落盘后可能变成 "0"/"1"，
#   两种都要认。
# ---------------------------------------------------------------------------

def _by_seat(mapping: Any, seat: int) -> Any:
    if not isinstance(mapping, dict):
        return None
    if seat in mapping:
        return mapping[seat]
    return mapping.get(str(seat))


def _two_ints(value: Any) -> list[int] | None:
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        return None
    try:
        return [int(value[0]), int(value[1])]
    except (TypeError, ValueError):
        return None


def chopsticks_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    """所有合法的攻击与分拆。

    攻击：自己的手 > 0 且对方的目标手 > 0。
    分拆：两边之和等于自己当前总数，且必须改变当前分配（左右可互换、
    也可以把死手重新分活——上游只校验这两条，枚举必须与它一致）。
    """
    hands = game_state.get("hands")
    mine = _two_ints(_by_seat(hands, seat))
    theirs = _two_ints(_by_seat(hands, 1 - seat))
    if mine is None or theirs is None:
        return []
    moves: list[str] = []
    for my_index in (0, 1):
        if mine[my_index] <= 0:
            continue
        for their_index in (0, 1):
            if theirs[their_index] > 0:
                moves.append(f"[attack {my_index} {their_index}]")
    total = mine[0] + mine[1]
    if total > 0:
        for left in range(total + 1):
            right = total - left
            if [left, right] != mine:
                moves.append(f"[split {left} {right}]")
    return moves


# ---------------------------------------------------------------------------
# 阿尔克棋（Alquerque-v0）
#   5×5 棋盘，行 0 在顶；0 号位执红 'R'（向上，行号 -1），1 号位执黑 'B'。
#   走法：沿八个方向之一前进一步到空格；或沿任意一个相邻方向跳过敌子
#   落到紧后的空格（吃子 +10 分）。60 步封顶，分高者胜。
#   坐标：a–e 为列（从左到右），1–5 为行（从下到上）。
# ---------------------------------------------------------------------------

_ALQ_FILES = "abcde"
_ALQ_FORWARD = {0: ((-1, 0), (-1, -1), (-1, 1)), 1: ((1, 0), (1, -1), (1, 1))}
_ALQ_DIRECTIONS = tuple(
    (dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)
)


def _alquerque_coord(row: int, col: int) -> str:
    return f"{_ALQ_FILES[col]}{5 - row}"


def alquerque_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    """所有合法的 `[起点 终点]`：前进一步，或任意方向跳吃。"""
    board = game_state.get("board")
    if not isinstance(board, list) or len(board) != 5:
        return []
    piece, opponent = ("R", "B") if seat == 0 else ("B", "R")
    moves: list[str] = []
    for r in range(5):
        row = board[r]
        if not isinstance(row, list) or len(row) != 5:
            continue
        for c in range(5):
            if row[c] != piece:
                continue
            for dr, dc in _ALQ_FORWARD[seat]:
                nr, nc = r + dr, c + dc
                if 0 <= nr < 5 and 0 <= nc < 5 and board[nr][nc] == "":
                    moves.append(f"[{_alquerque_coord(r, c)} {_alquerque_coord(nr, nc)}]")
            for dr, dc in _ALQ_DIRECTIONS:
                nr, nc = r + 2 * dr, c + 2 * dc
                if (
                    0 <= nr < 5
                    and 0 <= nc < 5
                    and board[nr][nc] == ""
                    and board[r + dr][c + dc] == opponent
                ):
                    moves.append(f"[{_alquerque_coord(r, c)} {_alquerque_coord(nr, nc)}]")
    return moves



# ---------------------------------------------------------------------------
# 国际象棋（Chess-v0）
#   观察里直接有 `Valid moves: [e2e4], ...`；优先读它，缺失时读棋盘的
#   legal_moves。棋盘对象不能进 JSON，序列化在适配器里单独做。
# ---------------------------------------------------------------------------

_CHESS_MOVE = __import__("re").compile(r"\[([a-h][1-8][a-h][1-8][qrbn]?)\]", __import__("re").IGNORECASE)


def chess_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    # 注意：Chess-v0 的 game_state["valid_moves"] 是 reset 时的快照，走子后
    # 不会更新（上游只把新的合法列表写进观察文本）。必须直接读棋盘对象，
    # 否则第二步就会给出上一回合的合法动作。
    board = game_state.get("board")
    legal = getattr(board, "legal_moves", None)
    if legal is None:
        return []
    return [f"[{move.uci()}]" for move in legal]

# ---------------------------------------------------------------------------
# 终极井字棋（UltimateTicTacToe-v0）
#   9 个小棋盘 × 9 格；[macro,micro] 两个 0–8 的数字。0 号位执 O、1 号位执 X。
#   next_micro_board 非空时只能下指定小棋盘；小棋盘已分胜负或下满后改为任意。
# ---------------------------------------------------------------------------

def ultimate_tictactoe_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    board = game_state.get("board")
    macro = game_state.get("macro_board")
    if not isinstance(board, list) or len(board) != 9 or not isinstance(macro, list) or len(macro) != 3:
        return []
    forced = game_state.get("next_micro_board")
    if forced is not None:
        try:
            candidates = [int(forced)]
        except (TypeError, ValueError):
            return []
    else:
        candidates = list(range(9))
    moves: list[str] = []
    for macro_idx in candidates:
        if not (0 <= macro_idx < 9):
            continue
        mr, mc = divmod(macro_idx, 3)
        if macro[mr][mc] != " ":
            continue
        micro_board = board[macro_idx]
        if not isinstance(micro_board, list) or len(micro_board) != 3:
            continue
        for micro_idx in range(9):
            r, c = divmod(micro_idx, 3)
            row = micro_board[r]
            if isinstance(row, list) and c < len(row) and row[c] == " ":
                moves.append(f"[{macro_idx},{micro_idx}]")
    return moves


# ---------------------------------------------------------------------------
# 行动连线（LinesOfAction-v0）
#   8×8 棋盘，O 先手、X 后手。走子距离等于出发格所在直线（横/竖/斜）上
#   双方棋子总数；可越过己方棋子，不能越过敌子；落点可以是空格或敌子
#   （吃子），不能是己子。坐标 a1 在左下，行号越大越靠上。
# ---------------------------------------------------------------------------

_LOA_FILES = "abcdefgh"
_LOA_DIRECTIONS = tuple(
    (dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)
)


def lines_of_action_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    board = game_state.get("board")
    if not isinstance(board, list) or len(board) != 8:
        return []
    side, enemy = ("O", "X") if seat == 0 else ("X", "O")
    out: list[str] = []

    def coord(r: int, c: int) -> str:
        return f"{_LOA_FILES[c]}{8 - r}"

    for r in range(8):
        row = board[r]
        if not isinstance(row, list) or len(row) != 8:
            continue
        for c in range(8):
            if row[c] != side:
                continue
            for dr, dc in _LOA_DIRECTIONS:
                count = 1
                nr, nc = r + dr, c + dc
                while 0 <= nr < 8 and 0 <= nc < 8:
                    if board[nr][nc]:
                        count += 1
                    nr += dr
                    nc += dc
                nr, nc = r - dr, c - dc
                while 0 <= nr < 8 and 0 <= nc < 8:
                    if board[nr][nc]:
                        count += 1
                    nr -= dr
                    nc -= dc
                tr, tc = r + dr * count, c + dc * count
                if not (0 <= tr < 8 and 0 <= tc < 8):
                    continue
                if board[tr][tc] == side:
                    continue
                blocked = False
                for step in range(1, count):
                    mr, mc = r + dr * step, c + dc * step
                    if board[mr][mc] == enemy:
                        blocked = True
                        break
                if not blocked:
                    out.append(f"[{coord(r, c)}{coord(tr, tc)}]")
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------------------
# 吹牛骰（LiarsDice-v0）
#   每轮所有存活玩家摇骰；当前叫价 {quantity, face_value}；动作是 `[Call]`
#   或严格更高的 `[Bid: 数量, 点数]`。数量上限取所有存活玩家剩余骰子总数。
# ---------------------------------------------------------------------------

def _int_key_get(mapping: Any, key: int, default: Any = None) -> Any:
    if not isinstance(mapping, dict):
        return default
    if key in mapping:
        return mapping[key]
    return mapping.get(str(key), default)


def liars_dice_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    remaining = game_state.get("remaining_dice") or {}
    if not isinstance(remaining, dict):
        return []
    total = sum(int(v or 0) for v in remaining.values())
    if total <= 0:
        return []
    bid = game_state.get("current_bid") or {}
    q = int(bid.get("quantity") or 0) if isinstance(bid, dict) else 0
    f = int(bid.get("face_value") or 0) if isinstance(bid, dict) else 0
    moves: list[str] = []
    if q > 0:
        moves.append("[Call]")
    for nq in range(max(1, q), total + 1):
        for nf in range(1, 7):
            if nq < q or nf < f or (nq == q and nf == f):
                continue
            if nq == 0 and nf == 0:
                continue
            moves.append(f"[Bid: {nq}, {nf}]")
    return moves


# ---------------------------------------------------------------------------
# 德州扑克（Poker-v0）
#   动作 token：`[Fold]`、`[Check]`、`[Call]`、`[Bet N]`、`[Raise N]`。
#   合法加注额上游只校验“必须超过当前下注”，这里给几个有代表性的尺度：
#   一个盲注、底池、全下。真正合法性仍由上游判定。
# ---------------------------------------------------------------------------

def poker_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    chips_map = game_state.get("player_chips") or {}
    bets_map = game_state.get("player_bets") or {}
    if not isinstance(chips_map, dict) or not isinstance(bets_map, dict):
        return []
    chips = int(_int_key_get(chips_map, seat, 0) or 0)
    my_bet = int(_int_key_get(bets_map, seat, 0) or 0)
    current = int(game_state.get("current_bet") or 0)
    pot = int(game_state.get("pot") or 0)
    folded = {int(x) for x in (game_state.get("folded_players") or []) if str(x).lstrip("-").isdigit()}
    all_in = {int(x) for x in (game_state.get("all_in_players") or []) if str(x).lstrip("-").isdigit()}
    if chips <= 0 or seat in folded or seat in all_in:
        return []
    due = max(0, current - my_bet)
    moves = ["[Fold]"]
    if due > 0:
        moves.append("[Call]")
    else:
        moves.append("[Check]")
    if due == 0 and current == 0:
        for amount in sorted({20, max(20, pot), chips}):
            if 20 <= amount <= chips:
                moves.append(f"[Bet {amount}]")
    elif chips > due and current > 0:
        for inc in sorted({20, max(20, pot), chips - due}):
            if inc >= 1 and due + inc <= chips:
                moves.append(f"[Raise {inc}]")
    return list(dict.fromkeys(moves))


# ---------------------------------------------------------------------------
# 上校博弈（ColonelBlotto-v0）
#   每轮把 total 单位分到 A/B/C 三个战场，和必须恰好等于 total。
#   全部分配组合很多，这里只列均衡/极限/对半等代表动作；模型仍可自行
#   输出任意合法分配（上游会校验），脚本选手从代表动作里选。
# ---------------------------------------------------------------------------

def colonel_blotto_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    fields = game_state.get("fields")
    if not isinstance(fields, list) or not fields:
        return []
    names = [str(f.get("name")) for f in fields if isinstance(f, dict) and f.get("name")]
    if len(names) < 2:
        return []
    states = game_state.get("player_states") or {}
    own = _int_key_get(states, seat, {}) if isinstance(states, dict) else {}
    total = int((own or {}).get("units_remaining") or 20)
    n = len(names)
    allocations: list[list[int]] = []
    base, rem = divmod(total, n)
    allocations.append([base + (1 if i < rem else 0) for i in range(n)])
    for i in range(n):
        arr = [0] * n
        arr[i] = total
        allocations.append(arr)
    for i in range(n):
        for j in range(i + 1, n):
            arr = [0] * n
            arr[i] = total // 2
            arr[j] = total - arr[i]
            allocations.append(arr)
    seen: set[tuple[int, ...]] = set()
    out: list[str] = []
    for arr in allocations:
        key = tuple(arr)
        if key in seen:
            continue
        seen.add(key)
        out.append("[" + " ".join(f"{name}{value}" for name, value in zip(names, arr, strict=True)) + "]")
    return out


# ---------------------------------------------------------------------------
# 秘密黑手党 / 狼人杀（SecretMafia-v0）
#   夜晚与投票阶段是从存活玩家中选目标；白天讨论阶段是自由发言，没有
#   固定动作集（返回空列表，由适配器的 freeText 分支放行自然语言）。
# ---------------------------------------------------------------------------

def _mafia_phase(game_state: dict[str, Any]) -> str:
    phase = game_state.get("phase")
    name = getattr(phase, "name", None) or str(phase or "")
    return name.split(".")[-1].upper()


def secret_mafia_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    phase = _mafia_phase(game_state)
    if phase == "DAY_DISCUSSION":
        return []
    alive = []
    for p in game_state.get("alive_players") or []:
        try:
            alive.append(int(p))
        except (TypeError, ValueError):
            continue
    roles = game_state.get("player_roles") or {}
    role = lambda pid: _int_key_get(roles, pid, "")  # noqa: E731
    if phase == "NIGHT_MAFIA":
        targets = [p for p in alive if role(p) != "Mafia"]
    elif phase in {"DAY_VOTING", "NIGHT_DOCTOR", "NIGHT_DETECTIVE"}:
        targets = [p for p in alive if p != seat]
    else:
        targets = []
    return [f"[{p}]" for p in targets]


# ---------------------------------------------------------------------------
# 海战棋（Battleship-v0）
#   10×10 棋盘（本题用 grid_size=10 的标准盘）。行 A–J、列 0–9。
#   动作是还没射击过的坐标；合法集合 = 自己跟踪板上仍为 '~' 的格子。
#   对手舰船位置在游戏状态另一份 board 里，本函数只读自己的跟踪板。
# ---------------------------------------------------------------------------

def battleship_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    tracking = _by_seat(game_state.get("tracking_board"), seat)
    if not isinstance(tracking, list) or not tracking:
        return []
    out: list[str] = []
    for row_index, row in enumerate(tracking):
        if not isinstance(row, list):
            continue
        letter = chr(ord("A") + row_index)
        for col_index, cell in enumerate(row):
            if cell == "~":
                out.append(f"[{letter}{col_index}]")
    return out


# ---------------------------------------------------------------------------
# 圣托里尼（SantoriniBaseFixed-v0）
#   5×5 棋盘；每格是 [高度, 工人或 None]，工人为 (seat, 1|2)。
#   动作形如 [N1C2C1B1]：工人、起点、落点、建造点。
#   game_state["valid_moves"] 是上游算好的当前玩家合法列表，直接拆出来；
#   若导入或旧数据缺该字段，再按同一套规则从棋盘重算。
# ---------------------------------------------------------------------------

_SANTORINI_COLORS = ("N", "W", "G")


def _santorini_valid_from_string(value: Any) -> list[str]:
    if not isinstance(value, str):
        return []
    return re.findall(r"\[[A-Z][1-3][A-E][1-5][A-E][1-5][A-E][1-5]\]", value.upper())


def _santorini_compute_moves(board: list[Any], seat: int) -> list[str]:
    if seat < 0 or seat >= len(_SANTORINI_COLORS):
        return []
    color = _SANTORINI_COLORS[seat]
    size = len(board)
    if size != 5 or any(not isinstance(row, list) or len(row) != 5 for row in board):
        return []

    def cell(row: int, col: int) -> tuple[int, Any]:
        raw = board[row][col]
        if isinstance(raw, (list, tuple)) and len(raw) >= 2:
            return int(raw[0]), raw[1]
        return 0, None

    def occupied(row: int, col: int) -> bool:
        return cell(row, col)[1] is not None

    out: list[str] = []
    for sr in range(size):
        for sc in range(size):
            height, worker = cell(sr, sc)
            if not isinstance(worker, (list, tuple)) or len(worker) < 2:
                continue
            if int(worker[0]) != seat:
                continue
            worker_num = int(worker[1])
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    tr, tc = sr + dr, sc + dc
                    if not (0 <= tr < size and 0 <= tc < size):
                        continue
                    if occupied(tr, tc):
                        continue
                    th, _ = cell(tr, tc)
                    if th >= 4 or th - height > 1:
                        continue
                    for bdr in (-1, 0, 1):
                        for bdc in (-1, 0, 1):
                            if bdr == 0 and bdc == 0:
                                continue
                            kr, kc = tr + bdr, tc + bdc
                            if not (0 <= kr < size and 0 <= kc < size):
                                continue
                            # 建造在移动后的临时盘上判断：落点有工人，起点已空，
                            # 其余仍被占用的格子不能建造；高度 4 的穹顶不能再建。
                            if (kr, kc) != (sr, sc) and occupied(kr, kc):
                                continue
                            if cell(kr, kc)[0] >= 4:
                                continue
                            out.append(
                                f"[{color}{worker_num}{chr(65 + sr)}{sc + 1}"
                                f"{chr(65 + tr)}{tc + 1}{chr(65 + kr)}{kc + 1}]"
                            )
    return out


def santorini_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    parsed = _santorini_valid_from_string(game_state.get("valid_moves"))
    if parsed:
        return parsed
    board = game_state.get("board")
    if not isinstance(board, list):
        return []
    return _santorini_compute_moves(board, seat)


# ---------------------------------------------------------------------------
# 量子井字棋（QuantumTicTacToe-v0）
#   3×3 棋盘，每手在**两个不同的未固化格**各放一个“幽灵子”（[a,b]）。
#   固化格（board 上已有 X/O）不能再放；只有幽灵子、尚未固化的格仍可放。
# ---------------------------------------------------------------------------

def quantum_tictactoe_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    board = game_state.get("board")
    if not isinstance(board, list) or len(board) != 3:
        return []
    free: list[int] = []
    for r in range(3):
        row = board[r]
        if not isinstance(row, list) or len(row) != 3:
            return []
        for c in range(3):
            if row[c] in ("", None):
                free.append(r * 3 + c)
    out: list[str] = []
    for i, a in enumerate(free):
        for b in free[i + 1:]:
            out.append(f"[{a},{b}]")
    return out


# ---------------------------------------------------------------------------
# 重复囚徒困境（IteratedPrisonersDilemma-v0）
#   conversation 阶段是自由发言（返回空列表，由适配器的 freeText 分支放行）；
#   decision 阶段只有两个动作：[Cooperate] 与 [Defect]。
# ---------------------------------------------------------------------------

def iterated_prisoners_dilemma_moves(game_state: dict[str, Any], seat: int) -> list[str]:
    phase = str(game_state.get("phase") or "").lower()
    if phase == "decision":
        return ["[Cooperate]", "[Defect]"]
    return []


GENERATORS: dict[str, Callable[[dict[str, Any], int], list[str]]] = {
    "checkers": checkers_moves,
    "breakthrough": breakthrough_moves,
    "chopsticks": chopsticks_moves,
    "alquerque": alquerque_moves,
    "chess": chess_moves,
    "ultimate-tictactoe": ultimate_tictactoe_moves,
    "lines-of-action": lines_of_action_moves,
    "liars-dice": liars_dice_moves,
    "texas-holdem": poker_moves,
    "colonel-blotto": colonel_blotto_moves,
    "secret-mafia": secret_mafia_moves,
    "battleship": battleship_moves,
    "santorini": santorini_moves,
    "quantum-tictactoe": quantum_tictactoe_moves,
    "iterated-prisoners-dilemma": iterated_prisoners_dilemma_moves,
}

# 这两家上游在“轮到走的一方无子可走”时不会结束对局（Checkers 还查错了对象，
# 触发时又因 set_winners 签名不对抛 TypeError）；适配器每次合法走子后会按
# GENERATORS 重查对手有没有棋走，没有就判刚走子的一方胜（见 _settle_stalemate）。
STALEMATE_FIXUPS = frozenset({"checkers", "breakthrough"})


def moves_for(game_id: str, game_state: dict[str, Any], seat: int) -> list[str] | None:
    """有精确枚举器的赛制返回动作列表；没有的返回 None（交给通用解析）。"""
    generator = GENERATORS.get(game_id)
    if generator is None:
        return None
    return generator(game_state if isinstance(game_state, dict) else {}, seat)
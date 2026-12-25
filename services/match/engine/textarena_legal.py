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


GENERATORS: dict[str, Callable[[dict[str, Any], int], list[str]]] = {
    "checkers": checkers_moves,
    "breakthrough": breakthrough_moves,
    "chopsticks": chopsticks_moves,
    "alquerque": alquerque_moves,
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
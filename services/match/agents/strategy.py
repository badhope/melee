"""Per-game strategies for built-in players.

The default player used to pick a move by hashing its own name and taking
that index into the legal-move list: an arbitrary move, not a decision.
Measured: 40 tic-tac-toe games all won by the first mover, when optimal
play is a draw, so both sides were playing randomly.

Strategies read only `observation` (already trimmed by visibility), so they
see exactly what an LLM player sees -- the equality fairness tests assert.
"""

from __future__ import annotations

import re
from typing import Any

_EMPTY_TOKENS = {"", ".", "-", " "}


def _cell_token(value: Any) -> str:
    """Normalise a cell to X/O/empty. Upstreams use empty, dot or None."""
    if value is None or value == []:
        return ""
    if isinstance(value, list):
        return _cell_token(value[0]) if value else ""
    text = str(value).strip().strip("[]'\" ")
    return "" if text in _EMPTY_TOKENS else text


def _grid(state: dict):
    board = (state.get("gameState") or {}).get("board")
    if isinstance(board, list) and board and isinstance(board[0], list):
        return board
    return None


def _win_lines(n: int) -> list:
    out = [[(r, c) for c in range(n)] for r in range(n)]
    out += [[(r, c) for r in range(n)] for c in range(n)]
    out.append([(i, i) for i in range(n)])
    out.append([(i, n - 1 - i) for i in range(n)])
    return out


def _winner_on(grid: list, mark: str) -> bool:
    n = len(grid)
    return any(all(_cell_token(grid[r][c]) == mark for r, c in line) for line in _win_lines(n))


def _pick_sorted(moves: list, preferred: list) -> str:
    pool = set(moves)
    for item in preferred:
        if item in pool:
            return item
    return sorted(moves)[0] if moves else ""


def _index_of_move(move: str):
    digits = [ch for ch in str(move) if ch.isdigit()]
    if not digits:
        return None
    value = int("".join(digits))
    return value if 0 <= value <= 8 else None


# 棋盘状态 -> 最佳着法缓存。井字棋最多 3^9 个局面，缓存后整局只算一次；
# 纯函数式策略（局面决定着法）让缓存永远安全。
_TTT_CACHE: dict = {}


def _cache_key(flat: list, mine: str) -> str:
    return "".join(flat) + "|" + mine


def _marks_mine(state: dict, flat: list, marks: list):
    # Infer the mark from piece counts only. X always moves first in this
    # engine, so: equal counts -> X to move; X one ahead -> O to move.
    if not marks:
        return "X"
    counts = {m: flat.count(m) for m in marks}
    if len(marks) == 1:
        return marks[0]
    x_count = counts.get("X", 0)
    o_count = counts.get("O", 0)
    if x_count == o_count:
        return "X"
    return "O" if x_count > o_count else "X"



def tic_tac_toe_move(state: dict, moves: list, *, reverse: bool = False) -> str:
    # Full search on 3x3. Reverse mode flips it: three in a row loses.
    grid = _grid(state)
    if grid is None or len(grid) != 3:
        return sorted(moves)[0] if moves else ""
    flat = [_cell_token(cell) for row in grid for cell in row]
    marks = sorted({m for m in flat if m})
    mine = _marks_mine(state, flat, marks)
    theirs = next((m for m in marks if m != mine), "O" if mine == "X" else "X")

    def winner_now(board: list):
        g = [board[0:3], board[3:6], board[6:9]]
        mine_win = _winner_on(g, mine)
        theirs_win = _winner_on(g, theirs)
        if reverse:
            if mine_win:
                return "theirs"
            if theirs_win:
                return "mine"
        else:
            if mine_win:
                return "mine"
            if theirs_win:
                return "theirs"
        return "draw" if all(board) else None

    def search(board: list, depth: int, maximizing: bool, alpha: int = -10000, beta: int = 10000) -> int:
        # Alpha-beta pruning is load-bearing: without it an empty board is a
        # 9! node search and one decision took over three minutes, turning a
        # 3-minute suite into 18 minutes. With pruning: milliseconds.
        result = winner_now(board)
        if result == "mine":
            return 100 - depth
        if result == "theirs":
            return -100 + depth
        if result == "draw":
            return 0
        empty = [i for i, v in enumerate(board) if not v]
        if maximizing:
            best = -10000
            for i in empty:
                board[i] = mine
                best = max(best, search(board, depth + 1, False, alpha, beta))
                board[i] = ""
                alpha = max(alpha, best)
                if beta <= alpha:
                    break
            return best
        best = 10000
        for i in empty:
            board[i] = theirs
            best = min(best, search(board, depth + 1, True, alpha, beta))
            board[i] = ""
            beta = min(beta, best)
            if beta <= alpha:
                break
        return best

    key = _cache_key(flat, mine) + ("|rev" if reverse else "")
    cached = _TTT_CACHE.get(key)
    if cached is not None:
        index = _index_of_move(cached)
        if index is not None and not flat[index]:
            return cached

    best_move, best_score = None, -10000
    for move in sorted(moves):
        index = _index_of_move(move)
        if index is None or flat[index]:
            continue
        flat[index] = mine
        score = search(flat, 0, False)
        flat[index] = ""
        if score > best_score:
            best_move, best_score = move, score
    result = best_move or (sorted(moves)[0] if moves else "")
    if result:
        _TTT_CACHE[key] = result
    return result


def nim_move(state: dict, moves: list) -> str:
    # Optimal Nim: clear the xor sum. At xor 0 we are lost, play any move.
    piles = (state.get("gameState") or {}).get("piles")
    if not isinstance(piles, list) or not piles:
        return sorted(moves)[0] if moves else ""
    counts = [int(p) for p in piles if isinstance(p, int) or str(p).isdigit()]
    xor_all = 0
    for c in counts:
        xor_all ^= c
    if xor_all == 0:
        return sorted(moves)[0] if moves else ""
    for index, count in enumerate(counts):
        target = count ^ xor_all
        if target < count:
            return _pick_sorted(moves, ["[{} {}]".format(index + 1, count - target)])
    return sorted(moves)[0] if moves else ""


def _connect4_candidates(grid: list, moves: list) -> list:
    cols = len(grid[0]) if grid else 0
    open_cols = [c for c in range(cols) if not _cell_token(grid[0][c])]
    if not moves:
        return ["[col {}]".format(c) for c in open_cols]
    out = []
    for c in open_cols:
        for move in moves:
            nums = re.findall(r"\d+", move)
            if nums and int(nums[-1]) == c:
                out.append(move)
                break
    return out or list(moves)


def _cf_col(move: str) -> int:
    nums = re.findall(r"\d+", str(move))
    return int(nums[-1]) if nums else -1


def connect_four_move(state: dict, moves: list) -> str:
    # Win now > block their four > prefer the centre column.
    grid = _grid(state)
    if grid is None:
        return sorted(moves)[0] if moves else ""
    rows, cols = len(grid), len(grid[0])
    flat = [_cell_token(c) for row in grid for c in row]
    marks = sorted({m for m in flat if m})
    cand = _connect4_candidates(grid, moves)
    if not cand:
        return ""
    if not marks:
        center = cols // 2
        return cand[center] if len(cand) > center else cand[0]
    # 旧实现写死 `mine = "X"`，执 O 的一方会「帮对手先算赢、帮对手堵四」：
    # 落子填的是 X 的棋，赢棋判定自然全错。按已落子数推断（X 先手）：
    # 两边子数相等轮到 X，X 多一子轮到 O。
    mine = _marks_mine(state, flat, marks) if ("X" in marks or "O" in marks) else marks[0]
    theirs = next((m for m in marks if m != mine), "O" if mine == "X" else "X")
    board = [[_cell_token(c) for c in row] for row in grid]

    def drop(col: int, mark: str):
        for r in range(rows - 1, -1, -1):
            if not board[r][col]:
                board[r][col] = mark
                return r
        return None

    def four(mark: str) -> bool:
        for r in range(rows):
            for c in range(cols):
                for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                    cells = [(r + dr * i, c + dc * i) for i in range(4)]
                    if all(0 <= rr < rows and 0 <= cc < cols and board[rr][cc] == mark for rr, cc in cells):
                        return True
        return False

    for move in cand:
        col = _cf_col(move)
        if col < 0:
            continue
        r = drop(col, mine)
        if r is not None:
            win = four(mine)
            board[r][col] = ""
            if win:
                return move
    for move in cand:
        col = _cf_col(move)
        if col < 0:
            continue
        r = drop(col, theirs)
        if r is not None:
            threat = four(theirs)
            board[r][col] = ""
            if threat:
                return move
    center = cols // 2
    return sorted(cand, key=lambda m: abs(_cf_col(m) - center))[0]


def _parse_coords(move: str):
    nums = re.findall(r"\d+", str(move))
    if len(nums) < 2:
        return None
    return int(nums[0]), int(nums[1])


def othello_move(state: dict, moves: list) -> str:
    # Corners are gold; the squares next to a corner hand the opponent one.
    grid = _grid(state)
    if grid is None:
        return sorted(moves)[0] if moves else ""
    n = len(grid)
    corners = {(0, 0), (0, n - 1), (n - 1, 0), (n - 1, n - 1)}
    # 紧邻角（对角一步）最危险：直接送对手一个角；再外一圈只是次差。
    near = set()
    outer = set()
    for cr, cc in corners:
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr, cc2 = cr + dr, cc + dc
                if not (0 <= rr < n and 0 <= cc2 < n) or (rr, cc2) in corners:
                    continue
                near.add((rr, cc2))
    for cr, cc in corners:
        for dr in (-2, -1, 0, 1, 2):
            for dc in (-2, -1, 0, 1, 2):
                rr, cc2 = cr + dr, cc + dc
                if not (0 <= rr < n and 0 <= cc2 < n):
                    continue
                if (rr, cc2) in corners or (rr, cc2) in near:
                    continue
                outer.add((rr, cc2))
    scored = []
    for move in moves:
        coords = _parse_coords(move)
        if coords is None:
            continue
        r, c = coords
        if (r, c) in corners:
            score = 100
        elif (r, c) in near:
            score = -50
        elif (r, c) in outer:
            score = -20
        elif r in (0, n - 1) or c in (0, n - 1):
            score = 20
        else:
            score = 0
        scored.append((-score, move))
    if not scored:
        return sorted(moves)[0] if moves else ""
    scored.sort()
    return scored[0][1]


def _own_value(state: dict, key: str, *, first_from_list: bool = False):
    """从 player_cards / player_hands 里取“自己的”那一项。

    字典按座位号优先匹配，座位号对不上就回落到同序号；列表型牌局
    只有一张/一组公共列表时直接取。取不到返回 None。
    """
    values = (state.get("gameState") or {}).get(key)
    raw = None
    if isinstance(values, dict):
        raw = values.get(state.get("you"))
        if raw is None:
            players = state.get("players") or []
            you = state.get("you")
            if you in players:
                idx = players.index(you)
                raw = values.get(idx + 1) or values.get(idx)
        if raw is None:
            raw = next(iter(values.values()), None)
    elif isinstance(values, list) and values:
        raw = values[0] if first_from_list else values
    return raw


def _card_of(state: dict) -> str:
    raw = _own_value(state, "player_cards", first_from_list=True)
    return str(raw or "").strip("[]'\" ").upper()[:1]


def kuhn_move(state: dict, moves: list) -> str:
    # Approximate equilibrium: K raises, Q calls, J bluffs only on small pots.
    rank = _card_of(state)
    gs = state.get("gameState") or {}
    pot = int(gs.get("pot") or 0)
    round_no = int(gs.get("current_round") or 0)
    aggressive = [m for m in moves if "raise" in m.lower() or "bet" in m.lower()]
    passive = [m for m in moves if m not in aggressive]
    if rank == "K":
        return _pick_sorted(moves, aggressive) if aggressive else (sorted(moves)[0] if moves else "")
    if rank == "J":
        if aggressive and pot <= 2 and round_no % 2 == 0:
            return _pick_sorted(moves, aggressive)
        return _pick_sorted(moves, passive) if passive else (sorted(moves)[0] if moves else "")
    call = [m for m in moves if "call" in m.lower() or "check" in m.lower()]
    return _pick_sorted(moves, call or passive) if (call or passive) else (sorted(moves)[0] if moves else "")


def _hand_of(state: dict) -> list:
    raw = _own_value(state, "player_hands")
    return [str(x) for x in raw] if isinstance(raw, list) else []

def gops_move(state: dict, moves: list) -> str:
    # Spend a big card on a big prize, a small card on a small prize.
    gs = state.get("gameState") or {}
    mine = _hand_of(state)
    try:
        prize = int(str(gs.get("current_prize")).strip("[]'\" "))
    except (TypeError, ValueError):
        prize = 7

    def rank(card: str) -> int:
        text = str(card).strip("[]'\" ").upper()
        table = {"A": 14, "K": 13, "Q": 12, "J": 11}
        if text in table:
            return table[text]
        try:
            return int(text)
        except ValueError:
            return 0

    if not mine:
        return sorted(moves)[0] if moves else ""
    ordered = sorted(mine, key=rank)
    want = ordered[-1] if prize >= 8 else ordered[0]
    return _pick_sorted(moves, ["[{}]".format(want)])


def _move_numbers(move: str) -> list[int]:
    return [int(token) for token in re.findall(r"-?\d+", str(move))]


def checkers_move(state: dict, moves: list) -> str:
    """西洋跳棋：能跳吃就跳吃（局面收敛、观赛有爆点），否则取字典序第一步。"""
    jumps = []
    for move in moves:
        nums = _move_numbers(move)
        if len(nums) == 4 and abs(nums[0] - nums[2]) == 2:
            jumps.append(move)
    return sorted(jumps)[0] if jumps else sorted(moves)[0]


def breakthrough_move(state: dict, moves: list) -> str:
    """突破棋：优先吃子；否则把离对方底线最近的棋子再往前推一步。"""
    board = (state.get("gameState") or {}).get("board")
    if not isinstance(board, list) or len(board) != 8:
        return sorted(moves)[0]
    best: tuple | None = None
    for move in moves:
        match = re.fullmatch(r"\[([a-h])([1-8])([a-h])([1-8])\]", str(move).lower())
        if not match:
            continue
        from_file, from_rank, to_file, to_rank = match.groups()
        fr, fc = int(from_rank) - 1, ord(from_file) - 97
        tr, tc = int(to_rank) - 1, ord(to_file) - 97
        try:
            piece = str(board[fr][fc])
            target = str(board[tr][tc])
        except (IndexError, TypeError):
            continue
        capture = target not in ("", "None")
        # 白棋向上（行号越大越靠近黑方底线），黑棋向下：各自的“推进度”方向相反。
        progress = tr if piece == "W" else (7 - tr)
        candidate = ((1 if capture else 0, progress), move)
        if best is None or candidate > best:
            best = candidate
    return best[1] if best else sorted(moves)[0]


def alquerque_move(state: dict, moves: list) -> str:
    """阿尔克棋：能跳吃就跳吃（+10 分），否则取字典序第一步。"""
    jumps = []
    for move in moves:
        parts = re.findall(r"[a-e][1-5]", str(move).lower())
        if len(parts) == 2:
            dr = abs(int(parts[0][1]) - int(parts[1][1]))
            dc = abs(ord(parts[0][0]) - ord(parts[1][0]))
            if max(dr, dc) == 2:
                jumps.append(move)
    return sorted(jumps)[0] if jumps else sorted(moves)[0]




# ---- 1.17.0 内置第三批：点格棋 / 直棋 / Tak ----


def _dots_parse(move: str):
    parts = re.findall(r"[HV]|\d+", str(move).upper())
    if len(parts) != 3 or parts[0] not in {"H", "V"}:
        return None
    try:
        return parts[0], int(parts[1]), int(parts[2])
    except ValueError:
        return None


def dots_and_boxes_move(state: dict, moves: list) -> str:
    """点格棋：能补格先补（尽量一格多补），否则挑最少送三边的安全线。"""
    gs = state.get("gameState") or {}
    h, v, boxes = gs.get("h"), gs.get("v"), gs.get("boxes")
    if not isinstance(h, list) or not isinstance(v, list) or not isinstance(boxes, list) or not boxes:
        return sorted(moves)[0]
    size = len(boxes)
    seat = int(state.get("yourSeat") or 0)

    def evaluate(move: str):
        parsed = _dots_parse(move)
        if parsed is None:
            return None
        direction, r, c = parsed
        hh = [row[:] for row in h]
        vv = [row[:] for row in v]
        if direction == "H":
            if not (0 <= r <= size and 0 <= c < size) or hh[r][c] is not None:
                return None
            hh[r][c] = seat
            adjacent = [(br, bc) for br, bc in ((r - 1, c), (r, c)) if 0 <= br < size]
        else:
            if not (0 <= r < size and 0 <= c <= size) or vv[r][c] is not None:
                return None
            vv[r][c] = seat
            adjacent = [(br, bc) for br, bc in ((r, c - 1), (r, c)) if 0 <= bc < size]
        gains = 0
        threes = 0
        for br, bc in adjacent:
            if boxes[br][bc] is not None:
                continue
            filled = sum(
                1
                for edge in (hh[br][bc], hh[br + 1][bc], vv[br][bc], vv[br][bc + 1])
                if edge is not None
            )
            if filled == 4:
                gains += 1
            elif filled == 3:
                threes += 1
        return gains, threes, move

    scored = [item for item in (evaluate(m) for m in moves) if item is not None]
    if not scored:
        return sorted(moves)[0]
    best_gain = max(item[0] for item in scored)
    if best_gain > 0:
        pool = [item for item in scored if item[0] == best_gain]
        return min(pool, key=lambda item: (item[1], item[2]))[2]
    return min(scored, key=lambda item: (item[1], item[2]))[2]


def nine_mens_morris_move(state: dict, moves: list) -> str:
    """直棋：成三优先，其次封堵对方成三与累计两连；吃子挑最能削弱对方威胁的。"""
    gs = state.get("gameState") or {}
    board0 = gs.get("board")
    mills = gs.get("mills")
    if not isinstance(board0, dict) or not isinstance(mills, list) or not mills:
        return sorted(moves)[0]
    edges = gs.get("edges")
    adjacency: dict[str, list[str]] = {}
    if isinstance(edges, list):
        for edge in edges:
            if isinstance(edge, (list, tuple)) and len(edge) == 2:
                adjacency.setdefault(edge[0], []).append(edge[1])
                adjacency.setdefault(edge[1], []).append(edge[0])
    seat = int(state.get("yourSeat") or 0)
    opp = 1 - seat

    def evaluate(bd: dict) -> float:
        score = 0.0
        lines = mills
        for line in lines:
            vals = [bd.get(p) for p in line]
            own = sum(1 for x in vals if x == seat)
            theirs = sum(1 for x in vals if x == opp)
            empty = sum(1 for x in vals if x is None)
            if own == 3:
                score += 1200
            elif own == 2 and empty == 1:
                score += 42
            if theirs == 3:
                score -= 1400
            elif theirs == 2 and empty == 1:
                score -= 70
        for value in bd.values():
            if value is None:
                continue
            if value == seat:
                score += 4
            elif value == opp:
                score -= 4
        # 机动性：己方棋子可走到相邻空点越多越好（布子/走子通用的小加分）。
        for pid, value in bd.items():
            if value != seat:
                continue
            for other in adjacency.get(pid, []):
                if bd.get(other) is None:
                    score += 1.5
        return score

    scored = []
    for move in moves:
        text = str(move).strip().strip("[]").lower()
        parts = text.split()
        if not parts:
            continue
        bd = dict(board0)
        action = parts[0]
        if action == "capture" and len(parts) == 2 and parts[1] in bd:
            if bd[parts[1]] != opp:
                continue
            bd[parts[1]] = None
            # 吃子后从当前走子方的视角评估。
            scored.append((evaluate(bd), move))
        elif action == "place" and len(parts) == 2 and parts[1] in bd:
            if bd[parts[1]] is not None:
                continue
            bd[parts[1]] = seat
            scored.append((evaluate(bd), move))
        elif action == "move" and len(parts) == 3 and parts[1] in bd and parts[2] in bd:
            if bd[parts[1]] != seat or bd[parts[2]] is not None:
                continue
            bd[parts[2]] = seat
            bd[parts[1]] = None
            scored.append((evaluate(bd), move))
    if not scored:
        return sorted(moves)[0]
    best = min(scored, key=lambda item: (-item[0], str(item[1])))
    return best[1]


def _tak_top(piece: str) -> tuple[str, int]:
    return piece[0], int(piece[-1])


def _tak_apply_candidate(board: list, seat: int, move: str):
    """在棋盘副本上执行一个合法候选动作（不做合法性校验，候选来自引擎）。"""
    text = str(move).strip().strip("[]")
    parts = text.split()
    if not parts:
        return None, False
    copy_board = [[list(cell) for cell in row] for row in board]
    flattened = False
    if parts[0].lower() == "place" and len(parts) == 4:
        r, c, piece = int(parts[1]), int(parts[2]), parts[3].upper()
        copy_board[r][c].append(f"{piece}{seat}")
        return copy_board, flattened
    if parts[0].lower() != "move" or len(parts) < 5:
        return None, False
    sr, sc = int(parts[1]), int(parts[2])
    direction = parts[3].upper()
    counts = [int(x) for x in parts[4:]]
    dr, dc = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}.get(direction, (0, 0))
    source = copy_board[sr][sc]
    total = sum(counts)
    carried = source[-total:]
    copy_board[sr][sc] = source[:-total]
    remain = list(carried)
    r, c = sr, sc
    for drop in counts:
        r += dr
        c += dc
        group = remain[:drop]
        remain = remain[drop:]
        dest = copy_board[r][c]
        if dest and dest[-1][0] == "W" and drop == 1 and group and group[0][0] == "C":
            dest[-1] = "F" + dest[-1][-1]
            flattened = True
        dest.extend(group)
    return copy_board, flattened


def _tak_eval(board: list, seat: int, opp: int) -> float:
    size = len(board)
    from ..engine.tak import _has_road

    if _has_road(board, seat, size):
        return 100000.0
    if _has_road(board, opp, size):
        return -100000.0

    def owned(r: int, c: int, who: int) -> bool:
        cell = board[r][c]
        if not cell:
            return False
        kind, owner = _tak_top(cell[-1])
        return owner == who and kind in {"F", "C"}

    score = 0.0
    for r in range(size):
        for c in range(size):
            cell = board[r][c]
            if cell:
                kind, owner = _tak_top(cell[-1])
                value = 5.0 + (4.0 if kind in {"F", "C"} else 0.0) - 0.4 * (len(cell) - 1)
                score += value if owner == seat else -value
            if r + 1 < size:
                if owned(r, c, seat) and owned(r + 1, c, seat):
                    score += 8.0
                if owned(r, c, opp) and owned(r + 1, c, opp):
                    score -= 5.0
            if c + 1 < size:
                if owned(r, c, seat) and owned(r, c + 1, seat):
                    score += 8.0
                if owned(r, c, opp) and owned(r, c + 1, opp):
                    score -= 5.0
    # 行/列道路潜力：一条线里己方顶子越多、无对方阻挡，就越接近道路。
    for r in range(size):
        row = [owned(r, c, seat) for c in range(size)]
        row_opp = [owned(r, c, opp) for c in range(size)]
        own_count = sum(row)
        if own_count and not any(row[c] and row_opp[c] for c in range(size)):
            if not any(owned(r, c, opp) for c in range(size)):
                score += own_count * own_count * 2.5
        opp_count = sum(row_opp)
        if opp_count and not any(owned(r, c, seat) for c in range(size)):
            score -= opp_count * opp_count * 2.5
    for c in range(size):
        own_count = sum(1 for r in range(size) if owned(r, c, seat))
        opp_count = sum(1 for r in range(size) if owned(r, c, opp))
        if own_count and not any(owned(r, c, opp) for r in range(size)):
            score += own_count * own_count * 2.5
        if opp_count and not any(owned(r, c, seat) for r in range(size)):
            score -= opp_count * opp_count * 2.5
    return score


def tak_move(state: dict, moves: list) -> str:
    """Tak：一步搜索评估（道路 > 连通/两连/无阻线路 > 吃子转换），兼顾压平墙奖励。"""
    gs = state.get("gameState") or {}
    board0 = gs.get("board")
    if not isinstance(board0, list) or not board0 or not isinstance(board0[0], list):
        return sorted(moves)[0]
    seat = int(state.get("yourSeat") or 0)
    opp = 1 - seat
    best_move = sorted(moves)[0]
    best_score = float("-inf")
    for move in moves:
        board, flattened = _tak_apply_candidate(board0, seat, move)
        if board is None:
            continue
        score = _tak_eval(board, seat, opp)
        if flattened:
            score += 25.0
        if score > best_score or (score == best_score and str(move) < str(best_move)):
            best_score = score
            best_move = move
    return best_move




# ---- 1.18.0 第四批：Clobber / 五子连珠（Chess Openings 沿用国际象棋回退） ----


def _clobber_mobility(board: list, mark: str, rows: int, cols: int) -> int:
    enemy = "O" if mark == "X" else "X"
    total = 0
    for r in range(rows):
        for c in range(cols):
            if board[r][c] != mark:
                continue
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols and board[nr][nc] == enemy:
                    total += 1
    return total


def clobber_move(state: dict, moves: list) -> str:
    """Clobber：每步必吃子，选让对手下一步最没得吃、自己后续最有得吃的一步。"""
    gs = state.get("gameState") or {}
    board0 = gs.get("board")
    if not isinstance(board0, list) or not board0 or not isinstance(board0[0], list):
        return sorted(moves)[0]
    rows, cols = len(board0), len(board0[0])
    seat = int(state.get("yourSeat") or 0)
    own, enemy = ("X", "O") if seat == 0 else ("O", "X")
    scored = []
    for move in moves:
        parts = [x for x in re.findall(r"\d+", str(move))]
        if len(parts) != 4:
            continue
        r1, c1, r2, c2 = (int(x) for x in parts)
        if not (0 <= r1 < rows and 0 <= c1 < cols and 0 <= r2 < rows and 0 <= c2 < cols):
            continue
        if board0[r1][c1] != own or board0[r2][c2] != enemy:
            continue
        board = [row[:] for row in board0]
        board[r2][c2] = own
        board[r1][c1] = ""
        opp_mobility = _clobber_mobility(board, enemy, rows, cols)
        own_mobility = _clobber_mobility(board, own, rows, cols)
        own_count = sum(1 for row in board for cell in row if cell == own)
        enemy_count = sum(1 for row in board for cell in row if cell == enemy)
        score = -opp_mobility * 14 + own_mobility * 9 + (own_count - enemy_count) * 3
        if opp_mobility == 0:
            score += 100000
        scored.append((score, move))
    if not scored:
        return sorted(moves)[0]
    best = min(scored, key=lambda item: (-item[0], str(item[1])))
    return best[1]


def _five_run(board: list, r: int, c: int, mark: str, rows: int, cols: int) -> tuple[int, int]:
    """假设 (r,c) 放下 mark 后，返回（最长连续长度，开放端数）。"""
    best_len = 1
    best_open = 0
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        length = 1
        opens = 0
        for step in (1, -1):
            nr, nc = r + step * dr, c + step * dc
            while 0 <= nr < rows and 0 <= nc < cols and board[nr][nc] == mark:
                length += 1
                nr += step * dr
                nc += step * dc
            if 0 <= nr < rows and 0 <= nc < cols and not board[nr][nc]:
                opens += 1
        if length > best_len or (length == best_len and opens > best_open):
            best_len, best_open = length, opens
    return best_len, best_open


def five_in_a_row_move(state: dict, moves: list) -> str:
    """五子连珠：先找自己立即五连，再堵对手立即五连，然后按连续子形与开放端打分。"""
    gs = state.get("gameState") or {}
    board0 = gs.get("board")
    if not isinstance(board0, list) or not board0 or not isinstance(board0[0], list):
        return sorted(moves)[0]
    rows, cols = len(board0), len(board0[0])
    seat = int(state.get("yourSeat") or 0)
    own, enemy = ("X", "O") if seat == 0 else ("O", "X")

    def score_at(board: list, r: int, c: int, mark: str) -> float:
        length, opens = _five_run(board, r, c, mark, rows, cols)
        if length >= 5:
            return 1_000_000_000.0
        if length == 4:
            return 120000.0 if opens >= 1 else 20000.0
        if length == 3:
            return 9000.0 if opens == 2 else 1400.0
        if length == 2:
            return 650.0 if opens == 2 else 110.0
        return 24.0 if opens else 4.0

    scored = []
    center_r, center_c = (rows - 1) / 2, (cols - 1) / 2
    for move in moves:
        nums = re.findall(r"\d+", str(move))
        if len(nums) != 2:
            continue
        r, c = int(nums[0]), int(nums[1])
        if not (0 <= r < rows and 0 <= c < cols) or board0[r][c]:
            continue
        board = [row[:] for row in board0]
        board[r][c] = own
        own_score = score_at(board, r, c, own)
        if own_score >= 1_000_000_000.0:
            total = own_score
        else:
            board[r][c] = ""
            block_score = score_at(board, r, c, enemy)
            if block_score >= 1_000_000_000.0:
                total = 500_000_000.0 + own_score
            else:
                total = own_score + block_score * 0.08
            # 中心与靠近已有棋子的位置略加分，避免开局散落四角。
            total += (rows + cols - abs(r - center_r) - abs(c - center_c)) * 0.5
        scored.append((total, move))
    if not scored:
        return sorted(moves)[0]
    best = min(scored, key=lambda item: (-item[0], str(item[1])))
    return best[1]


def _parse_ints(move: str) -> list[int]:
    out = []
    for token in re.findall(r"-?\d+", str(move or "")):
        out.append(int(token))
    return out


def go_move(state: dict, moves: list) -> str:
    """9×9 围棋：避开 pass，优先中心/接触点，直到棋盘填满或只剩 pass。"""
    board = (state.get("gameState") or {}).get("board") or []
    candidates = [m for m in moves if str(m).strip() != "[pass]"]
    if not candidates:
        return "[pass]"
    rows = len(board) or 9
    cols = len(board[0]) if board and isinstance(board[0], list) else 9
    center = (rows - 1) / 2.0

    def score(move: str) -> tuple[float, str]:
        nums = _parse_ints(move)
        if len(nums) != 2:
            return (-1e9, move)
        r, c = nums
        total = -(abs(r - center) + abs(c - center)) * 0.8
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and board[nr][nc]:
                total += 2.0 if board[nr][nc] != ("B" if state.get("yourColor") == "B" else "W") else 1.0
        return (total, move)

    return max(candidates, key=score)


def dark_hex_move(state: dict, moves: list) -> str:
    board = (state.get("gameState") or {}).get("board") or []
    rows = (state.get("gameState") or {}).get("rows") or 7
    cols = (state.get("gameState") or {}).get("cols") or 7
    mid = (rows - 1) / 2.0

    def score(move: str) -> tuple[float, str]:
        nums = _parse_ints(move)
        if len(nums) != 2:
            return (-1e9, move)
        r, c = nums
        cell = board[r][c] if 0 <= r < rows and 0 <= c < cols else ""
        known_block = 2.0 if cell == "?" else 0.0
        return (-(abs(r - mid) + abs(c - mid)) - known_block, move)

    return max(moves, key=score)


def stratego_move(state: dict, moves: list) -> str:
    board = (state.get("gameState") or {}).get("board") or []
    seat = state.get("yourSeat") or 0
    rows = len(board) or 10

    def score(move: str) -> tuple[float, str]:
        nums = _parse_ints(move)
        if len(nums) != 4:
            return (-1e9, move)
        r1, c1, r2, c2 = nums
        target = board[r2][c2] if 0 <= r2 < rows and board and 0 <= c2 < len(board[r2]) else ""
        value = 0.0
        if target == "?":
            value += 4.0
        elif target:
            value += 5.0
        # 向前推进：seat0 向行号增大方向，seat1 向行号减小方向。
        value += (r2 - r1) * (1.5 if seat == 0 else -1.5)
        return (value, move)

    return max(moves, key=score)


def catan_move(state: dict, moves: list) -> str:
    game_state = state.get("gameState") or {}
    hexes = game_state.get("hexes") or []
    vertices = {v["id"]: v for v in (game_state.get("vertices") or [])}
    pips = {2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 8: 5, 9: 4, 10: 3, 11: 2, 12: 1}

    def settle_choice(candidates: list[str]) -> str:
        def score(move: str) -> tuple[float, str]:
            nums = _parse_ints(move)
            if not nums or nums[0] not in vertices:
                return (-1.0, move)
            total = 0.0
            seen = set()
            for hid in vertices[nums[0]].get("hexes", []):
                if 0 <= hid < len(hexes):
                    h = hexes[hid]
                    total += pips.get(h.get("number"), 0)
                    if h.get("terrain") not in seen:
                        seen.add(h.get("terrain"))
                        total += 1.0
            return (total, move)
        return max(candidates, key=score)

    def first(prefix: str):
        for move in moves:
            if str(move).startswith(prefix):
                return move
        return None

    if any(str(m).startswith("[roll") for m in moves):
        return next(m for m in moves if str(m).startswith("[roll"))
    if any(str(m).startswith("[robber") for m in moves):
        return next(m for m in moves if str(m).startswith("[robber"))
    settles = [m for m in moves if str(m).startswith("[settle")]
    if settles:
        return settle_choice(settles)
    for prefix in ("[road", "[city"):
        found = first(prefix)
        if found:
            return found
    return "[end]" if "[end]" in moves else moves[0]


def diplomacy_move(state: dict, moves: list) -> str:
    # 优先向相邻领地推进，制造占领与对撞；没有 move 时原地驻守。
    for move in moves:
        if str(move).startswith("[move"):
            return move
    for move in moves:
        if str(move).startswith("[hold"):
            return move
    return moves[0]


def avalon_move(state: dict, moves: list) -> str:
    if any(str(m).startswith("[team") for m in moves):
        return next(m for m in moves if str(m).startswith("[team"))
    if "[approve]" in moves:
        return "[approve]"
    role = state.get("yourRole")
    if "[success]" in moves or "[fail]" in moves:
        if role in {"assassin", "morgana"} and "[fail]" in moves:
            return "[fail]"
        if "[success]" in moves:
            return "[success]"
    for move in moves:
        if str(move).startswith("[assassinate"):
            return move
    return moves[0]


def bargaining_move(state: dict, moves: list) -> str:
    if "[accept]" in moves:
        return "[accept]"
    for move in moves:
        if str(move).startswith("[offer"):
            return move
    return moves[0]


def word_association_move(state: dict, moves: list) -> str:
    if state.get("isClueGiver") and state.get("targetCategory"):
        clue = f"[clue {state['targetCategory']}]"
        if clue in moves:
            return clue
    if any(str(m).startswith("[clue") for m in moves):
        return moves[0]
    clue = ((state.get("gameState") or {}).get("clue")) or ""
    candidates = (state.get("gameState") or {}).get("candidates") or []
    try:
        from ..engine.word_association import WORD_BANK

        match = next((w for w in candidates if w in WORD_BANK.get(clue, ())), None)
        if match and f"[guess {match}]" in moves:
            return f"[guess {match}]"
    except Exception:  # noqa: BLE001 - 策略失败退回首个合法动作
        pass
    return moves[0]


def word_art_move(state: dict, moves: list) -> str:
    if any(str(m).startswith("[draw") for m in moves):
        target = state.get("target")
        motifs = state.get("motifs") or []
        if target in motifs:
            idx = motifs.index(target) + 1
            choice = f"[draw {idx}]"
            if choice in moves:
                return choice
        return moves[0]
    return moves[0]


def coin_game_move(state: dict, moves: list) -> str:
    board = state.get("ownBoard") or []
    team_prefs = set(state.get("teamPrefs") or [])
    seat = state.get("yourSeat") or 0
    mark = ("A", "B") if seat in (0, 1) else ("C", "D")
    local_mark = mark[seat % 2]
    pos = None
    for r, row in enumerate(board):
        for c, cell in enumerate(row):
            if cell == local_mark:
                pos = (r, c)
    if pos is None:
        return "[stand]" if "[stand]" in moves else moves[0]
    deltas = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1), "stand": (0, 0)}
    sym = {"R": "red", "B": "blue", "Y": "yellow"}

    def score(move: str) -> tuple[float, str]:
        action = str(move).strip("[] ")
        dr, dc = deltas.get(action, (0, 0))
        nr, nc = pos[0] + dr, pos[1] + dc
        if not (0 <= nr < len(board) and 0 <= nc < len(board[0])):
            return (-10.0, move)
        cell = board[nr][nc]
        if cell in mark:
            return (-9.0, move)
        if cell in sym:
            return ((5.0 if sym[cell] in team_prefs else -5.0), move)
        return (0.0 if action != "stand" else -0.1, move)

    return max(moves, key=score)


STRATEGIES = {
    "tic-tac-toe": lambda s, m: tic_tac_toe_move(s, m),
    "reverse-tic-tac-toe": lambda s, m: tic_tac_toe_move(s, m, reverse=True),
    "wild-tic-tac-toe": lambda s, m: tic_tac_toe_move(s, m),
    "nim": nim_move,
    "connect-four": connect_four_move,
    "othello": othello_move,
    "kuhn-poker": kuhn_move,
    "game-of-pure-strategy": gops_move,
    "checkers": checkers_move,
    "breakthrough": breakthrough_move,
    "alquerque": alquerque_move,
    "dots-and-boxes": dots_and_boxes_move,
    "nine-mens-morris": nine_mens_morris_move,
    "tak": tak_move,
    "clobber": clobber_move,
    "five-in-a-row": five_in_a_row_move,
    "go": go_move,
    "dark-hex": dark_hex_move,
    "stratego": stratego_move,
    "catan": catan_move,
    "diplomacy": diplomacy_move,
    "avalon": avalon_move,
    "bargaining": bargaining_move,
    "word-association": word_association_move,
    "word-art": word_art_move,
    "coin-game": coin_game_move,
}


def move_for(game_id: str, state: dict, moves: list):
    """Return a strategy move, or None when this game has no strategy yet."""
    handler = STRATEGIES.get(game_id)
    if handler is None or not moves:
        return None
    try:
        choice = handler(state, moves)
    except Exception:  # noqa: BLE001 - a strategy bug must not hang a match
        return None
    return choice if choice in set(moves) else None

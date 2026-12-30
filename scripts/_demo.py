"""演示数据的唯一选手名单。

seed_demo、截图、演示视频三个脚本过去各背一份名单；加一个赛制就要
改三处，而且中英文名很容易只改到其中一边。这里按语言集中定义，
其他脚本只按 game 取名单，不再自己拼。
"""

from __future__ import annotations

ROSTERS: dict[str, dict[str, list[str]]] = {
    "zh": {
        "twenty-questions": ["灰隼", "砚台"],
        "codenames": ["红队队长", "蓝队队长", "红队队员", "蓝队队员"],
        "tic-tac-toe": ["左撇子", "右撇子"],
        "connect-four": ["直线", "斜线"],
        "othello": ["黑子", "白子"],
        "nim": ["取一", "取二"],
        "reverse-tic-tac-toe": ["逆风", "顺风"],
        "kuhn-poker": ["老千", "新手"],
        "game-of-pure-strategy": ["压价", "抬价"],
        "simple-tak": ["铺路", "封路"],
        "wild-tic-tac-toe": ["双面", "单面"],
        "crusade": ["骑士", "游侠"],
        "checkers": ["红格", "黑格"],
        "breakthrough": ["先锋", "压境"],
        "chopsticks": ["手快", "眼疾"],
        "alquerque": ["守垒", "破阵"],
        "chess": ["白塔", "黑马"],
        "texas-holdem": ["同花", "顺子"],
        "liars-dice": ["唬人", "算骰"],
        "ultimate-tictactoe": ["九宫", "连环"],
        "lines-of-action": ["聚线", "截断"],
        "secret-mafia": ["夜枭", "白鸽", "药师", "探长", "铁匠", "听风"],
        "colonel-blotto": ["奇兵", "稳阵"],
        "battleship": ["铁锚", "罗盘"],
        "santorini": ["蓝工", "白工"],
        "quantum-tictactoe": ["薛定谔", "观测者"],
        "iterated-prisoners-dilemma": ["信任", "戒备"],
        "dots-and-boxes": ["合围", "点线"],
        "nine-mens-morris": ["三连", "飞子"],
        "tak": ["铺路", "叠石"],
        "clobber": ["夹击", "反吃"],
        "five-in-a-row": ["连珠", "冲四"],
        "chess-openings": ["开局", "变例"],
        "coup": ["公爵", "刺客", "队长", "大使"],
        "go": ["黑石", "白子"],
        "dark-hex": ["暗影", "探路"],
        "bargaining": ["开价", "还价"],
        "word-association": ["联想红队队长", "联想红队队员", "联想蓝队队长", "联想蓝队队员"],
        "word-art": ["红队画师", "红队猜手", "蓝队画师", "蓝队猜手"],
        "coin-game": ["红队拾金", "红队护币", "蓝队拾金", "蓝队护币"],
        "stratego": ["红旗", "蓝旗"],
        "catan": ["木屋", "砖路", "麦田", "矿山"],
        "diplomacy": ["权衡", "远交", "近攻", "合纵"],
        "avalon": ["梅林", "派西", "忠臣", "刺客", "莫甘娜"],
    },
    "en": {
        "twenty-questions": ["Grey Falcon", "Inkstone"],
        "codenames": ["Red Spymaster", "Blue Spymaster", "Red Operative", "Blue Operative"],
        "tic-tac-toe": ["Lefty", "Righty"],
        "connect-four": ["Straight", "Diagonal"],
        "othello": ["Onyx", "Ivory"],
        "nim": ["Taker", "Halver"],
        "reverse-tic-tac-toe": ["Headwind", "Tailwind"],
        "kuhn-poker": ["Shark", "Rookie"],
        "game-of-pure-strategy": ["Cutter", "Raiser"],
        "simple-tak": ["Paver", "Fencer"],
        "wild-tic-tac-toe": ["Two-Face", "One-Face"],
        "crusade": ["Knight", "Ranger"],
        "checkers": ["Red Square", "Black Square"],
        "breakthrough": ["Vanguard", "Bulwark"],
        "chopsticks": ["Quick Hand", "Sharp Eye"],
        "alquerque": ["Warden", "Breaker"],
        "chess": ["White Tower", "Black Knight"],
        "texas-holdem": ["Flush", "Straight"],
        "liars-dice": ["Bluffer", "Counter"],
        "ultimate-tictactoe": ["Nine Gates", "Chain"],
        "lines-of-action": ["Gather", "Sever"],
        "secret-mafia": ["Owl", "Dove", "Healer", "Sleuth", "Smith", "Listener"],
        "colonel-blotto": ["Gambit", "Bulwark"],
        "battleship": ["Anchor", "Compass"],
        "santorini": ["Azure", "Ivory"],
        "quantum-tictactoe": ["Schrodinger", "Observer"],
        "iterated-prisoners-dilemma": ["Trust", "Guard"],
        "dots-and-boxes": ["Enclose", "Edge"],
        "nine-mens-morris": ["Mill", "Flying"],
        "tak": ["Road", "Stack"],
        "clobber": ["Pincer", "Recapture"],
        "five-in-a-row": ["Fiveline", "Open Four"],
        "chess-openings": ["Opening", "Variation"],
        "coup": ["Duke", "Assassin", "Captain", "Ambassador"],
        "go": ["Black Stone", "White Stone"],
        "dark-hex": ["Shadow", "Pathfinder"],
        "bargaining": ["Bidder", "Haggler"],
        "word-association": ["Red Clue", "Red Guesser", "Blue Clue", "Blue Guesser"],
        "word-art": ["Red Artist", "Red Guesser", "Blue Artist", "Blue Guesser"],
        "coin-game": ["Red Picker", "Red Keeper", "Blue Picker", "Blue Keeper"],
        "stratego": ["Red Flag", "Blue Flag"],
        "catan": ["Timber", "Brick", "Wheat", "Ore"],
        "diplomacy": ["Balance", "Outreach", "Strike", "Alliance"],
        "avalon": ["Merlin", "Percival", "Loyal", "Assassin", "Morgana"],
    },
}

DIRECTORS = {"zh": ["观测者", "审核员"], "en": ["Observer", "Auditor"]}
SEASON_PLAYERS = {
    "zh": ("灰隼", "砚台", "观测者", "审核员"),
    "en": ("Grey Falcon", "Inkstone", "Observer", "Auditor"),
}


def roster(lang: str) -> dict[str, list[str]]:
    return ROSTERS.get(lang, ROSTERS["zh"])


def names(lang: str, game: str) -> list[str]:
    return list(roster(lang).get(game, []))


def directors(lang: str) -> list[str]:
    return list(DIRECTORS.get(lang, DIRECTORS["zh"]))

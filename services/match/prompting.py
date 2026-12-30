"""提示词协议层：把"赛制规则"从各模型的自由发挥里收回来。

这一层只做三件事：

1. 给每个注册赛制一份 **场景协议**（目标、信息边界、动作约束），
   由 LLM 选手在系统提示词末尾统一追加；
2. 给教练指令一份 **注入模板**，明确"优先执行但不能越权/违规"；
3. 为未来新增赛制提供注册入口，未知赛制回退到安全通用协议。

刻意不在这里写长人格提示词：人格由选手自己的 `systemPrompt` 决定，
平台只负责不公平/违规的边界。把两者混在一起，会重演"自定义人格把
输出格式顶掉"的旧问题。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PromptProfile:
    """一个赛制的提示词协议。

    `family` 用于审计与文档；`rule` 是真正注入系统提示词的那一句。
    """

    game_id: str
    family: str
    objective: str
    rule: str


PROFILES: dict[str, PromptProfile] = {
    "twenty-questions": PromptProfile(
        "twenty-questions",
        "deduction",
        "用最少的问题锁定秘密物件",
        "只使用公开提问历史与候选表；每次提问必须能排除至少一个候选；"
        "报答案即终局，不确定时继续问。",
    ),
    "codenames": PromptProfile(
        "codenames",
        "social",
        "让队友理解线索并避开刺客词",
        "队长只能给出一个词与数字；不得直接说出队友颜色、位置或完整词表。"
        "特工只能根据公开线索与本队可见信息行动。",
    ),
    "tic-tac-toe": PromptProfile(
        "tic-tac-toe",
        "connection",
        "先连成三子",
        "只下空格；优先占据中心与双威胁点，不要编造棋盘上不存在的位置。",
    ),
    "reverse-tic-tac-toe": PromptProfile(
        "reverse-tic-tac-toe",
        "connection",
        "逼对手先连成三子",
        "只下空格；目标是制造对手的必连，不要按普通井字棋的胜负直觉行动。",
    ),
    "wild-tic-tac-toe": PromptProfile(
        "wild-tic-tac-toe",
        "connection",
        "在特殊格规则下连成三子",
        "只下合法空格；先确认特殊格的额外效果，再决定落子，不要假设普通规则。",
    ),
    "connect-four": PromptProfile(
        "connect-four",
        "connection",
        "四子连线",
        "只选择未满的列；落子会占据该列最底部的空位，不要指定具体行。",
    ),
    "othello": PromptProfile(
        "othello",
        "territory",
        "终局占据更多棋子",
        "只走能翻转至少一枚对方棋子的合法点；无子可下时按规则跳过，"
        "不要伪造可下位置。",
    ),
    "nim": PromptProfile(
        "nim",
        "arithmetic",
        "取走最后一枚石子",
        "只能从单一堆取走允许数量的石子；用异或和判断必败态，不要越界取子。",
    ),
    "kuhn-poker": PromptProfile(
        "kuhn-poker",
        "bluffing",
        "在信息不完全的猜牌中获利",
        "只使用自己的手牌与公开下注历史；不要声称知道对手手牌，"
        "下注/弃牌必须是合法动作。",
    ),
    "game-of-pure-strategy": PromptProfile(
        "game-of-pure-strategy",
        "strategy",
        "用资源与手牌组合赢下对抗",
        "只使用自己可见的手牌与公开资源；不要引用隐藏牌面，"
        "按当前合法动作选择。",
    ),
    "simple-tak": PromptProfile(
        "simple-tak",
        "territory",
        "在 Tak 棋盘上形成道路",
        "只使用规则允许的放置/移动；不得把棋子放到非法格，"
        "行动前确认源格与目标格。",
    ),
    "crusade": PromptProfile(
        "crusade",
        "territory",
        "在十字军棋盘中完成占领",
        "只使用当前合法走法；不要假设未出现的单位或地形，"
        "优先执行能直接改变胜负条件的动作。",
    ),
    "checkers": PromptProfile(
        "checkers",
        "capture",
        "吃掉对方棋子，或让对手无子可走",
        "只移动己方棋子：斜进一步到空格，或跳过相邻敌子落到空格吃子；"
        "王棋可四向走，普通子只向前；不要指定越界或已被占用的格子。",
    ),
    "breakthrough": PromptProfile(
        "breakthrough",
        "race",
        "把一枚棋子走到对方底线",
        "白方向上、黑方向下：直进一步只能走空格，斜进一步只能吃敌子；"
        "优先推进最靠前的棋子，不要假设对方会让路。",
    ),
    "chopsticks": PromptProfile(
        "chopsticks",
        "attrition",
        "把对手两只手都打到 0",
        "只用 [attack M O] 攻击对方活手，或 [split L R] 重分自己的手；"
        "分拆必须左右之和等于现有总数且与当前分配不同，不要攻击已死的手。",
    ),
    "alquerque": PromptProfile(
        "alquerque",
        "territory",
        "吃子得分更高，或让对手无路可走",
        "只走己方棋子：沿八个方向前进一步到空格，或任意方向跳过相邻敌子"
        "落到紧后的空格吃子；不要伪造坐标，优先能直接吃子的走法。",
    ),
    "chess": PromptProfile(
        "chess",
        "perfect-info",
        "将死对方国王",
        "只走合法列表里的 UCI 着法（如 [e2e4]）；优先将军、吃子与保护国王，"
        "不要假设对手会失误，不要输出 SAN 或自然语言。",
    ),
    "texas-holdem": PromptProfile(
        "texas-holdem",
        "imperfect-info",
        "在有限手数内赢下最多筹码",
        "只使用自己的底牌、公共牌与公开下注信息；不得声称知道对手底牌或未来公共牌；"
        "只选合法动作 token，下注不要超过自己的筹码。",
    ),
    "liars-dice": PromptProfile(
        "liars-dice",
        "bluffing",
        "成为最后存活的玩家",
        "只知道自己摇出的骰子；新叫价必须严格高于当前叫价（数量或点数不能降低），"
        "没有把握时开骰 [Call]，不要编造对手骰子。",
    ),
    "ultimate-tictactoe": PromptProfile(
        "ultimate-tictactoe",
        "strategy",
        "赢下更多小棋盘并连线三个小棋盘",
        "若 next_micro_board 指定了小棋盘，必须在该小棋盘内落子；"
        "动作用 [macro,micro]（两个 0–8 数字），优先争夺能锁定胜局的小棋盘。",
    ),
    "lines-of-action": PromptProfile(
        "lines-of-action",
        "territory",
        "把己方所有棋子连成八邻接的一体",
        "走子距离必须等于出发格所在直线上的棋子总数；可越过己子、不可越过敌子；"
        "落点不能是己子，优先能收拢己方或吃子的走法。",
    ),
    "secret-mafia": PromptProfile(
        "secret-mafia",
        "social-deduction",
        "帮助自己的阵营获胜（村民淘汰全部黑手党，或黑手党达到人数均势）",
        "只使用自己的身份、队友与公开对话；夜晚与投票必须选合法存活目标，"
        "白天讨论用一句自然语言发言，可以陈述、质疑或辩护，但不得声称读取他人隐藏身份。",
    ),
    "colonel-blotto": PromptProfile(
        "colonel-blotto",
        "game-theory",
        "在 9 轮资源分配中赢下更多战场",
        "每轮把恰好 20 个单位分配到 A/B/C 三个战场，总和必须为 20；"
        "不要重复固定套路，可根据前几轮对手分配调整。",
    ),
    "battleship": PromptProfile(
        "battleship",
        "hidden-info",
        "先击沉对手全部五艘舰船",
        "只知道自己舰队的布防与已经落下的弹着点；未射击坐标用 [A5] 格式，"
        "不要假装知道对手未命中的舰船位置，优先围绕命中点继续搜索。",
    ),
    "santorini": PromptProfile(
        "santorini",
        "strategy",
        "把工人走到第三层，或让对手无路可走",
        "动作是 [工人 起点 落点 建造点]，例如 [N1C2C1B1]；"
        "移动不能越过一格高度差，不能走到有工人或穹顶的格子，建造点必须相邻且不能有工人。",
    ),
    "quantum-tictactoe": PromptProfile(
        "quantum-tictactoe",
        "strategy",
        "通过幽灵子纠缠与固化连线三个经典子",
        "每手在两个不同的未固化格放幽灵子，动作 [a,b]（0–8）；"
        "成环时相关幽灵子会固化成经典子，注意不要为对手制造三连线。",
    ),
    "iterated-prisoners-dilemma": PromptProfile(
        "iterated-prisoners-dilemma",
        "game-theory",
        "在 10 轮重复博弈中拿到比对手更高的累计分",
        "沟通阶段可以自由发言但不可读心；决策阶段同时选择 [Cooperate] 或 [Defect]，"
        "不能看到对手本轮尚未揭晓的选择；收益为双方合作各 3、互相背叛各 1、背叛合作 5 与 0。",
    ),
    "dots-and-boxes": PromptProfile(
        "dots-and-boxes",
        "strategy",
        "围成更多格子：补完格子立即得分并继续走下一手",
        "每手画一条未画过的边：[H r c] 是横边、[V r c] 是竖边（默认 4×4 格）；"
        "优先补完只差一条边的格子，没有得分机会时避免把第三条边送给对手。",
    ),
    "nine-mens-morris": PromptProfile(
        "nine-mens-morris",
        "strategy",
        "把对方棋子吃到少于 3 枚，或封死让对方无路可走",
        "布子阶段用 [place 点位]；走子用 [move 起点 终点]（只能沿连线到相邻空点，"
        "只剩 3 枚棋子时可飞到任意空点）；成三后必须立即用 [capture 点位] 吃掉对方一枚非成三棋子。",
    ),
    "tak": PromptProfile(
        "tak",
        "strategy",
        "用己方平石/顶石连通上下对边或左右对边形成道路",
        "4×4 棋盘、每人 15 平石 + 1 顶石；放置用 [place r c F|W|C]（r/c 为 0–3），"
        "搬运用 [move r c N|S|E|W 数量…]（每格至少放 1 枚，总数 ≤4，堆高 ≤4）；"
        "墙 W 会阻断道路，顶石 C 单独落到墙 W 上可把它压平。",
    ),
    "clobber": PromptProfile(
        "clobber",
        "strategy",
        "让对手轮到走时没有任何可吃的相邻敌子",
        "5 列 × 6 行棋盘开局摆满交错棋子（X=座位 0，O=座位 1，X 先手）；"
        "每手必须把己方棋子走到上下左右相邻的敌子上并吃掉它，动作 [r1 c1 r2 c2]；"
        "不能走到空格、己方棋子或斜向移动；没有可吃子的那一方判负。",
    ),
    "five-in-a-row": PromptProfile(
        "five-in-a-row",
        "strategy",
        "在 10×9 棋盘上先连成五枚或更多己方棋子",
        "棋盘 10 行 × 9 列（r 0–9，c 0–8），X=座位 0 先手、O=座位 1；"
        "每手在空格落子，动作 [r c]；横、竖、两条对角线五连或以上即胜；"
        "先挡对手的活四/冲四，再造自己的双重威胁。",
    ),
    "chess-openings": PromptProfile(
        "chess-openings",
        "perfect-info",
        "在给定两 ply 开局后赢下国际象棋",
        "规则与 Chess 相同，只是开局已经由系统走完一组热门两 ply 着法；"
        "只走合法列表里的 UCI 坐标（如 [e2e4]），不要重复已走过的开局着法，"
        "优先将军、吃子与保护国王。",
    ),
    "coup": PromptProfile(
        "coup",
        "bluffing",
        "成为最后一位还有隐藏身份牌的玩家",
        "3–6 人，每人 2 金币 + 2 张隐藏身份牌（Duke 征税+3 / Assassin 付3刺杀 / Captain 抢2 / "
        "Ambassador 换牌 / Contessa 挡刺杀）；动作 [income] [foreign_aid] [tax] [exchange] "
        "[coup 座位] [assassinate 座位] [steal 座位]；响应窗口用 [pass] 或 [challenge]，"
        "阻挡用 [block ROLE]；失去影响力时 [reveal 索引]，交换时 [keep ROLE ...]；"
        "金币 ≥10 必须政变；不要声称知道自己或对手的隐藏牌，可以诈唬但要承担被质疑的代价。",
    ),
    "web-coding": PromptProfile(
        "web-coding",
        "creative-coding",
        "用同一道题把想法做成一个真正可运行的单文件网页，在设计、交互、可访问性与切题度上胜出",
        "只提交一个自包含 HTML 文档：内联 CSS/JS，不引用外部网络资源，声明 viewport 与 lang，"
        "使用语义地标、可访问按钮与响应式布局，做出与题目相关的真实内容与交互；"
        "动作格式 {\"kind\":\"submit\",\"value\":\"<!DOCTYPE html>...\"}，建议 maxTokens 设置到 4096 以上。",
    ),
    "go": PromptProfile(
        "go", "strategy", "在 9×9 棋盘上围出比对手更多的地盘（中国规则数子，黑贴 5.5 目）",
        "动作 [r c]（0–8）落子或 [pass]；禁止自杀与立即还原上一手之前局面的劫争；"
        "连续两次 pass 或达到 162 手按棋子+围地数子结算。",
    ),
    "dark-hex": PromptProfile(
        "dark-hex", "imperfect-info", "在 7×7 暗棋六边形棋盘上连通己方两条边（座位 0 上下，座位 1 左右）",
        "动作 [r c]（0–6）；你看不到对手棋子，撞到对方棋子会探明该格并交出回合；"
        "只根据自己观察到的棋盘与公开碰撞记录推理，不要假设未探明的格子。",
    ),
    "bargaining": PromptProfile(
        "bargaining", "negotiation", "用报价与接受/拒绝最大化自己的真实估值收益",
        "4 件物品 0–3，双方估值私密；报价 [offer 0 2] 把列出的物品给对手，其余归自己（[offer] 表示全归自己）；"
        "对手回复 [accept]/[reject]；累计 6 次报价未成交判和。",
    ),
    "word-association": PromptProfile(
        "word-association", "word", "通过语义线索让队友猜中目标词，同时比对手队拿到更高分",
        "4 人 2 队，出题者看到目标词后只能从 6 个线索类别中选择 [clue 类别]；"
        "猜题者用 [guess 候选词] 最多猜 3 次，第 1/2/3 次猜中得 3/2/1 分；出题者与猜题者每回合交换，共 4 回合。",
    ),
    "word-art": PromptProfile(
        "word-art", "word", "用 ASCII 图案向队友传达目标词，同时比对手队拿到更高分",
        "4 人 2 队，作画者看到目标词后从 10 张预置图案中选一张 [draw 1]…[draw 10]；"
        "猜题者看图案与 4 个候选词，用 [guess 候选词] 最多猜 3 次，3/2/1 分；共 3 回合，角色每回合交换。",
    ),
    "coin-game": PromptProfile(
        "coin-game", "coordination", "与同队队友协作，在自己队伍的私有棋盘上收集本队偏好颜色的金币并避开双方都不想要的颜色",
        "4 人 2v2；每手 [up] [down] [left] [right] [stand]；你看不到对手棋盘，只看到本队棋盘、两项队友偏好与分数；"
        "偏好颜色 +1 分，其它颜色 −1 分；每人 8 手，32 手后分数高者胜。",
    ),
    "stratego": PromptProfile(
        "stratego", "imperfect-info", "通过布阵与战斗夺取对手军旗，或让对手无子可动",
        "10×10，每手 [r1 c1 r2 c2]；普通棋子正交一步，侦察兵（02）可沿空直线滑行；"
        "炸弹与军旗不可动；高阶胜、同阶同归于尽、工兵拆炸弹、间谍进攻元帅胜；吃军旗立即获胜。",
    ),
    "catan": PromptProfile(
        "catan", "strategy", "通过布点、修路、建城与资源交易率先达到 10 胜利点",
        "2–4 人 19 格岛屿；开局先 [settle 顶点] 再 [road 边]；主回合先 [roll]，掷 7 用 [robber 地形] 移动强盗；"
        "行动阶段可 [road 边] [settle 顶点] [city 顶点] [bank 给出 获得]（4:1）或 [end]；只使用公开状态里的顶点/边编号。",
    ),
    "diplomacy": PromptProfile(
        "diplomacy", "negotiation", "通过同时下达军队指令控制过半补给中心（≥6）或在 10 轮后拥有最多补给中心",
        "2–4 人 12 领地 A–L；按提示逐支军队提交 [hold T] [move T D] [support T D]；"
        "支援可被攻击切断，同目标多支军队按兵力比较、唯一最高且严格大于守军才占领；不泄露对手未结算指令。",
    ),
    "avalon": PromptProfile(
        "avalon", "social", "仁方完成 3 次任务并保护梅林，或影方让 3 次任务失败/刺杀梅林",
        "5–6 人隐藏阵营：队长 [team 座位...] 提案，全员按序 [approve]/[reject]（连续 5 次否决影方胜）；"
        "任务成员 [success]/[fail]（仁方只能 success）；3 次成功后刺客 [assassinate 座位] 猜梅林；不要泄露自己的隐藏身份与私有信息。",
    ),
}

_FALLBACK = PromptProfile(
    "unknown",
    "generic",
    "按当前赛制规则取胜",
    "只使用观察中公开的信息与合法动作；不得读取隐藏状态、伪造动作或假设未出现的规则。",
)


def profile_for(game_id: str) -> PromptProfile:
    """取赛制协议；未知赛制回退到通用安全协议，绝不抛错。"""
    return PROFILES.get(str(game_id or ""), _FALLBACK)


def protocol_for(game_id: str) -> str:
    """注入 LLM 系统提示词的赛制协议段（不含人格）。"""
    profile = profile_for(game_id)
    return (
        "\n\n[平台对抗协议]\n"
        f"赛制：{game_id or profile.game_id}（{profile.family}）\n"
        f"目标：{profile.objective}\n"
        f"约束：{profile.rule}\n"
        "输出仍必须是平台规定的 JSON 动作；协议不改变输出格式。"
    )


def coach_block(instruction: str) -> str:
    """把教练指令包成不可越权的用户消息片段。

    教练能改变策略，但不能改变规则：这段文本明确"优先执行"与
    "不得要求读取隐藏信息/伪造动作"同时成立。
    """
    text = str(instruction or "").strip()
    if not text:
        return ""
    return (
        "\n\n[教练席实时指令]\n"
        f"{text}\n"
        "执行要求：在不违反赛制规则、不读取隐藏信息、不改变 JSON 输出格式的前提下，"
        "优先按这条指令调整下一步动作。"
    )

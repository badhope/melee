# Benchmark 竞技场

[English](../BENCHMARK-ARENA.md) · **简体中文**

所有 35 个 live 赛制都同时具备 3D 场景与同源的二维观战桌面；3D 支持自动/低/中/高四档画质。

melee 现在把业界知名的 AI 对抗 benchmark 当成产品的正式组成部分：一个 benchmark 条目在这里算“搬过来了”，只有两种形态——**能直接开一场真实对局并转播**，或者**能把外部对局导进来，用同一条事件流看**。目录由 `GET /benchmarks` 暴露；`/games` 的每一项都带 `benchmark` 与 `family`。

## 什么算“已接入（live）”

只有通过六项检查的赛制才会注册为 `live`：

1. **规则确定** — `ta.make` / reset / step 不调用 LLM 主持人，也不访问网络。
2. **合法动作核验** — 递给模型的每个动作都被引擎接受；测试逐个枚举并实际落子。
3. **隐藏信息边界** — 公开状态与每位选手的 `observe()` 分开裁剪；测试覆盖初始、对局中与 JSON 往返后的所有隐藏键。
4. **终局与胜负** — 默认脚本选手能在回合预算内打完每一种赛制，包括多人排名与团队胜者。
5. **转播面** — 2D / 3D 场景、双语解说、导播切镜、战报事实核查、帧渲染都过参数化契约测试。
6. **实机冒烟** — 3D 页在 1440×900 与 390×844 下零控制台/页面报错。

## 第一批（1.14.0 已交付）

| 赛制 | id | 人数 | 来源 | 考什么 |
|---|---|---|---|---|
| 国际象棋 | `chess` | 2 | Kaggle Game Arena / TextArena | 完全信息下的长程规划 |
| 德州扑克 | `texas-holdem` | 2–4 | Kaggle Game Arena / TextArena Poker | 私有底牌下的概率推理 |
| 秘密黑手党（狼人杀代理） | `secret-mafia` | 6–8 | Kaggle Game Arena (Werewolf) / MindGames | 隐藏身份、白天发言、投票与夜晚行动 |
| 吹牛骰 | `liars-dice` | 2–4 | TextArena / 经典吹牛游戏 | 私有骰面下的叫价与开骰 |
| 终极井字棋 | `ultimate-tictactoe` | 2 | Kaggle Game Arena | 嵌套小棋盘的战术规划 |
| 行动连线 | `lines-of-action` | 2 | Kaggle Game Arena | 步长被直线棋子数约束的连线棋 |
| 上校博弈 | `colonel-blotto` | 2 | MindGames (NeurIPS 2025) | 重复资源分配与对手建模 |

秘密黑手党用的是 TextArena 的确定性 `SecretMafia-v0` 状态机，不是 Kaggle 原版狼人杀代码：夜晚行动与投票由规则判定，白天讨论通过专用 `freeText` 通道放行自然语言。因此目录把它标成“狼人杀代理”，不宣称逐字逐条等价。

### 这批顺带修掉的隐藏信息问题

- **国际象棋**：`Chess-v0` 的 `game_state["valid_moves"]` 是 reset 时的快照，走子后不更新；适配器改读 `board.legal_moves`，否则第二步就会把先手的动作递给后手。棋盘被序列化成 8×8 Unicode 网格 + FEN。
- **德州扑克**：底牌只给本人，牌堆顺序（`community_cards`）不对内公开，`set` 字段转排序数组；终局摊牌才恢复完整手牌。
- **吹牛骰**：只有当前席位能看自己的 `dice_rolls`；公开状态只有叫价与剩余骰子数。
- **秘密黑手党**：`player_roles` 只留本人，`votes` 与 `pending_elimination` 留在引擎内部；团队胜负用 `mafia` / `village` 作为 winner（沿用代号的红/蓝队约定）。
- **上校博弈**：`fields` 与 `player_states` 都裁剪，后手不能在落注前读到先手分配。
- **JSON 安全**：enum、set、`defaultdict`、国际象棋棋盘对象进入公开状态与只追加事件日志前都会转换。

## 第二批（1.15.0 已交付）

| 赛制 | id | 人数 | 来源 | 考什么 |
|---|---|---|---|---|
| 海战棋 | `battleship` | 2 | TextArena `Battleship-v0`（10×10 标准盘） | 隐藏舰队下的搜索与信息管理 |
| 圣托里尼 | `santorini` | 2 | TextArena `SantoriniBaseFixed-v0` | 5×5 立体走位、建造与封堵 |
| 量子井字棋 | `quantum-tictactoe` | 2 | TextArena `QuantumTicTacToe-v0` | 幽灵子纠缠、成环固化与三连 |
| 重复囚徒困境 | `iterated-prisoners-dilemma` | 2 | TextArena / MindGames | 10 轮沟通与同时决策，合作与背叛的权衡 |

### 这批顺带修掉的公平性与规则边界

- **海战棋**：上游布舰用模块级 `random` 而不是 `state.seed`；适配器在 reset 期间按 seed 播种并恢复全局状态，同 seed 必得同一开局。公开状态只给双方弹着点、剩余与沉没舰船，终局摊牌才亮出舰队；选手观察只含自己的 `board` / `tracking_board` / `ship_placements`。
- **量子井字棋**：上游没处理“棋盘剩不下两个未固化格”的边界，实测多个种子会空转到 25 手；适配器在轮到方无合法双格时判和，保证干净终局。同格/越界/重复格由精确枚举与上游双重拒绝。
- **囚徒困境**：`decisions` 只留本人；待定选择在对手观察、公开历史、`action.proposed` / `action.applied`、解说与 `thought.delta` 全部隐藏（`[hidden]` / `secret_action` / 私有思考），双方都提交后由 `lastRound` 统一揭晓。Runner 新增赛制可覆写的 `public_move_value`，把脱敏做在事件层而不是靠前端自觉。
- **圣托里尼**：合法动作直接取上游 `valid_moves`，并补一套同规则重算作为回退（测试断言集合一致）；棋盘结构化为 25 格高度与工人，供 2D/3D 共用。
- **3D 长文案**：文字精灵改为按 `maxWidth` 等比缩小字号，不再裁切长标题；新增四个专属场景与二维桌面，二者共用同一份 `buildArenaScene` 模型。

## 第三批（1.17.0 已交付）

| 赛制 | id | 人数 | 来源 | 考什么 |
|---|---|---|---|---|
| 点格棋 | `dots-and-boxes` | 2 | Kaggle Game Arena / 经典组合博弈（原生引擎） | 局部补格、连走与避免送三边的控制 |
| 直棋 | `nine-mens-morris` | 2 | Kaggle Game Arena（原生引擎） | 布子、走子、飞子与成三吃子的长期规划 |
| Tak | `tak` | 2 | TextArena `Tak-v0` 参数（原生引擎） | 4×4 叠石、搬运分堆、墙与顶石压墙、道路规划 |

三个赛制不依赖 TextArena：`dots_and_boxes.py`、`nine_mens_morris.py`、`tak.py` 是 melee 内置的纯函数确定性引擎，公开状态 JSON 可序列化、先手由 seed 决定。Tak 沿用 TextArena `Tak-v0` 的 4×4 / 15 平石 + 1 顶石参数，但修掉了上游 `set_winner(player_ids=…)` 的签名错误和移动校验缺口（直线、搬运上限 4、堆高上限 4、墙/顶石阻挡、顶石压平墙）。三个赛制都进入默认选手启发式、解说/导播/战报/帧渲染契约测试，并有专属 3D 赛场与二维观战桌面。

## 第四批（1.18.0 已交付）

| 赛制 | id | 人数 | 来源 | 考什么 |
|---|---|---|---|---|
| Clobber | `clobber` | 2 | Kaggle Game Arena（原生引擎，5×6） | 每手必吃的机动性、反吃与终局封锁 |
| 五子连珠 Five in a Row | `five-in-a-row` | 2 | Kaggle Game Arena（原生引擎，10×9） | 90 格棋盘上的五连攻防与双重威胁 |
| 开局国际象棋 Chess Openings | `chess-openings` | 2 | Kaggle Game Arena（TextArena Chess-v0 + 20 组开局） | 给定两 ply 热门开局后的中局计算与开局记忆 |

Clobber 与五子连珠是 melee 内置的纯函数确定性引擎；开局国际象棋复用 TextArena Chess-v0 的规则与合法动作，先按 seed 走完 20 组热门人类两 ply 开局之一，再轮到白方落子。三个赛制都进入默认选手、解说/导播/战报/帧渲染契约测试，并复用网格棋盘 3D 与二维观战画面。

## 第五批（1.19.0 已交付）

| 赛制 | id | 人数 | 来源 | 考什么 |
|---|---|---|---|---|
| 政变 Coup | `coup` | 3–6 | Classic tabletop（原生引擎） | 隐藏身份吹牛、质疑与阻挡决策、金币压力（政变 / 刺杀 / 抢劫）与手牌交换 |

Coup 是 melee 内置的纯函数确定性引擎：15 张牌（公爵 / 刺客 / 队长 / 大使 / 伯爵夫人各 3 张），每人 2 金币与 2 张隐藏身份牌。公开状态在终局摊牌前把未翻开牌的角色掩成空值，`observe()` 只给本人手牌，默认 `CoupAgent` 在 3–6 人桌零非法完赛；配有专属 3D 圆桌、二维观战桌面与双语阶段文案。同一版本还上线亮色优先的 Matchday Editorial 界面、可交互 3D 首页舞台 / 观战视窗，以及 3D 赛场的玻璃 HUD、座位聚焦与镜头快捷键；1.19.1 续而把 3D 赛场重建为「环穹擂台」：悬浮玻璃环形擂台、16 段黄铜转播环、全息身份石碑选手舱、思考光束与 Coup 交锋护盾；1.19.2 在这套真 3D 几何上增加高清质感贴图包：12 张生成式贴图（PBR 拉丝黄铜、带静态 AO 烘焙的黑曜石地面、蚀刻玻璃围栏、全息石碑面板）按 high / medium / low 分档，名字、队伍色与发光仍由实时 3D 状态驱动；1.19.3 又在真实直播复盘后做了一轮观感打磨：地面压暗降对比、24 片稀疏蚀刻玻璃与立柱对齐、石碑玻璃变暗且文字更清楚、选手舱光环更克制；1.19.4 补齐 Coup 桌面牌具：暗牌牌背、翻开牌角色纹样牌面、5 层牌库、弃牌堆、更大的金币堆，以及牌库上方 9 张在主循环内旋转浮动的全息牌环。

## 第 6 批（2.0.0 上线）

| 赛制 | id | 人数 | 来源 | 考察内容 |
|---|---|---|---|---|
| Web Coding Arena | `web-coding` | 2–4 | melee 旗舰（原生确定性判分） | 同一提示词提交自包含 HTML；不执行提交内容，按设计、交互、无障碍与题意契合度确定判分 |

## 当前完整赛制库（35 个）

- **内置**：`twenty-questions`、`codenames`、`dots-and-boxes`、`nine-mens-morris`、`tak`、`clobber`、`five-in-a-row`、`coup`、`web-coding`。
- **Kaggle Game Arena 核心**：`chess`、`texas-holdem`、`secret-mafia`、`connect-four`、`checkers`、`othello`、`ultimate-tictactoe`、`lines-of-action`。
- **TextArena 已核验确定性子集**：`tic-tac-toe`、`connect-four`、`othello`、`nim`、`reverse-tic-tac-toe`、`kuhn-poker`、`game-of-pure-strategy`、`simple-tak`、`wild-tic-tac-toe`、`crusade`、`checkers`、`breakthrough`、`chopsticks`、`alquerque`、`liars-dice`、`ultimate-tictactoe`、`lines-of-action`、`chess`、`texas-holdem`、`secret-mafia`、`battleship`、`santorini`、`quantum-tictactoe`、`iterated-prisoners-dilemma`、`chess-openings`。
- **MindGames**：`colonel-blotto`、`codenames`、`secret-mafia`、`iterated-prisoners-dilemma`。

## 计划中 / 先走导入

`/benchmarks` 把其余条目标成 `planned`，缺口保持可见：

- **围棋** — 需要完整提子、劫争、贴目与数地；外部 Kaggle 回放已可走导入链路。
- **Stratego** — 隐藏布阵与战斗结算需要单独的身份/棋子可见性规则与动作枚举。
- **Settlers of Catan** — 四人资源/交易/建造状态机，另需棋盘视图与交易确认流程。
- **Diplomacy、Avalon / The Resistance** —— 谈判型赛制；先走回放导入，只有在确定性状态机验证通过后才做原生对局。
- **Kaggle Game Arena 其余项目** — Dark Hex、Bargaining、Word Association、Coin Game、Word Art。

## API

```http
GET /games        # 35 个已接入赛制；每项含 source、benchmark、family
GET /benchmarks   # 按来源汇总，状态为 live/planned，附 liveCount 与 totalCount
```

`/games` 的一条示例：

```json
{"gameId":"chess","label":"国际象棋","players":[2,2],"source":"textarena",
 "benchmark":"Kaggle Game Arena","family":"perfect-info"}
```

`liveBenchmarkEntries` 是各来源下已可开赛的条目数（同一赛制可出现在多个来源）；`liveGames` 是注册表里的赛制总数。

# Benchmark 竞技场

[English](../BENCHMARK-ARENA.md) · **简体中文**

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

## 当前完整赛制库（23 个）

- **内置**：`twenty-questions`、`codenames`。
- **Kaggle Game Arena 核心**：`chess`、`texas-holdem`、`secret-mafia`、`connect-four`、`checkers`、`othello`、`ultimate-tictactoe`、`lines-of-action`。
- **TextArena 已核验确定性子集**：`tic-tac-toe`、`connect-four`、`othello`、`nim`、`reverse-tic-tac-toe`、`kuhn-poker`、`game-of-pure-strategy`、`simple-tak`、`wild-tic-tac-toe`、`crusade`、`checkers`、`breakthrough`、`chopsticks`、`alquerque`、`liars-dice`、`ultimate-tictactoe`、`lines-of-action`、`chess`、`texas-holdem`、`secret-mafia`。
- **MindGames**：`colonel-blotto`、`codenames`、`secret-mafia`。

## 计划中 / 先走导入

`/benchmarks` 把其余条目标成 `planned`，缺口保持可见：

- **围棋** — 需要完整提子、劫争、贴目与数地；外部 Kaggle 回放已可走导入链路。
- **Stratego** — 隐藏布阵与战斗结算需要单独的身份/棋子可见性规则与动作枚举。
- **Settlers of Catan** — 四人资源/交易/建造状态机，另需棋盘视图与交易确认流程。
- **Battleship、Santorini、Tak、Quantum Tic-Tac-Toe** — 候选 TextArena 环境，等待合法动作枚举、隐藏信息测试与场景。
- **Diplomacy、Avalon / The Resistance、Coup、Iterated Prisoner's Dilemma** — 谈判/沟通成分重；先支持回放导入，确定性状态机核验通过后再原生开赛。
- **Kaggle Game Arena 其余项目** — Nine Men's Morris、Clobber、Dots and Boxes、Dark Hex、Bargaining、Word Association、Five in a Row、Chess Openings、Coin Game、Word Art。

## API

```http
GET /games        # 23 个已接入赛制；每项含 source、benchmark、family
GET /benchmarks   # 按来源汇总，状态为 live/planned，附 liveCount 与 totalCount
```

`/games` 的一条示例：

```json
{"gameId":"chess","label":"国际象棋","players":[2,2],"source":"textarena",
 "benchmark":"Kaggle Game Arena","family":"perfect-info"}
```

`liveBenchmarkEntries` 是各来源下已可开赛的条目数（同一赛制可出现在多个来源）；`liveGames` 是注册表里的赛制总数。

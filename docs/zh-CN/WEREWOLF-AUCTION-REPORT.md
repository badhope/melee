# Werewolf Arena 竞价发言实验报告（v2.15.0）

## 1. 参考与许可证

- 参考仓库：`google/werewolf_arena`，commit `4e8994e`，Apache-2.0。
- 重点文件：`werewolf/game.py` 的 `get_next_speaker()` / `get_max_bids()`。
- 同时阅读：`modelscope/agentscope`（commit `818e574`，Apache-2.0）的多智能体消息分组思路。
- 本仓库只借鉴机制并自写可复核的 Python 模块，不复制参考代码、不引入其运行依赖。

## 2. 竞价规则拆解

Werewolf Arena 每轮发言前：

1. 所有仍存活、且不是上一轮发言者的玩家并行提交一个整数竞价；
2. 取最高竞价者集合（并列全部保留）；
3. 若上一段发言中提到某个最高竞价者，则把它再次追加进候选列表（等价于 2 倍权重）；
4. 打乱候选列表后随机选出一人发言。

## 3. 可复现实验模块

新增 `services/match/speaking_auction.py`：

- `choose_speaker(players, bids, seed=..., previous_speaker=..., previous_dialogue=...)`
- 去掉上一轮发言者；最高竞价入围；并列时上一段发言被提及者权重 ×2；
- 用 `random.Random(f"{seed}:speaking-auction")` 做确定性加权抽取；
- 非法 / 负竞价按 0 处理；空名单返回 `speaker=None`。

模拟参数：6 名玩家 `A–F`，竞价 `A=3, B=3, C=1, D=1, E=0, F=0`，1200 个连续 seed。

| 场景 | 结果 |
|---|---|
| 无历史发言，A/B 并列最高 | A 591 / B 609（约 49.3% : 50.8%） |
| 上一段发言提到 B，A/B 并列最高 | A 402 / B 798（约 33.5% : 66.5%，B 权重翻倍） |
| 上一轮发言者为 A | B 1200（A 被移出候选，100%） |
| 唯一最高价 A=5 | A 1200（100%） |

结论：模块行为与参考规则一致：最高价必选、并列随机、被提及者双倍权重、上一发言者排除，且完全可复现。

## 4. 是否接入 Secret Mafia 默认规则

**不接入默认规则**，原因：

- 当前 `secret-mafia` 使用 TextArena `SecretMafia-v0` 的固定轮次协议，每次动作 / 发言 / 投票都有既有事件契约与回放依赖；
- 竞价发言需要“每轮全员额外提交一次竞价再决定发言者”，会新增动作轮次与事件；
- 按计划要求以**实验报告 + 可复用模块**交付，不改默认规则、不破坏既有事件契约与回放。

后续如启用，可按以下路径做可选配置：仅在 `config.speakingAuction=true` 时启用；竞价动作作为附加事件写入，不改变现有 `action.applied` 主流程；并用本报告的 seed 对照基线复验。

## 5. 与分角色贡献的关系

`services/match/role_stats.py` 的 `roleScore = 60% 操作分 + 40% 团队胜负 credit` 只读事件日志，不进入赛季单挑 Elo。竞价发言若未来启用，可作为“发言机会”额外计入 `actions.speeches`，不会改变现有角色的信用分配公式版本。

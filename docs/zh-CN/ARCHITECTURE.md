# 架构说明

[English](../ARCHITECTURE.md) · **简体中文**

## 1. 一句话

一个比赛服务：**引擎产生事实 → 事件日志保存事实 → 所有表现层从事实重算**。
直播、回放、战报、导播、高光、分享卡，全部是同一份事件的不同投影。

## 2. 分层

```
┌──────────────────────────────────────────────────────────────┐
│ 表现层  apps/web（零构建 ES module）                          │
│   index / watch / arena3d / eval / season / recap / director │
│   login / admin                                               │
│   reducer: view.js（事件 → 视图，直播与回放共用）              │
│   arena3d*.js（场景/物理/贴图/画质）· eval.js（工作台/榜单）    │
│   eval-consult.js（多模型联合会诊）                            │
└───────────────▲──────────────────────────────▲───────────────┘
                │ SSE / REST                   │ PNG / mp4
┌───────────────┴──────────────────────────────┴───────────────┐
│ 接入层  api.py（组合根）+ routes/                            │
│   matches / season_routes / media / director / share / eval   │
│   platform / auth_routes / system                            │
│   鉴权 · 配额 · 限流 · CORS/CSP · 静态前端 · 指标            │
└───────────────▲──────────────────────────────▲───────────────┘
                │                              │
┌───────────────┴──────────┐   ┌───────────────┴───────────────┐
│ 编排层                    │   │ 派生层                         │
│  runner.py  驱动对局      │   │  narrator.py  解说             │
│  worker.py  队列执行      │   │  director.py  自动导播         │
│  schedule.py 赛季推进     │   │  recap.py     战报/高光        │
│  control.py  人工切镜     │   │  render.py    视频             │
│  live_episode.py 实时桥   │   │  card.py      分享卡           │
│  portable.py 导入导出     │   │  archive.py   赛事库/统计      │
└───────────────▲──────────┘   └───────────────────────────────┘
                │
┌───────────────┴──────────────────────────────────────────────┐
│ 领域层  services/match/engine/（45 个 live 赛制，未装 TextArena 时 44 个）│
│   自研内置：twenty_questions · codenames · connect_four         │
│   dots_and_boxes · five_in_a_row · nine_mens_morris · tak       │
│   clobber · coup · web_coding                                  │
│   TextArena 适配：井字棋/四子棋/黑白棋/取石子等成熟 benchmark   │
│   seat_game.py：多款座位制引擎共用座位映射、弃权与终局字段       │
│   统一协议：init / observe / public_state /                     │
│             current_player / legal_moves / apply               │
└───────────────▲──────────────────────────────────────────────┘
                │
┌───────────────┴──────────────────────────────────────────────┐
│ 基础设施  eventlog.py（SQLite append-only）                    │
│           workqueue.py（租约队列）                             │
│           broadcast.py（内存/Redis）                           │
│           accounts.py（Argon2id + 会话）· auth.py              │
│           model_wire.py（OpenAI/Anthropic/Gemini 协议）        │
│           evaluation/（models / catalog / tasks_v2 / env / incident_ingest）│
│           secrets.py / outbound.py / ratelimit.py              │
│           db.py（唯一连接工厂）· language · clock · teams · font │
│           storage.py（本地/共享卷原子写媒体，无云 SDK 硬依赖）   │
└──────────────────────────────────────────────────────────────┘
```

`agents/llm.py`（实时对局选手）与 `evaluation/client.py`（评测 runner）共用
`model_wire.py` 做三种模型协议的请求/响应转换，各自保留业务规则（流式、预算、评分）。
有界重试交给 `tenacity`，SSE 解析交给 `httpx-sse`，HTML 判分解析交给 BeautifulSoup，
显示列宽折行交给 `wcwidth`。评估模块拆出 `evaluation/models.py` 消除
`catalog ↔ tasks_v2` 导入环；`engine/seat_game.py` 收拢六款座位制引擎重复的弃权/终局逻辑。

依赖方向只有自上而下。领域层不 import 接入层，引擎不 import 日志。

路由层按业务域拆分后，`api.py` 只剩组合根（中间件、生命周期、挂载）；
新增端点加在对应 `routes/*.py`，跨域前置逻辑放 `routes/common.py`。
`test_architecture.py` 冻结了对外路由清单，拆分实现不会改变接口。

## 3. 五条不变量

### 3.1 事件日志是唯一真相

`EventLog` 只做追加：seq 从 0 开始、严格递增、无空洞。写入时如果主键冲突
（多连接并发）就重读 `MAX(seq)+1` 再写，最多 8 次；这保证了"序号连续"这条契约
在 API、worker、导播台三个写者同时工作时仍然成立。

`assert_contiguous()` 是对这条不变量的运行时断言，测试里每条对局都会调用。

### 3.2 直播 = 追加，回放 = 前缀

前端只有一份 `reduce(view, event)`。直播时每来一条事件就 reduce 一次；
回放时从第 0 条 reduce 到游标位置。因为输入相同、函数相同，画面必然一致。

`test_api.py::test_seed_is_reproducible` 与 `test_games_parity.py` 锁住了这条。

### 3.3 导播决策也是事件

自动导播与人工切镜都写成 `director.cue` 事件。所以：

- 回放能看到当时的镜头序列；
- `apply_director(events)` 离线补齐的结果与直播逐条相等（全部赛制参数化测试，现 53 条）；
- 人工切镜在 `control.py` 里重开连接写入，冲突时重试 seq。

### 3.4 引擎是纯函数

`Game.apply(state, player, move) -> MoveResult` 不读时钟、不联网、不用全局随机数。
随机只在 `init(seed)` 里出现一次。

TextArena 的 `env.step` 是就地修改的可变对象，适配器每次 `deepcopy` 一份再推进，
所以调用方持有的旧 state 永远不会被改。这一层是"纯函数"契约唯一的适配点。

### 3.5 统计不编数

- `/archive` 的比赛数、事件数来自 SQL；
- `/stats` 的胜者榜来自 `match.ended` 事件；
- `/presence` 的人数是 `Broadcaster.viewer_count()` 的真实订阅数；
- 首页的 14 天柱状图是真实的每日计数，没有数据的日子高度为 0。

## 4. 关键机制

### 4.0 账号与权限（v2.5 起）

`MELEE_AUTH=account` 时支持本地用户名/邮箱/密码注册登录，暂不发送邮箱验证码。密码使用
Argon2id 保存；只接受 Argon2id 哈希，旧参数哈希会在成功登录时自动升级。会话是
256 位随机 token，数据库只存 SHA-256 摘要，通过 `HttpOnly`、`SameSite=Lax` cookie 下发。
访客拥有 `anonymous` 角色（仅 `read`）：可浏览首页/观战/回放/3D 赛场/赛季/战报/评测榜，
所有写与运维接口需要登录账号或 API token。

### 4.0b 评测子系统

`eval-v2` 题目位于 `evaluation/tasks_v2/` 包（共享构造器 + 按赛道模块）；BYOK 密钥加密存入 `eval_models`，运行记录在
`eval_runs`、逐题结果在 `eval_results`。评分由 worker 确定性执行，公开榜单聚合重复运行的
最佳分、均值、样本 σ、95% t 区间与通过率。评测调用与实时选手共用 `model_wire.py`，但绝不
写对局事实事件。

### 4.0c 媒体存储

`storage.py` 只做本地目录或共享卷（`MELEE_SHARED_MEDIA_DIR`）的临时文件 + 原子替换写。
自托管核心不引入对象存储 SDK（`scripts/verify_dockerfile.py` 不依赖 boto3）；需要对象存储
的部署自行挂载共享卷。

### 4.1 写路径走队列

`POST /matches` 只做校验与入队，比赛由 worker 执行。好处：

- 请求不被长对局拖住；
- 副本崩了，租约到期后别的副本接手；
- 单机默认 `MELEE_INLINE_WORKER=on`，API 进程自己消费，开箱即用。

worker 领任务时用一条带条件的 `UPDATE` 抢租约；执行期间每 `lease/3` 续租一次。
不续租的话，一场跑 5 分钟的比赛会在第 180 秒被第二个副本重跑，产生两条 `match.ended`
（这是审计时真实发生过的缺陷，已由 `test_workqueue.py` 锁住）。

追踪上下文跟着任务走，不跟着进程走：设置 `MELEE_TRACING=otlp` 后，FastAPI 建立
server span，入队时把 W3C `traceparent` 存进 `jobs.trace_parent`（第 6 号迁移），
而不是写进任务 payload。任何领到任务的 worker——内嵌在 API 进程里，或是独立进程——
都会恢复这个父上下文，依次产生 `melee.job.process`、`melee.match.play`、每回合一个
`melee.match.turn` 和每次模型调用一个 `melee.agent.act`。HTTP 响应带 `X-Trace-Id`，
`/jobs/{jobId}` 返回同一个 id。关闭追踪时这些 span 辅助函数全是空操作，列保持 `NULL`。

### 4.2 崩溃恢复

worker 重试时先用 `rehydrate()` 从日志重放，拿到"跑到哪了"：

- 状态未结束 → 接着跑；
- 状态已结束但缺 `match.ended` → `ensure_terminal()` 补写终局事件并标记 `ended_at`。

第二条是本轮修的：旧实现看到 `finished` 就直接跳过，比赛永远显示"直播中"。

### 4.3 隐藏信息

代号赛制里，队长的 `observe()` 返回 `secretColors`，队员不返回。
公开状态 `public_state()` 只暴露已翻开的颜色。事件流里不存在私有事件——
隐藏信息在"观察"这一步就被裁掉了，不依赖前端自觉。

内心戏是唯一的例外：队长的推理过程可能带出配色，所以 `thought.delta`
写库时带 `visibility: {players: [队长]}`，由 `/events` 在服务端过滤。
两个衍生能力都建立在这条契约上：

- `GET /matches/{id}/view/as/{player}`：某位选手当时的视角（多视角回放）；
- `GET /matches/{id}/events?reveal=1`：赛后揭秘，**比赛未结束返回 403**。

所以"直播期看不到、赛后能回看"是服务端保证的，不是前端自觉。

### 4.4 解说事实校验

`LLMNarrator` 每句都过三层校验：

1. 形状：非空、≤ 60 字、不含胜负判定词；
2. 数字：句中每个数字都必须在事实 JSON 里出现过；
3. 语义：答案方向不能反、选手不能错位、动作类型不能张冠李戴。

任何一层不过就退回规则式解说。宁可朴素，不撒谎。

### 4.5 多副本

| 能力 | 单机 | 多副本 |
|---|---|---|
| 事件日志 | SQLite WAL | 需共享文件系统或换库（当前不支持） |
| 广播 | 内存 | `MELEE_BROADCAST=redis` |
| 限流 | 内存 | `MELEE_RATELIMIT=redis` |
| 票据 | 进程随机密钥 | 配 `MELEE_TICKET_SECRET`（无状态签名） |
| 队列 | 同库 | 同库天然共享 |
| 在线人数 | 本进程订阅数 | 各副本各报各的，未聚合 |

## 5. 为什么这样选

| 决策 | 原因 | 代价 |
|---|---|---|
| SQLite 而不是 Postgres | 单机自托管零依赖，WAL 足够撑"API + worker + 导播台"三写者 | 多副本需要共享存储 |
| 零构建前端 | 播放器状态 = 事件 + 游标，纯 reducer 足够；好看来自排版与节奏，不是组件树 | 复杂表单会啰嗦 |
| lit-html 而非 React | 8KB、模板自动转义、无构建 | 生态小 |
| 自研规则 + benchmark 赛场 | 规则即产品；经典棋类、隐藏身份与 Web Coding Arena 离线可玩，TextArena 补齐成熟 benchmark 规则 | 自研引擎需要维护；TextArena 是可选依赖 |
| 接 TextArena | 规则成熟、判定确定，不重复造 | 受上游观察格式约束（已踩过一次性队列的坑） |
| 共用 `model_wire` + `tenacity` + `httpx-sse` + `beautifulsoup4` + `wcwidth` + `argon2-cffi` | 一份协议实现，成熟的流式/重试/HTML/列宽/密码哈希基础 | 固定依赖更多（全部登记在 `NOTICE`） |
| 事件日志不换 Kafka | append-only + seq 是产品契约，SQLite 直接写最可控 | 单机上限 |

## 6. 前端结构

```
index.html    首页：hero、直播条、赛事库、赛制入口、统计
watch.html    观战：1600×900 舞台 + 侧栏 + 时间轴 + 控制条 + 剧场模式
arena3d.html  3D 赛场：专属桌台、高清贴图、物理反馈、画质档位
eval.html     评测工作台与公开榜单（BYOK、重复运行、对比/排序/搜索）
login.html    登录 / 注册
season.html   赛季：积分榜、赛程、宿敌、新建/推进
recap.html    战报：一句话、数字、瞬间、选手数据、高光
director.html 导播：选台、镜头、切镜、实时事件
src/
  api.js      统一 REST 客户端、格式化、游戏元数据
  nav.js      顶栏、账号菜单与页脚（所有页面共用）
  paint.js    首次绘制前清空静态占位，之后走 lit-html 增量
  view.js     事件 → 视图（直播与回放共用）
  sse.js      EventSource 封装（含 token → ticket 交换）
  auth.js     登录态、访客只读禁用、过期跳转登录
  eval.js     评测工作台、轮询、榜单对比与排序
  eval-consult.js  多模型联合会诊控制器
  arena3d*.js 场景模型、贴图、物理、画质与渲染器
  watch.css   观战页专属样式（舞台缩放、选手卡、棋盘、时间轴）
  watch/
    player.js   播放状态机：直播/回放/倍速/游标，不碰 DOM
    render.js   视图状态 → DOM，不持有连接与定时器
    timeline.js 事件序 ↔ 真实时间映射、切镜点去重（纯函数，node --test 覆盖）
  home.js / main.js / season.js / recap.js / director.js
```

`npm run check` 递归检查 `apps/web/src` 下全部 `.js`（包含子目录），与
`scripts/verify_all.sh` 的语法门禁一致。

`main.js` 只做页面级接线：取数走 `api.js`，事件流走 `sse.js`，
"看到第几条"交给 `watch/player.js`，"长什么样"交给 `watch/render.js`，
"拖到哪一刻"交给 `watch/timeline.js`。

时间轴按 `at` 映射到 [0,1] 而不是按事件序号：一局二十问里提问与
思考片段数量差一个数量级，按序号排会让拖动条前 90% 原地打转、
最后 10% 跳完整局。时间戳缺失或全部相同（批量写入）时退化为按序号插值。
切镜点在像素级重叠时会合并（保留终局），否则重叠按钮互相 intercept，
一个都点不中——这是浏览器实测发现的。

## 7. 数据模型

```sql
matches(match_id PK, game, seed, players JSON, created_at, ended_at,
        source, source_id, played_at)   -- source/source_id 标记实时桥/导入场次
events(match_id, seq, type, player, at, payload JSON, PK(match_id, seq))
jobs(job_id PK, kind, payload JSON, status, attempts, max_attempts,
     lease_owner, lease_until, last_error, created_at, updated_at)
seasons(season_id PK, name, created_at, game, status)
rosters(season_id, player_id, display, persona, model, PK(season_id, player_id))
fixtures(season_id, round, match_id, player_a, player_b, scheduled_at,
         PK(season_id, round, player_a, player_b))
results(season_id, match_id PK, player_a, player_b, winner, reason)
quotas(token_name, day, matches, renders, PK(token_name, day))
users(user_id PK, username, username_norm UNIQUE, email, email_norm UNIQUE,
      password_hash, role, created_at, updated_at)
sessions(session_id PK, user_id, token_hash UNIQUE, created_at, expires_at,
         last_seen_at, revoked_at)
eval_models(model_id PK, owner, name, base_url, provider, model, protocol,
            api_key_enc, key_fingerprint, ...)
eval_runs(run_id PK, owner, model_id, tracks, profile, seed, suite_version, status, ...)
eval_results(run_id, task_id, track, status, score, passed, ...)
lineups / lineup_heads / match_lineups / stage_packs / venues / venue_tables
coach_messages / webhook_deliveries / idempotency / season_locks
```

`seasons.game` / `seasons.status` 是后加的列，`season.py::_migrate()` 用
`PRAGMA table_info` 判断后 `ALTER TABLE`，旧库升级不会崩。
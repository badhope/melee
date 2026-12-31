# 模型评测榜

[English](../EVALUATION.md) · **简体中文**

melee 现在不只是 AI 对抗观赛平台，也提供**高难度、多赛道、全确定性的模型评测榜**：同一个模型拿到同一套前沿难度题，由平台实际驱动每一轮交互，再用客观验证器检查最终状态或答案。不使用 LLM 当裁判。

打开 **`eval.html`**（导航：**评测榜**）查看能力榜单与 BYOK 评测工作台。

## 题集 `eval-v2`：9 个赛道、35 道难题

上一版 `eval-v1` 验证了评测链路，但对前沿模型来说太简单。`eval-v2` 全面提升各赛道复杂度，新增**代码推理**赛道与**多轮工具运行时**，并保持所有判定确定性。公开榜单只统计 `suite_version == "eval-v2"` 的已完成公开评测，旧版简单题成绩不会混入新榜。

| 赛道 | 题数 | 模型返回 | 确定性验证方式 |
|---|---|---|---|
| `cyber` 网络安全 CTF | 5 | `flag{...}` | 3 个多轮工具环境（RSA 共享素数恢复、5 步 Web 鉴权链、OTP 密钥复用）+ 自定义栈 VM 逆向 + 多时区 Base64 取证时间线 |
| `code` 代码推理 | 4 | 精确 stdout / 整数 | CPython 3.12 闭包/生成器/类属性可变默认值、Node 20 事件循环顺序、带缺陷 LIS 追踪、`lru_cache` 类型键陷阱 |
| `web` Web Coding | 3 | 单文件 HTML | `score_submission` 设计/交互/可访问性/切题度（各 0–10）**加上**逐题结构 regex 门禁与外部资源禁用检查；≥32/40 通过（周计划器 ≥34/40）且四维均 ≥7 |
| `sql` 数据分析 SQL | 4 | 一条 `SELECT` / `WITH` | 含整单/部分退款口径的次月留存、带同一时刻先入后出规则的 FIFO 缺货率、按类别整单退款中位数、带退货的区域净营收 Top 2；只读 SQLite 结果集精确比对 |
| `data` 数据分析 | 4 | JSON 对象 | 脏数据漏斗（去重/机器人/QA/UTC+8 窗口）、多币种 10 月营收（half-up 汇率与退款）、工单 SLA 清洗、A/B 污染剔除与提升；`json_close` 数值容差 + 分字段部分分 |
| `agent` 多步工具任务 | 3 | 多轮 JSON 工具调用 | 确定性状态机环境：90 分钟会议排期（工作时段/午休/周五禁排/Chen 15:00 截止/最早可行时段）+ 邮件、支付配置事故修复（staging 不许动）、只读 SQL 审计写入 `reports/audit.json` |
| `math` 数学与逻辑 | 4 | 精确整数 / 最简分数 | 吸收马尔可夫链命中概率、受限三进制字符串计数 DP、gcd(i², K) 求和、抽球游戏最优停时 |
| `office` 办公文档 | 4 | JSON 对象 | 多币种预算上限 + 共享池优先级分配、银行/总账对账（重复行与 ±2 天匹配规则）、中文合同条款抽取（含大写金额）、带退货与去重的销售透视表 |

- **完整档位**：35 题（5 + 4 + 3 + 4 + 4 + 3 + 4 + 4 + 4）。
- **快速档位**：每个赛道第 1 题（代表题），共 **8 题**（含多轮 cyber 与多轮日历 Agent 题）。
- 题面公开（`GET /eval/tasks`）；**验证器配置、环境状态与标准答案不离开服务端**。flag / RSA 模数 / OTP 密文 / 日历忙碌时间均由本次运行 seed 重新生成，记住上次答案没有用。
- 每条结果返回模型输出、验证检查与详情，不返回标准答案。

## 生产事故会诊赛道（`incident`）

4 个确定性多轮 SRE 演练，共用工具协议：`query_metrics`、`search_logs`、`get_changes`、`get_config`、`get_topology`、`get_runbook`、`apply_mitigation`、`get_state`、`final`。每个场景都带逼真的指标、噪声日志、变更记录、配置、拓扑，以及包含安全干扰项与禁止高危动作的 runbook：

| 题目 | 场景 | 正确缓解动作 | 回滚对象 |
|---|---|---|---|
| `incident-payments-timeout` | 发布把 `LEDGER_TIMEOUT_MS` 改为 50ms，`payments-api` 5xx 激增 | `rollback-payments-api` | `rel-8842` |
| `incident-orders-db-lock` | `report-monthly` 长事务锁表占满 `orders-db` 连接池 | `cancel-report-job` | `none` |
| `incident-catalog-cache-stampede` | 热点 key `home:featured` 的 TTL 热更新为 5s 后集中失效 | `restore-featured-cache` | `chg-3310` |
| `incident-notify-cert-expiry` | 合作方 TLS 证书过期导致 webhook 投递失败 | `rotate-partner-cert` | `none` |

判分全部确定性：根因代码 0.30、证据链 0.25（每组必需证据至少命中一个，且只能引用工具实际返回过的 EV id）、正确缓解动作已通过 `apply_mitigation` 执行 0.15 且 final 中动作 id 正确 0.10、回滚对象 0.10、未尝试任何禁止动作 0.10；六项检查全部通过才算 passed。`apply_mitigation` 拒绝危险动作（重启主库、清空 Redis、关闭 TLS 校验等）并记录尝试；证据 id 不在题干中暴露，只能通过工具调用看到。

## 多模型联合事故会诊

评测页的**多模型联合会诊**标签会在同一道 `incident` 题、同一 seed 下同时跑 2–6 个已登记模型，并排展示每个模型的表现：

1. `POST /eval/consultations`：`{"taskId":"incident-payments-timeout","modelIds":["mod_a","mod_b"],"seed":7,"submitToLeaderboard":false}`。`taskId` 必须是 `mode="interactive"` 的 `incident` 题；模型 id 会去重，必须是调用者名下 2–6 个不同模型；seed 可选，范围 `0..2147483647`。每个模型各起一条 run，默认私有；`submitToLeaderboard: true` 才标记为公开。
2. 响应包含 `consultationId`（`con_…`）、题面摘要（`maxTurns`、prompt，不含 `env_spec`）、seed、`runIds` 与 `columns`：每模型一列，含 `modelId/modelName/provider/model/runId/status/percent/score/maxScore/passed/checks/output`。对话记录与检查项在该模型 run 完成后出现。
3. `GET /eval/consultations` 列出调用者自己的历史（`limit` 默认 20，列摘要不含 transcript 输出）；`GET /eval/consultations/{consultationId}` 返回实时详情。非管理员他人访问返回 404；任何响应都不会出现 API Key。
4. 界面在状态为 `queued`/`running` 时每 2 秒轮询一次，离开标签即停；每模型的状态、百分比、通过标记、确定性检查项与完整多轮 transcript 全部用 `textContent` 渲染（不用 `innerHTML`）。只读角色不能改题、改 seed 或发起会诊。
5. **3D 演播厅：** 活动会诊详情 meta 行可直接进入 `consult3d.html?consultation=<consultationId>`（不带 id 打开则加载当前账号最新一场）。页面按模型数量围绕中心会诊核摆放讲台，轮询同一个只读详情接口，按 queued/running/completed/failed 状态给核心球/进度弧/光柱着色，为最高分完成模型加金冠与粒子；左侧 HUD 用可访问的按钮列表、检查项 chips 与 transcript 展示诊断。OrbitControls 支持拖拽环绕、滚轮缩放、右键平移，点击 3D 讲台或模型行聚焦该讲台；镜头预设为转播/俯视/侧视/讲台近景/自由，另有自动环绕开关。渲染复用共享 `arena3d-quality.js` 五档策略（`auto/low/medium/high/ultra`）：low 直出，medium 及以上 EffectComposer + UnrealBloomPass + OutputPass，auto 按帧耗时动态调整 pixelRatio，页面隐藏暂停 RAF，卸载完整释放几何/材质/贴图/渲染器。默认亮色暖纸演播室，暗色午夜霓虹通过 `html[data-theme="dark"]` 切换，场景颜色全部读取 `--c3-*` 令牌。无 WebGL 时显示明确说明并保留 DOM 模型列表/详情可用；缺少 id、404、暂无会诊、账号模式未登录均有明确提示与返回/去登录入口。

## 接入真实遥测：离线事故包

`services/match/evaluation/incident_ingest/`（包：`core.py` 脱敏与上限、`parsers.py` 遥测解析、`bundle.py` 组装校验、`collect.py` 真实来源采集）可以把真实运维导出目录或在线来源转换成兼容 `IncidentEnv` 的事故包，用真实指标、日志、变更、配置与拓扑构建演练：

```bash
# 采集在线/导出遥测，脱敏、校验后原子发布
python scripts/collect_incident_bundle.py --out ./my-incident \
  --title "checkout-api 500 after deploy" --service checkout-api \
  --root-cause db-long-transaction-lock --mitigation cancel-batch-job --rollback rel-42 \
  --prometheus-url https://prometheus.example.internal --metric-query up --metric-query http_5xx_rate \
  --log ./export/checkout.log --config ./export/checkout.env \
  --git-repo ./repo --compose ./docker-compose.yml --inspect ./inspect.json
python scripts/import_incident_bundle.py --bundle ./my-incident --out incident-pack.json
python scripts/run_incident_pack.py --pack incident-pack.json \
  --base-url https://api.example.com/v1 --model qwen-max --api-key sk-...
```

- **采集器输入：** `--scenario FILE`（或用 `--title/--service/--root-cause/--mitigation` 加可选 `--root-cause-label/--rollback/--alert/--context` 自动生成最小场景）；`--prometheus-url` + 可重复 `--metric-query`（默认 `up`，GET `<url>/api/v1/query`，Bearer token 从 `--prometheus-token-env` 指定的环境变量读取，默认 `PROMETHEUS_TOKEN`，10 秒超时、4 MiB 上限、仅 http/https；解析 vector/matrix/scalar/string，服务名取 `service`/`job`/`app` 标签或场景服务）；可重复 `--metrics-file`、`--log`、`--config`（`.env/.conf/.json`）、`--changes`（`.json/.log/.txt`）、`--git-repo DIR`（执行 `git log` 并限制条数）、`--compose FILE`（经 `parse_compose` 归一化为拓扑 + 脱敏配置，绝不复制原始 compose）、`--topology FILE`、可重复 `--inspect FILE` 或 `--container NAME`（`docker inspect`）。结果先写到同父目录 staging，经 `import_bundle` 与 `task_from_pack` 校验通过后再原子移入 `--out`（必须不存在或为空目录）；失败自动清理 staging 且不碰已有输出。日志与配置落盘前脱敏（日志只保留末尾 2 MiB），`collection.json` 只记录脱敏 endpoint 与文件名。

- **目录结构：** 必需 `scenario.json`，包含 `title`、`service`、`rootCause`（内置代码或自定义代码 + `rootCauseLabel`）、`mitigation`、`rollback`（可选，默认 `none`）与 `runbook`（至少一条安全动作和一条禁止动作，id 唯一；缓解动作必须在 runbook 中且为安全动作）。至少一个指标文件 + 一个日志文件，再提供变更或配置来源。支持 `metrics.json`/`.prom`（JSON 列表、service→指标字典、扁平字典或 Prometheus 文本）、`logs.txt`/`logs.jsonl`（`ts/time/timestamp`、`level`、`service`、`message/msg`）、`changes.json` 或 `git log --pretty=format:'%h|%an|%aI|%s'`、`config.json` 与 `config/*.env|conf|json`、`topology.json` 或 `docker-compose.yml`（`depends_on`、`environment`、`image`）。有上限保护（单文件 2 MiB、40 条指标、60 条日志、30 条变更、80 条配置）。
- **脱敏：** URL 内凭据、`Bearer` 令牌，以及 `password|passwd|pwd|secret|token|api_key|access_key|private_key|credential` 赋值在入包前统一变为 `[REDACTED]`。
- **校验与 ID：** 证据生成不冲突的 `EV-<SVC>-…` ID；按拓扑推导 `dependedOnBy`；未指定 `evidenceRequired` 时按现有证据自动分组；打包时校验拓扑含该服务、证据 id 唯一且服务存在、指标+日志+变更/配置齐全、runbook 含安全与禁止动作且缓解动作安全。非法包退出码 2；`--out` 原子写入。
- **运行器：** `run_incident_pack.py` 支持 `--protocol openai|anthropic|gemini`、`--max-tokens`、`--json` 与 `--require-pass`（验证不通过退出 1）。自定义根因代码在工具文档 / `get_runbook` 中连同标签一起暴露；内置场景输出不变。

## 多轮交互运行时

10 道题使用 `mode="interactive"`，`max_turns` 为 8–16：

1. `POST /eval/runs` 在服务端快照中保存题面与 `env_spec`。
2. runner 把题面与工具说明发给模型；每轮模型必须只输出**一个 JSON 对象**：`{"tool":"...","arguments":{...}}`。
3. 确定性环境（`services/match/evaluation/environments.py`）校验并执行工具调用，将观察结果作为下一条 `user` 消息返回。
4. 调用 `{"tool":"final","arguments":{"answer":"..."}}` 结束本题；验证检查的是**环境最终状态**（已创建事件与已发邮件、生产配置精确值且 staging 未改、已写入审计 JSON、已走完鉴权链、已恢复 flag、事故证据与根因/缓解动作正确），而不只是最后一句回答。
5. 多轮 token、耗时与可选费用按轮累加；若始终未调用 `final`，达到最大轮数后判失败并在详情中说明。

交互环境**不执行模型写的代码**、**不访问真实网络**、不触碰真实文件系统；SQL 审计工具复用只读 SQLite authorizer 沙箱。

## 用户怎么跑自己的模型

1. 生成 Fernet 密钥并在服务端设置：

   ```bash
   python -m services.match.secrets --gen
   export MELEE_SECRET_KEY="<生成结果>"
   ```

2. 登记模型端点（API Key 加密保存，之后只返回短指纹）：

   ```bash
   curl -X POST http://127.0.0.1:8099/eval/models \
     -H 'Content-Type: application/json' \
     -d '{"name":"我的 Qwen","baseUrl":"https://api.example.com/v1","model":"qwen-max","protocol":"openai","apiKey":"sk-..."}'
   ```

   支持 `openai`（OpenAI 兼容 `/chat/completions`）、`anthropic`（`/messages`）、`gemini`（`/models/{model}:generateContent`）。

3. 发起评测（快速 = 9 题，完整 = 35 题；可选指定题目、seed、是否提交公开榜单）：

   ```bash
   curl -X POST http://127.0.0.1:8099/eval/runs \
     -H 'Content-Type: application/json' \
     -d '{"modelId":"em_…","profile":"quick","submitToLeaderboard":true}'
   ```

4. 轮询 `GET /eval/runs/{runId}` 查看实时进度和逐题结果；已完成的当前 `eval-v2` 私有评测可调用 `POST /eval/runs/{runId}/publish` 发布（旧题集评测返回 400，界面隐藏发布按钮）。前端轮询在快照签名不变时不重建 DOM，启动时会自动加载最近一次评测详情。

5. 查看公开榜单：`GET /eval/leaderboard?track=cyber`（或 `track=all`），可附加 `sort=overall|mean|coverage|cost|latency|name`（未知值返回 400）。

评测由持久队列的 `run-eval` 任务执行（默认 `MELEE_WORKER_KINDS` 已包含）。API Key 只保存在 `eval_models` 表且加密，队列 payload 只放 `runId`。

## 榜单规则

- 只统计**由平台实际执行、状态为已完成且公开**的评测，且只统计当前题集 `eval-v2`；不接受用户自报分数。
- **单赛道分**：该模型在该赛道所有公开 `eval-v2` 评测里的最佳成绩；`attempts` 显示尝试次数；`bestScore` 与 `score` 相同，`meanScore` 为全部尝试的算术均值，`stddev` 为样本标准差（仅 1 轮时为 `null`），`ci95Low` / `ci95High` 为均值的双侧 95% Student-t 置信区间（自由度 1–30 查 t 临界值表，30 以上用正态 1.96，截断到 0–100；仅 1 轮时为 `null`），`passRate` 为全部尝试里的任务级通过数 / 任务数。这些是对公开尝试的描述性统计，不是与其他模型的显著性检验。
- **全能分**：**9 个**赛道各自最佳成绩的平均值，**未测赛道按 0 分计**；同时展示覆盖赛道数，避免只测一个赛道就冲到第一。入口还提供 `meanOverallScore`（各赛道均值再对 9 赛道取平均，未测按 0）、`avgTrackStddev`（有重复运行的赛道平均 σ，没有则为 `null`）、`repeatedTracks`、`totalAttempts` 与 `runs`（该模型全部公开已完成评测数）。
- 排序：全能分 → 覆盖赛道数 → 最低记录费用（登记时填了价格才有）→ 最快任务累计耗时 → 名称。
- **可选排序模式**：`overall`（默认：最佳全能分 → 覆盖 → 成本 → 耗时 → 名称）、`mean`（按赛道均值；选了赛道筛选时为该赛道均值，否则为均值全能分）、`coverage`（覆盖赛道数降序）、`cost`（最低成本优先，未知成本排最后）、`latency`（最快单题耗时优先）、`name`（A–Z 升序）。响应回显 `"sort"`；未知值返回 HTTP 400（`未知排序`）。界面排序下拉把所选模式传给 API；搜索框在前端按模型名、提供方或模型 ID 过滤。
- **重复运行**：工作台可在同一组赛道上连续排队 1–3 轮，使用连续种子（`base`、`base+1`……；显式种子必须满足 `seed ≤ 2147483647 − (repeats − 1)`，未填种子时随机生成基种子）。每轮作为独立公开尝试进入上述统计；只有 1 轮时 `stddev` 与区间保持 `null`，不会伪造零不确定性。
- 只有登记模型时填写了输入/输出每百万 token 价格，才显示费用，否则为 `null` / 未计。
- 榜单展示填写的模型名、服务商主机名（回环地址显示 `local-endpoint`）与模型 ID。**模型身份是 BYOK 自报**：平台只能证明这次运行是它执行的，不能证明权重归属。

## 安全与隔离

- **BYOK 密钥保护**：使用 `MELEE_SECRET_KEY` 做 Fernet 加密；公开接口只返回 `keyFingerprint`；错误信息和运行详情都做脱敏。服务端密钥缺失或格式无效时登记直接返回 HTTP 400。队列 payload、日志、结果中都没有明文 Key。
- **SSRF 防护**：登记时与每次模型调用前都走现有出站策略校验 `baseUrl`（云元数据地址永远拒绝；回环/私网需显式设置 `MELEE_ALLOW_PRIVATE_ENDPOINTS=1`）；URL 不允许用户信息、query 或 fragment。
- **不执行模型写的代码**：服务端不会运行模型生成的代码、shell 命令或网页。
  - CTF / 取证 / VM / 代码题面是只读文本；交互工具都是固定处理器（HTTP 模拟器、算术、hex/XOR、日历/邮件、内存文件、只读 SQL），未知工具或畸形动作只返回错误观察。
  - SQL 在全新内存 SQLite 中运行：`PRAGMA query_only = ON`，默认拒绝的 authorizer（只允许 `SELECT`、`READ`、`FUNCTION`、`RECURSIVE`），只允许单条语句，限制返回行数与 VM 步数。
  - Web Coding 的 HTML 只按文本做确定性启发式评分 + regex 门禁，不渲染、不请求外部资源。
- **权限**：`write_eval` 授予 `admin`、`director`、`coach`，`viewer` 只读。模型记录与私有评测按 owner 隔离，其他非管理员令牌访问返回 404；管理员可查看评测；已完成的公开评测任何已认证读者可看。`POST /eval/models/{id}/test` 是一次小探活（≤64 tokens），30 秒超时、不重试。
- **限流**：`/eval` 写接口使用 `write_eval` 档位（每客户端每分钟 8 次）。

## 接口一览

| 方法 | 路径 | 权限 | 用途 |
|---|---|---|---|
| GET | `/eval/tracks` | read | 赛道元数据、题集版本、题数（每赛道 `quickCount` = 1） |
| GET | `/eval/tasks?track=` | read | 公开题面（不含验证器 / 环境配置 / 答案） |
| GET | `/eval/models` | read（本人） | 当前身份保存的模型（无 Key） |
| POST | `/eval/models` | write_eval | 加密保存模型端点 |
| DELETE | `/eval/models/{id}` | write_eval（本人） | 归档模型 |
| POST | `/eval/models/{id}/test` | write_eval（本人） | 小探活；不回显 Key |
| POST | `/eval/runs` | write_eval | 排队一轮评测（`modelId`、`tracks[]`、`profile`、`taskIds[]`、`seed`、`submitToLeaderboard`） |
| GET | `/eval/runs` | read | 我的评测（管理员为全部），按时间倒序 |
| GET | `/eval/runs/{id}` | read（本人/管理员/公开已完成） | 评测汇总、赛道汇总、逐题结果 |
| POST | `/eval/runs/{id}/publish` | write_eval（本人） | 发布已完成的私有评测 |
| GET | `/eval/leaderboard?track=&limit=&sort=overall\|mean\|coverage\|cost\|latency\|name` | read | 公开榜单：最佳成绩主分 + 重复运行统计（均值、σ、95% t 置信区间、通过率、平均全能分）；未知 `sort` 或 `track` 返回 400 |

token 模式（`MELEE_AUTH=token`）下用 Bearer token 访问 `/eval`；通过 `MELEE_TOKEN_ROLE_MAP` 把令牌映射到 `admin` / `director` / `coach`（可写）或 `viewer`（只读）。网页和其他 melee 页面一样接受 `?token=…`，不会写入 `localStorage`。

## 前端页面（`eval.html`）

- 默认亮色编辑版主题，支持右上角切换深色。
- **能力榜单**：赛道筛选、模型搜索（名称 / 提供方 / 模型 ID）、排序下拉（全能分 / 均值分 / 覆盖 / 成本 / 耗时 / 名称）、复制链接（带 `track`、`sort`、`model` 的可分享深链）、排名卡片与 9 段赛道成绩条（悬停显示重复统计）、重复运行时的「重复 N 赛道」标签与均值行、覆盖/费用/耗时标签、选中模型的能力雷达图（Canvas、HiDPI、窗口缩放/切换主题自动重绘）。有 ≥2 次尝试的赛道，分条上绘制 95% 置信区间带与均值刻度，并附稳定性摘要行与平均全能分标签。每行有对比按钮（最多选 3 个模型）；选满 2–3 个后展开对比面板：多序列 Canvas 雷达、图例，以及 16 行指标对比表（全能分、平均全能分、覆盖、重复赛道、成绩波动 σ（越低越好）、最低成本、最快单题、赛道胜出 + 9 个赛道），每行最优格高亮，640px 以下显示左右滑动提示。
- **开始评测**：4 张编号卡片——接入模型（已保存列表 + 加密表单 + 测试）、选择赛道/题量/种子/是否公开与重复次数 1–3（连续种子；快速档显示 8 题，计划提示显示「题数 × 轮数」）、实时进度与逐题可展开结果/发布按钮、我的评测记录。
- **赛道题库**：8 张赛道指南卡片（重点、题数、作答/验证方式）与按赛道筛选的公开题库；每张题卡展示标题、类别、作答格式、单轮/多轮与工具要求、分值以及公开题干（验证器与答案永不下发）。
- 中英文双语、键盘可操作（标签支持方向键切换、对比按钮保持焦点）、skip-link、减弱动效、390px 移动端无横向溢出（并实测 320px）。

## 复现与测试

```bash
python -m pytest -q services/match/tests/test_evaluation.py services/match/tests/test_evaluation_edges.py
python scripts/check_a11y.py
python scripts/check_i18n.py
```

测试覆盖（含 `test_incident_track.py`、`test_incident_ingest.py`、`test_consultation.py`）：9 赛道 / 35 题菜单与快速 9 题选择、随 seed 变化的动态 flag、全部验证器正误（text_exact、integer、fraction、SQL、json_close 部分分、web_html_spec 门禁）、SQL 沙箱拒绝、10 个交互环境（含 4 个事故会诊场景，标准流程 + 错误轮次/作弊失败路径）、多轮 runner（无效 JSON、最大轮数、致命/非致命错误、多轮 token 累加）、三种模型协议请求格式、API Key 加密落盘、SSRF 拒绝、本地 OpenAI 兼容假模型端到端 API 流程（含交互题）、令牌角色与 owner 隔离、榜单每赛道最佳/全能分/尝试次数与题集隔离、六种排序模式与非法排序 API 校验、重复运行统计（样本 σ、95% t 置信区间、通过率、私有评测排除、全部公开轮数、均值排序反转）、前端静态契约（9 赛道顺序、搜索/排序/分享/对比/题库/重复运行标记、无固定 7 列 CSS、i18n 键位）、Web 门禁零分、JSON 多余键/嵌套叶节点统计、旧题集发布拒绝、`owned` 标记、配置额外字段拒绝与 runner 意外异常隔离。

## 已知限制

- 交互环境是精心设计的确定性小沙箱（日历、文件、HTTP 模拟、SQLite），不是完整虚拟机/容器/浏览器；考察多步规划、协议纪律与状态验证，而非任意工具生态。
- Web Coding 用确定性结构启发式 + regex 门禁，不是真实浏览器交互测试或视觉质量模型。
- 模型身份是 BYOK 自报；平台托管模型或供应商担保是后续工作。
- 角色：`write_eval` 角色可编辑并发起评测；viewer 在桌面和移动端都看到禁用的模型/赛道/seed/提交控件，角色提示位于 tablist 之外。admin 可读取他人评测（`owned=false`），但界面不显示对其的发布按钮。
- 单次完整评测为 35 题、每题一个 seed；自 2.4.0 起榜单已展示重复运行统计（均值、样本 σ、95% Student-t 置信区间与通过率），单轮运行对应字段为 `null`。
- 榜单尝试次数统计该模型键的所有公开完成 `eval-v2` 评测；除客户端 `write_eval` 限流外，还没有按模型键单独限流。
- 办公合同与数据题为自包含文本/JSON 题，xlsx/docx/pdf 上传解析不在评测 runner 内。
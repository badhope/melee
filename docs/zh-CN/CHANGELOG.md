# 更新日志

[English](../../CHANGELOG.md) · **简体中文**

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本。

## [2.24.0] — 2027-01-01

### 变更 — 门面发布：十种语言 README、24 秒动态演示、用 3D 演播室重拍的新画廊与仓库清理

- **README 门面：** 重写 `README.md` 与 `README.zh-CN.md`，把新人第一眼该看到的东西放到最前——品牌头图（`docs/assets/readme-hero-en.png`、`readme-hero-zh.png`）、徽章、24 秒动态演示（`docs/video/demo-en.gif`、`demo-zh.gif`）、在线演示按钮（https://melee.83.229.127.54.nip.io）、核心亮点（45 个赛制、五档 GPU 感知 3D 赛场、3D 联合会诊、9 赛道 35 题评测榜、Web Coding 赛场、导播/转播、可自托管）、截图墙、60 秒上手、仅 BYOK 边界、架构图与 Star 引导；不再引用任何旧图。
- **十种语言：** 新增 `README.zh-TW.md`（繁体中文）、`README.ja.md`、`README.ko.md`、`README.es.md`、`README.fr.md`、`README.de.md`、`README.pt-BR.md`、`README.ru.md`；每份都保留同一套语言切换、头图、动态演示、截图墙、在线演示入口与许可/品牌落款。英文为母版；`docs/BRAND.md` 与 `docs/zh-CN/BRAND.md` 写明语言/素材/翻译政策，`docs/README.md` 与 `docs/zh-CN/README.md` 链接全部十种语言。
- **重拍画廊与动态素材：** 删除全部 40 张 3D 改版前旧截图和旧视频/旧社交图；每语言重拍 12 张（`01-home` … `12-mobile-watch`），全部来自真实隔离本地实例，覆盖 3D 国际象棋与 3D 德州扑克赛场、亮色 3D 联合会诊舞台、评测榜、Web Coding 赛场、战报、赛季、导播台与移动端首页/观战；`scripts/make_brand_assets.py` 用真实画廊截图与品牌 SVG 渲染 1600×720 头图和 1280×640 社交卡；`scripts/record_walkthrough.py` 录约 24 秒 Chromium 流程（首页滚动 → 国际象棋观战拖进度 → 3D 棋盘点画质切换 → 3D 会诊点画质切换 → 评测榜 → Web Coding）并编码 H.264 MP4 与 10 fps 调色板优化 GIF。
- **可复现素材管线：** 重写 `scripts/capture_gallery.py` 以拍 12 张新画廊（真实二十问直播、真实 Web Coding 对局、3D 调试钩子、3D 图用 JPEG、移动端 reduced-motion、正常流程零 console error）；新增 `scripts/seed_eval_demo.py`，起本地假 OpenAI 供应商并通过真实 API 建 4 个模型、quick 9 题评测并发布榜单、2 模型排障会诊；`scripts/_harness.py` 读取 `MELEE_COOKIE` 并为账号模式写请求补 `Origin`；删除过时的 `scripts/capture_screenshots.py` 与 `scripts/make_social_card.py`；`docs/screenshots/README.md` 写明 12 张清单与复现步骤。
- **仓库、发布与部署清理：** 删除 GitHub 上过时的 v1.x Release（保留 tag 与 CHANGELOG 历史）、删除旧 dependabot 分支、更新仓库描述/主页/话题，发布 `v2.24.0` GitHub Release 并附动态 GIF、社交卡、品牌包与 `SHA256SUMS.txt`；GitHub/Gitee/GitCode `main` + tag 三端同步，melee-hk 部署并公网核验。外部阻塞如实保留：没有受信任 Windows 代码签名证书（安装包未签名、未重打 Windows 二进制），仅 BYOK（无平台托管模型）。
- **测试与发布：** 新增 `test_brand_v224.py`，校验 README 语言切换/相对链接、十种语言齐全、截图表引用的文件真实存在、GIF 为多帧动图且体积合理、品牌图存在、版本一致为 2.24.0、旧素材/旧脚本/旧 Release 已删除、文档索引链接；全量 `scripts/verify_all.sh` 门禁 ALL GREEN（`/tmp/melee-verify-2240.log`；1858 passed / 1 skipped，行 93.05%、分支 85.67%，Chromium UI 49/49，对比度 26/26，i18n 23/0，无障碍 10 页 0 问题，前端 gzip 324.6/720 KiB，验收 38/0，韧性 15/0，前端 78/78，视觉回归零差异，安装器模板 v2.24.0；Pillow 1 条 moderate 告警不变）；已部署 melee-hk 并公网核验。

## [2.23.0] — 2026-12-31

### 新增 / 修复 — 剩余事项收口：失败路径配额回滚、3D 联合会诊演播、真实遥测采集器

- **失败路径配额与半建场：** `routes/season_routes.py` 在 `run_season` 抛出任何异常（不只 `SeasonBusyError`）时都先退回预扣的赛季配额再上抛。`routes/matches.py` 把顺序改为 扣配额 → `log.create_match` → 编队快照 → `enqueue_match`，入队成功才是提交点；此前任一步失败统一调用 `_rollback_failed_create`（经新增 `workqueue.discard_pending` 删除未领取的 `job-<matchId>`，按存在情况清理 `events`/`coach_messages`/`matches`/`match_lineups` 行，退回 1 格比赛配额），`RuntimeError` 映射为可读 503。入队成功后 `ensure_inline_worker` 失败只记日志，不回滚可能已被其他 worker 接手的任务。
- **3D 联合会诊演播：** 新增 `apps/web/consult3d.html` + `src/consult3d.js` + `src/consult3d.css`，从 `GET /eval/consultations/{id}` 驱动 2–6 个模型讲台围绕中心会诊核（queued/running 每 2 秒轮询、签名门控 DOM 重绘）：CanvasTexture 评分牌、按状态着色的核心球/进度弧、胜者金冠与粒子爆发、OrbitControls 拖拽环绕/缩放/平移、点击讲台聚焦、广播/俯视/侧视/讲台近景/自由镜头补间、自动环绕、可访问 HUD 详情（检查项与 transcript）、WebGL 缺失回退提示，并复用 `arena3d-quality.js` 五档画质（auto/low/medium/high/ultra，low 直出、medium 以上 EffectComposer+Bloom+OutputPass、auto 帧耗时动态调 pixelRatio、隐藏页暂停 RAF、卸载完整释放几何/材质/贴图）。默认亮色暖纸演播室，暗色为午夜霓虹，由 `--c3-*` 令牌与 `melee:theme` 切换；移动端按钮 ≥44px 且无横向溢出。`eval-consult.js` 在会诊详情 meta 行新增 `consult3d.html?consultation=<id>` 入口。
- **真实遥测采集器：** 新增 `services/match/evaluation/incident_ingest/collect.py` 与可执行 `scripts/collect_incident_bundle.py`：支持 Prometheus HTTP API（`--prometheus-url`、可重复 `--metric-query`、环境变量 `PROMETHEUS_TOKEN` 走 Bearer；解析 vector/matrix/scalar/string，10 秒超时、4 MiB 上限、仅 http/https）、指标文件、日志文件（脱敏并截断到 2 MiB 尾部）、`.env/.conf/.json` 配置、changes JSON 或真实 `git log`、compose 拓扑/配置（PyYAML `parse_compose` 归一化，不复制原始 compose）、可选 topology JSON，以及 `docker inspect`（实时命令或导出 JSON）：容器 service 标签、镜像、环境变量脱敏、网络与 `depends_on`。采集先写入同父目录临时 staging，经 `import_bundle` + `task_from_pack` 校验通过后原子移入不存在或为空的输出目录；失败自动清理临时目录且不触碰输出路径。日志/配置/变更/git/compose/inspect/URL 中的密钥在落盘前脱敏，`collection.json` 只记录脱敏 endpoint 与文件名。
- **文档口径：** ROADMAP 的 1.20 标题改为已交付参照，RELEASE 签名清单 3 项保持未勾并补外部证书阻塞说明，EVALUATION 中英文补采集器与 3D 演播说明，CHANGELOG/STATUS/PROJECT-BASELINE/README 中英文推进 2.23.0。外部阻塞如实保留：没有受信任 Windows 代码签名证书，平台托管模型保持 BYOK。
- **测试与发布：** 新增 `test_audit_v223.py`（12 项）覆盖未领取任务清理、入队/编队失败回滚与配额退回、入队后不回滚、赛季通用异常退配额，采集器针对本地真实 HTTP 假 Prometheus + 真实临时 git 仓库 + compose/inspect/config/log 夹具的端到端采集与密钥不泄漏断言、采集失败清理、CLI JSON/退出码，以及 3D 页面/CSS/i18n/JS 静态契约。真实无头 Chromium 验收覆盖从 `eval.html#consult` 进入、3D 渲染、点击讲台聚焦、镜头预设、自动环绕、画质切换（low 直出 vs high composer）、亮/暗主题、390×844 移动端、未知 ID/未登录状态，正常流程零 console/pageerror。全量 `scripts/verify_all.sh` 门禁 ALL GREEN（`/tmp/melee-verify-2230.log`）；三端同步与 melee-hk 部署记录见 `docs/archive/plans/2026-12-31-v2.23-remaining-work-plan.md`。未重打 Windows 二进制，安装包未签名。

## [2.22.0] — 2026-12-31

### 修复 — 全仓 bug 扫描：请求上限、配额/状态正确性、资源清理与官方库替换

- **请求体上限与 JSON 错误：** 请求体上限改为按路径区分——`/matches/import-episode` 与 `/matches/import-episode/live` 共用 8 MiB episode 上限（+16 KiB 包装），不再被全局 2 MiB 拦死；新增纯 ASGI 的 `_BodySizeLimitMiddleware` 按实际接收字节计数，chunked / 无 Content-Length 请求无法绕过，并在时间预算内丢干净余下 body 后返回可读 413。`/matches/import`、两个 episode 导入路由、`/director/{id}/cue` 与 `/webhooks/redispatch` 的非法 JSON 统一返回 400 而非 500；导入路由在验证或写入失败且场次尚未建立时退回预扣配额。
- **输入校验与响应头：** `director/cue` 拒绝 null/列表/Infinity 等非整数 `durationMs`（400）；`POST /webhooks/redispatch` 拒绝非对象请求体并把阻塞投递移到线程池；`parseStartAt` 拒绝 NaN/Infinity；`POST /auth/ticket` 签发票据使用对外声明的 60 秒有效期；流接口 429 带 IETF 限流头与真实 `Retry-After`；分享链接对 matchId 做 URL 编码；剪辑下载只接受安全渲染文件名；导出 ID 做校验；Web Coding 预览记录器配置 JSON 转义 `<`、`>`、`&`；账号模式 CSRF 改比完整 `host[:port]`，拦截同主机不同端口的跨站写请求。
- **限流与赛季：** 把 `limits` 的窗口重置时间（Unix 时间戳）换算成相对剩余秒数 `reset_in`，`RateLimit: ...;t=` 反映真实剩余窗口，`Retry-After` 不再写死 60；双循环的 `remaining_fixtures()` 与 `/seasons/{id}` 的 `played` 标记改用有序 `(playerA, playerB)` 对，第二回合不再被误判为已打（也不再漏扣配额）。
- **资源生命周期：** ffmpeg 渲染失败路径统一关闭 stdin、terminate/kill、wait 并关闭管道（`_stop_process`），避免孤儿/僵尸进程；LLM/HTTP 选手只关闭自己创建的 httpx 连接池，worker 与赛季执行在 `finally` 中关闭选手；实时 episode 写入异常时关闭 `EventLog`，每场锁改用弱引用表。
- **官方库替换：** `docker-compose.yml` 只用 PyYAML 解析——语法错误抛 `IncidentBundleError`（HTTP 422），不再静默回退手写解析；Prometheus 文本指标改用官方 `prometheus_client.parser.text_string_to_metric_families`（转义标签、时间戳、NaN/Inf）；账号邮箱校验改用 `email-validator==2.2.0`（Unlicense，已补 NOTICE），展示邮箱保留原始大小写。
- **前端修复：** Web Coding 赢家徽标每次渲染重建一次，不再用 `insertAdjacentHTML` 累积多个 `wcRibbon`；OBS 叠加层对畸形 `gameState.board` 行、`view.narration`、`view.players` 与 `lastMove` 做容错，不再渲染崩溃。
- **测试与发布：** 新增 `test_audit_v222.py`（27 项）覆盖请求体上限/chunked 中间件、JSON 错误、配额退回、导播/webhook/时间解析、双循环有向对阵标记、限流相对重置、票据 TTL、ffmpeg 子进程清理、选手连接归属、文件名校验、记录器转义、邮箱校验与前端源码契约；同步更新 `test_incident_ingest.py`、`test_api_routes.py`、`test_auth.py`。全量 `scripts/verify_all.sh` 门禁 ALL GREEN（日志 `/tmp/melee-verify-2220.log`，精确计数见归档的 v2.22 计划），三端同步与 melee-hk 部署记录见 `docs/archive/plans/2026-12-31-v2.22-bug-scan-plan.md`。未重打 Windows 二进制，安装包未签名；仅 BYOK 边界不变。

## [2.21.0] — 2026-12-31

### 变更 — 评测子系统深挖：按赛道拆包题库、查询字段投影、批量会诊摘要

- **题库模块化：** 1,347 行的 `services/match/evaluation/tasks_v2.py` 拆为 `evaluation/tasks_v2/` 包——`common.py`（共享 `_task`/`_interactive` 构造器）、`builder.py`（按固定赛道顺序组装 `build_v2_tasks`），以及每赛道一个聚焦模块（`cyber`、`code`、`web`、`sql`、`data`、`agent`、`incident`、`math`、`office`）。`catalog.py` 与 `manifest.py` 继续从包导入 `build_v2_tasks`；题 ID、顺序与评分均未改变。
- **运行查询投影与死代码清理：** `store.py` 定义统一的 `_RUN_PUBLIC_COLUMNS` 投影，供 `get_run_detail`、`get_run_summary`、`list_runs` 与新增的 `get_run_meta`（附带 `owner`，不读 snapshot/manifest/结果载荷）共用。`get_run_snapshot` 与 `get_run_manifest` 只读各自单列，`publish_run` 只校验状态/manifest 列，删除无调用的 `get_run_internal` 与 `published_run_for`。`list_runs(include_owner=True)` 消除管理员列表 N+1；`run_eval_job` 改用 `get_run_meta` + 新的 `get_run_result_statuses`，不再重复加载完整 snapshot/detail；运行详情与日志路由先从元数据鉴权，通过后才加载结果正文。
- **榜单与批量摘要：** `leaderboard()` 只选聚合所需运行列，并用 `eval_results JOIN eval_runs` 限定为当前 manifest 下公开且完成的运行，不再全表分组结果。新增 `get_run_summaries()` 单连接批量返回轻量摘要（窗口函数取首条结果），`list_consultations()` 用它把逐 run 连接替换为一次批量查询。合成基准（10 场会诊 × 6 模型 × 35 条结果，120KB 快照 + 20KB manifest、5KB 输出，7 次中位数）：榜单 35.75ms → 11.70ms，`list_runs(owner, 50)` 27.20ms → 3.29ms，`list_consultations(owner, 30)` 28.94ms → 12.78ms。
- **会诊正确性与界面渲染：** `_consultation_status()` 成为详情与历史共用的唯一状态规则（全完成→completed、完成+失败混合→completed、全失败→failed、有运行中→running、其余 queued），并补显式单测。`eval-consult.js` 缓存详情与历史签名，2 秒轮询在内容未变化时跳过 DOM 重建；`#evConsultStatus` 更新为运行中进度或最终「All N/N models finished / 全部 N/N 个模型已完成」（中英新增 i18n 键），无活动会诊时清空该行。
- **测试、门禁与发布：** `test_evaluation_edges.py` 覆盖 `get_run_meta`、单列快照/manifest 读取、损坏 JSON 回退、`include_owner` 与批量首条结果一致性；`test_consultation.py` 增加状态规则、批量存储与前端契约标记；架构中英文文档改为 `tasks_v2/` 包说明。全量 `scripts/verify_all.sh` 门禁 ALL GREEN（`/tmp/melee-verify-2210.log`）：1810 passed / 1 skipped，行覆盖率 93.22%、分支覆盖率 86.12%，Chromium UI 审计 49/49（本机缺 Firefox/WebKit：SKIP），对比度 26/26，i18n 23/0，无障碍 10 页 0 问题，前端 gzip 302.3/720 KiB（html 28.3、css 37.5、js 236.5），外部验收 38/0（45 个赛制），韧性 15/0，前端单测 78/78，视觉回归 4 图零差异，安装器模板 v2.21.0；ruff、bandit（0 medium）、licenses、contract、CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）、Docker、installer 全过。版本 2.21.0；未重打 Windows 二进制，安装包仍未签名；仅 BYOK 边界不变。发布与部署记录见 `docs/archive/plans/2026-12-31-v2.21-code-deepening-plan.md`。

## [2.20.0] — 2026-12-31

### 变更 — 全仓代码体检：移除旧兼容壳、聚焦模块拆分、更轻的会诊历史

- **移除旧兼容：** `accounts.py` 只接受 Argon2id（删除 v2.5.0 `scrypt$` 校验/升级分支、辅助函数与常量；回归测试断言旧哈希直接拒绝且不触发重哈希）。`worker.judge_missing_key` 改用结构化 `player_id` 关键字参数，不再解析旧中文错误串。删除 `evaluation/client.py` 私有别名（`_as_int`、`_content_text`）与 `engine/textarena_adapter.py` 私有别名（`_columns_from_board`、`_says_no_moves`），测试改为直接导入真实模块。清理 `word_association.py` 未使用参数、未用局部变量/导入，以及 `scripts/verify_dockerfile.py` 不可达的重复 return。
- **后端模块化：** `services/match/evaluation/incident_ingest.py` 拆为包——`core.py`（上限、错误、脱敏、文件读取）、`parsers.py`（指标/日志/变更/配置/compose 解析）、`bundle.py`（事故包组装、校验、`task_from_pack`）与 `__init__.py` 公开门面。多模型联合会诊持久化移到 `evaluation/consultation_store.py`，`store.py` 聚焦模型、运行、结果与榜单。
- **前端模块化：** 多模型联合会诊控制器从 `eval.js`（2,124 → 1,825 行）抽到 `apps/web/src/eval-consult.js`，以 `createConsultController(...)` 工厂接收模型/当前标签/写权限 getter 与 `bind()` 事件绑定。`eval.js` 只保留标签接线与启动调用；所有动态文本仍只用 `textContent`，静态契约测试同时覆盖两个文件。
- **性能与工具：** 新增 `store.get_run_summary()`，只查询运行聚合列与首条结果的状态/分数/通过/错误；会诊历史与列表不再逐列加载完整 transcript、检查项、快照或 manifest。`scripts/check_licenses.py --write` 重写依赖表时保留 NOTICE 后的人工维护段落（前端/服务端 vendored 资源），不再截断，并删除未使用的 `OPTIONAL`/`DEV_ONLY` 常量。完成态会诊摘要字段补充了显式回归覆盖。
- **文档更新：** 双语 README 头部由 20+ 条历史发布横幅与重复「最新」段压缩为当前版本一条 + CHANGELOG/ROADMAP/EVALUATION 链接；ARCHITECTURE 中英文赛制数（45 live / 未装可选 TextArena 时 44）、模块图与账号哈希说明同步；`zh-CN/EVALUATION.md` 交互题数修正为 10；`docs/PLATFORM.md` 与 `evaluation/catalog.py` 注释更新；`docs/zh-CN/REFERENCE-UPGRADE-PLAN.md` 标注已归档（v2.11–v2.16 已交付）。计划归档于 `docs/archive/plans/2026-12-31-v2.20-code-health-plan.md`。
- **测试与发布：** 全量 `scripts/verify_all.sh` 门禁 ALL GREEN（`/tmp/melee-verify-2200.log`）：1809 passed / 1 skipped，行覆盖率 93.2%，分支覆盖率 86.13%，Chromium UI 审计 49/49（本机缺 Firefox/WebKit：SKIP），对比度 26/26，i18n 23/0，无障碍 10 页 0 问题，前端 gzip 体积 301.9/720 KiB（html 28.3、css 37.5、js 236.1），外部验收 38/0，韧性 15/0，前端单测 78/78，视觉回归 4 图零差异，安装器模板 v2.20.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过。版本 2.20.0；未重打 Windows 二进制，安装包仍未签名。外部阻塞不变（无受信任代码签名证书，仅 BYOK）。

## [2.19.0] — 2026-12-31

### 新增 — 多模型联合事故会诊与真实遥测事故包

- **多模型同场事故会诊（`eval_consultations`、`/eval/consultations`）：** 从 4 道 `incident` 演练中选一道，勾选 2–6 个已登记 BYOK 模型并可选 seed；每个模型各自一条 run，同题同 seed 独立作答。`POST /eval/consultations` 返回按模型分列的会诊详情；`GET /eval/consultations` 列出本人历史；`GET /eval/consultations/{id}` 返回实时进度、分模型得分/通过标记、确定性检查项与完整多轮 transcript。默认私有（`submitToLeaderboard` 才发布到公开榜单）；非管理员他人访问返回 404，响应绝不包含 API Key。`eval.html` 新增「多模型联合会诊」标签页：选题、勾选模型、seed、进度、并排分列展示状态/百分比/检查项/对话记录、历史列表、排队/运行中每 2 秒轮询、只读角色禁用写入；所有动态文本用 `textContent`（不使用 `innerHTML`）。新增 `test_consultation.py`（4 项）覆盖参数校验、强弱两模型并排、私有/公开榜单、存储缺 run 容错与前端静态契约。
- **离线遥测事故包导入（`incident_ingest.py`）：** 把真实运维导出转换为确定性 `IncidentEnv` 场景。解析器支持 Prometheus 文本 / JSON 指标、纯文本/jsonl 日志、`changes.json` / `git log`、`config.json` 与 `config/*.env|conf|json`、`topology.json` / `docker-compose.yml`（`depends_on`、`environment`、`image`）。密码/令牌/凭据（password|passwd|pwd|secret|token|api_key|access_key|private_key|credential 赋值、`Bearer`、URL 凭据）在打包前统一脱敏为 `[REDACTED]`。`scenario.json` 提供标题/服务/根因/标签/缓解/回滚/runbook（至少一安全一禁止动作，缓解必须安全）；导入器生成唯一证据 ID、计算 `dependedOnBy`、缺省自动分组、校验后输出兼容 `IncidentEnv` 的任务快照。自定义根因代码在 `IncidentEnv.tool_docs()` 中带标签展示，内置场景输出保持不变。新增 CLI：`scripts/import_incident_bundle.py`（原子写入，非法包退出码 2）与 `scripts/run_incident_pack.py`（对任意 OpenAI/Anthropic/Gemini endpoint 跑包，输出 transcript 与得分，`--require-pass` 失败退出 1）。新增 `test_incident_ingest.py`（9 项）覆盖脱敏、全部分支解析、compose 回退、端到端导入 + 满分求解、校验错误与 CLI 行为。
- **文档、测试与发布：** `docs/EVALUATION.md` 与中文版补充联合会诊 API/界面与遥测导入说明；`test_architecture.py` 与 `test_evaluation.py` 的路由/前端契约同步；ROADMAP/STATUS/BASELINE/README/CHANGELOG（中英）推进到 2.19.0；收尾计划归档于 `docs/archive/plans/2026-12-31-v2.19-closeout-plan.md`。
- **外部阻塞（未变，不造假）：** Windows 安装包仍未签名（无受信任代码签名证书）；melee 仍只支持 BYOK 模型（无平台托管模型或供应商担保）。ROADMAP 的明确不做清单不变；本版本不包含 3D 会诊演播舞台。

## [2.18.0] — 2026-12-30

### 新增 — eval-v2「生产事故会诊」赛道（现实工程演练）

- **新增 `incident` 赛道（4 道高难多轮题，eval-v2 现为 9 赛道 / 35 题）**：`incident-payments-timeout`、`incident-orders-db-lock`、`incident-catalog-cache-stampede`、`incident-notify-cert-expiry`。每个场景都是确定性值班演练，带逼真的指标、噪声日志、变更记录、配置、拓扑，以及包含安全干扰项与禁止高危动作的 runbook。
- **`IncidentEnv`（`services/match/evaluation/incidents.py`）**：受控进程内工具环境，提供 `query_metrics`、`search_logs`、`get_changes`、`get_config`、`get_topology`、`get_runbook`、`apply_mitigation`、`get_state`、`final`；未知服务/工具/动作返回可读错误；证据 id 只能从工具输出看到并记录 `seen`；禁止动作被变更安全策略拒绝并记录尝试。
- **严格确定性判分**：根因代码 0.30、证据链 0.25（每组必需证据命中一个，且只能引用存在且通过工具查看过的 EV id）、正确缓解动作已执行 0.15 + final 写明动作 id 0.10、回滚对象 0.10、未尝试危险变更 0.10；六项全过才算 passed。final JSON 字段：`root_cause / evidence / mitigation / rollback / summary`；同时接受 Markdown 代码块、带说明文字的嵌入 JSON 与结构化对象答案。
- **目录/清单/界面/文档**：`catalog.TRACKS` 新增 `incident`（生产事故会诊 / Incident Response）；manifest 冻结 35 题 / 9 赛道并重算哈希；`eval.js` 的 `TRACK_ORDER` 加入 `incident`，i18n 新增 `eval.trackShort.incident`，快速/完整档位文案改为 9/35（中英同步），`eval.html` 静态回退文案同步；`docs/EVALUATION.md` 与中文版补充赛道、工具、场景表与评分细则；README 更新至 2.18.0。
- **测试**：新增 `services/match/tests/test_incident_track.py`（14 项），覆盖 4 个场景的黄金工具路径、禁止动作拒绝、部分得分、非法/未查看证据、回滚与 JSON 解析边界、工具过滤与错误、确定性与脚本化模型多轮 runner 集成；既有评测测试计数从 31/8 更新为 35/9，并为事故题补充黄金脚本。

## [2.17.0] — 2026-12-30

### 新增 — Benchmark 竞技场计划清零：10 个原 planned benchmark 全部原生 live（45 个 live 赛制）

- **十个纯函数确定性引擎**：`go`（9×9 围棋：提子、自杀禁入、简单劫、连续停着 / 162 手中国规则数子、黑贴 5.5 目）、`dark-hex`（7×7 暗棋六边形连接：撞子探明并交出回合、满盘按子数结算）、`bargaining`（4 件私密估值物品轮流报价、接受/拒绝、六次未成交判和）、`word-association`（2 队 × 2 人、线索类别 → 6 候选词、3/2/1 分、4 回合轮换出题/猜词）、`word-art`（2 队 × 2 人、10 张预置 ASCII 图案、4 候选词、3/2/1 分、3 回合）、`coin-game`（2v2 私有 6×6 棋盘、队友偏好颜色、+1/−1 金币、`[红1, 蓝1, 红2, 蓝2]` 严格交替）、`stratego`（10×10 隐藏 40 子阵型、侦察兵滑行、工兵拆弹/间谍刺元帅/炸弹同归、夺旗即胜）、`catan`（19 格岛屿 54 顶点/72 边、蛇形开局、确定性骰子、强盗、修路/定居/城市、4:1 银行、先到 10 分）、`diplomacy`（12 领地紧凑地图 2–4 人同时 hold/move/support、支援切断、对撞弹回、击退、补给中心过半胜）、`avalon`（5–6 人梅林/派西维尔/忠臣对刺客/莫甘娜、提案与 5 连否决、任务、刺杀梅林）。
- **目录收口**：`services/match/benchmarks.py` 所有条目都带 `gameId` 且为 `live`；安装 TextArena 时 `liveGames == 45`（未安装 44），`planned` 清零。`registry.catalog()` 为 10 个新 id 提供 label/players/family/benchmark，`source: builtin`。
- **选手 / 提示 / 转播接线**：`agents/strategy.py` 为 10 个新赛制补齐确定性默认策略（围棋/Stratego/卡坦岛/阿瓦隆/画猜/金币等），默认 `BoardAgent` 可合法完赛；`prompting.py` 新增 10 份 `PromptProfile` 规则协议；`messages.py` 与 `apps/web/src/i18n.js` 补齐中英 `game.*` 赛制名；`teams.py` 与 `messages.py` 新增 `good`/`evil`（仁方/影方）；`api.js` 新增图标/色调；`scripts/_demo.py` 与 `scripts/seed_demo.py` 补齐双语演示名单与演示顺序。
- **观战面**：新引擎统一暴露矩形 `gameState.board`，2D `renderBoard` 与通用 3D 网格无需特判即可呈现围棋 9×9、Dark Hex 7×7、Stratego 10×10、卡坦岛 5×5、外交 2×6、阿瓦隆 1×N、议价 1×4、联想词 1×6、ASCII 画猜 6×12 与金币协作 6×12 双棋盘。
- **文档与测试**：`docs/BENCHMARK-ARENA.md` 与中文版新增第 7 批、列出 45 赛制完整库并把「计划中 / 先走导入」改为无；README/README.zh-CN、STATUS、ROADMAP、PROJECT-BASELINE 推进到 2.17.0。新增 `services/match/tests/test_benchmark_games_batch5.py`（23 项）覆盖 10 个引擎规则、隐藏信息边界、非法/错误分支、弃权、确定性与 JSON 序列化；`test_benchmark_games_batch4.py`、`test_coup.py`、`scripts/acceptance.py` 的旧计数 35/34 更新为 45/44；`test_benchmark_games.py` 改为断言全目录 live。全部赛制通过完整 `test_games_parity.py` 契约套件（269 项：解说、导播提示、离线/在线一致、战报核验、帧渲染）。

## [2.16.0] — 2026-12-30

### 新增 — 回放、高光与转播层（叠加层生命周期、竖屏故事板短片、rrweb 操作回放）

- **OBS / CasparCG 叠加层生命周期**：`apps/web/src/overlay.js` 暴露 `window.meleeOverlay`，提供 `update(data, debug)`、`play()`、`stop()`、`getState()`（version 1），并保留 `window.update` / `window.play` / `window.stop` 别名兼容 CasparCG 默认 HTML 模板约定。`update` 支持 `matchId`、`lang`、`preview`、`visible`、`view` 快照与单条 `event`；`stop()` 断开 SSE、取消重连定时器并保留最后一帧（不黑屏），`play()` 重新拉取最近 320 条事件并重连；`beforeunload` 自动清理；重复调用幂等；派发 `meleeoverlay:update/play/stop` 事件。原有透明背景 DOM 结构（`.ob-panel`、`.ob-board`、`.ob-last`、`.ob-narr`）不变。新增中英文档：`docs/OVERLAY-CASPARCG.md`、`docs/zh-CN/OVERLAY-CASPARCG.md`。
- **声明式高光故事板（`services/match/highlight_spec.py`）**：借鉴 Editly 的 JSON 剪辑单——每个镜头是纯数据对象，包含场景层、标题/副标题文字层、逐事件时间线（`startMs`/`stopMs`/progress）、从 `narration.line`/`thought.delta` 提取的旁白层，以及 `transition`（首段 `cut`，后续 `fade` 160 ms）。顶层 spec 带格式 `melee.storyboard/1`、宽高/fps（默认 1080×1920 @ 10fps）、完整源事件（便于离线复现）与规范化 `specHash`；提供纯函数 `validate_storyboard`、`write_storyboard`、`build_highlight_spec`。
- **故事板渲染器 + API + 战报界面**：`render_storyboard(spec, out_path)` 把所有镜头渲染成一条 H.264 MP4，镜头间做淡入叠化，标题/副标题/旁白由 spec 图层驱动（旁白位于竖屏底部安全区上方），临时文件原子替换，同一份 spec 输出相同帧序列。新增路由 `GET /matches/{id}/storyboard`（limit/perEventMs/template/lang）与 `POST /matches/{id}/storyboard/render`，返回 spec、`storyboard.json` 下载（`GET /matches/{id}/clips/storyboard.json`，JSON Content-Type）与 MP4 地址。战报页新增**竖屏 1080×1920** 版式选项与**渲染竖屏故事板**按钮，展示视频和 storyboard.json 下载链接；补齐中英 i18n 键。原有逐段高光渲染保持不变。
- **Web Coding 操作回放（rrweb 可行性 → 已落地）**：可行性确认：vendor `rrweb` 2.4.2 UMD（`apps/web/vendor/rrweb/rrweb.umd.min.js` + `style.min.css`，MIT，已登记 NOTICE）；仅当预览请求带 `?record=1` 时，服务端把录制库与一个极小的 `postMessage` 桥接脚本内联进响应（普通预览仍与提交内容逐字节一致，CSP 保持 `sandbox allow-scripts; default-src 'none'; connect-src 'none'`）。父页面校验 `event.source`/比赛/选手，接收最多 3000 条事件，通过 `melee-webcoding-host` 消息停止，并用 rrweb `Replayer` 在弹窗内回放。Web Coding 查看弹窗新增**操作回放**（`wcReplayBtn`）、录制状态/事件数、**停止并回放**、**重新录制**、自适应缩放与关闭清理；补齐中英 i18n 键。
- **测试/实测**：新增 `test_highlight_spec.py`（故事板确定性、图层/旁白/转场、校验边界、竖屏旁白帧、真实 1080×1920 MP4 + ffprobe、路由同步/边界、storyboard.json 下载）；`test_broadcast_surfaces.py` 新增 CasparCG 生命周期契约；`test_web_coding_arena.py` 新增按需注入/CSP + vendor/UI 接线；`test_architecture.py` 更新路由清单。浏览器实测：叠加层生命周期（`stop` 保留画面、恢复 SSE、语言/预览/显隐更新、非法数据拒绝）、Web Coding 录制（`录制中 · 11 个事件`）→ Replayer 回放真实页面 DOM、战报渲染故事板（`1080×1920 · 2 段 · 10.8s` + storyboard.json 链接），零控制台/页面报错。全量门禁通过；未重打 Windows 二进制。

## [2.15.0] — 2026-12-30

### 新增 — 多人赛制分角色/阵营贡献评分、角色榜与 Werewolf 竞价发言实验

- **角色归因引擎（`role_stats.py`）**：纯事件日志模块，支持 `secret-mafia`、`coup`、`codenames`。推导每名选手的角色/阵营（黑手党/侦探/医生/村民；Coup 手牌与主角色；Codenames 队长/队员与动态队伍）、存活情况、关键动作（夜间击杀/医生救人/调查/投票/发言；Coup 声称/政变/刺杀/抢劫/质疑/阻挡/翻牌；Codenames 线索/正确/中立/对手/刺客翻牌/弃权），计算 `actionScore`（单场归一 0–100）与 `roleScore = 60% 操作分 + 40% 团队胜负 credit`；队内 `creditShare` 之和为 1.0；确定性 MVP。不触碰赛季单挑 Elo。
- **洞察/战报/榜单 API**：`/matches/{id}/insights` 与 `/recap` 返回 `roleStats`（双语角色/阵营标签、按评分排序的选手、关键动作、队伍汇总）；`/stats` 新增 `roleLeaderboard`，聚合最近 60 场站内多人赛制（`coup`、`codenames`、`secret-mafia`），只统计 melee（导入统计返回空），含按赛制/角色/选手的场次、胜场、胜率、平均/最高角色评分与 MVP 次数。
- **界面**：战报页新增「分角色表现」区（角色/阵营徽章、角色评分条、操作分、队内贡献、存活、关键动作、MVP 高亮）；首页侧栏新增「分角色榜」卡片，角色标签按语言显示；补齐中英 i18n 键。
- **Werewolf Arena 竞价发言实验**：新增 `services/match/speaking_auction.py`，确定性复刻 Werewolf Arena 的竞价选人（最高价入选、排除上一发言者、并列时被提及者权重 ×2、种子随机），并新增 `docs/zh-CN/WEREWOLF-AUCTION-REPORT.md`，含 1200 seed 模拟表（并列约 50/50；被提及约 66.5%；排除上一发言者 100%；唯一最高价 100%）。不改 Secret Mafia 默认轮次与事件契约，不引入上游运行依赖。
- **测试/实测**：新增 `test_role_stats.py`（7 项：Coup/Codenames/Secret Mafia 固定回放贡献断言、事件不可变、团队 credit/MVP/占比不变量、榜单聚合、archive overview 仅站内范围、竞价确定性与边界）。浏览器实测首页分角色榜（6 行）与代号战报（4 张角色卡 + MVP 高亮），零控制台/页面报错。全量门禁通过；未重打 Windows 二进制。

## [2.14.0] — 2026-12-30

### 新增 — Inspect AI 式冻结 manifest、任务契约与 EvalLog 端点

- **冻结清单（`evaluation/manifest.py`）**：一份确定性 manifest 冻结 `eval-v2` 全部 31 道题、8 条赛道、服务端完整任务哈希、scorer/solver/sandbox 版本与全局隔离策略。清单 ID `melee-eval-v2-2026-12-30`，`manifestHash` 为规范化 JSON 的 sha256；任一任务定义变化都会改变其 `taskHash` 与 manifest 哈希。`/eval/manifest` 返回公开清单。
- **显式任务契约**：每个 `EvaluationTask` 都声明 Inspect 风格的 `dataset / solver / scorer / sandbox`（并进入 `/eval/tasks` 公开序列化）：数据集名/sampleId/版本、solver 的 tool_loop/single_turn + maxTurns + 提示词版本、确定性 scorer 名称/版本/无 LLM 裁判、逐题 sandbox 策略（`network=false`、`hostFilesystem=false`、`readOnlyHost=true` 及按类型超时）。版本常量 `verifier-v1` / `solver-v1` / `sandbox-policy-v1` 位于 `evaluation/models.py`。
- **绑定 manifest 的运行与榜单隔离**：`eval_runs` 保存 `manifest_id`、`manifest_hash`、完整 `manifest_snapshot`、`verifier_version`、`solver_version`；`eval_results` 保存 `verifier_version`（runner 对每次结果包括错误都会写入）。`/eval/leaderboard` 按 `manifest_hash` 过滤（默认当前；可用 `?manifest=<hash>` 查看其它冻结清单），不同 manifest 永不混榜；非当前 manifest 的运行禁止发布。`/eval/tracks`、`/eval/tasks`、运行详情与榜单响应都带 manifest id/hash/current 标记。
- **EvalLog 端点（`GET /eval/runs/{run_id}/log`）**：Inspect 风格 JSON，含 `version=2`、`status`（started/success/error）、`eval` 规格（eval_id、模型、配置、manifest 元数据、sandbox）、`plan.steps`（solver/scorer/scorers/sandbox）、`results`、`stats`（耗时 + 模型 token 用量）、`sandbox` 隔离声明与逐题 `samples`（input/output、嵌套 score、checks、usage、`verifierVersion`、`taskHash`、逐题 sandbox）。访问控制与运行详情一致（所有者/管理员/已公开完成），不含 API Key、隐藏验证器规格或标准答案。
- **不再兼容旧格式**：首次连接会删除旧版 `eval_runs`/`eval_results` 并以新 schema 重建；旧题集运行与 `eval-v1` 兼容路径全部移除（`create_run` 拒绝旧题集版本）。`eval_models`（BYOK 凭据）保留。前端移除旧题集徽章，改为 manifest 徽章、主视觉 manifest 标签、**下载 EvalLog** 按钮与运行列表 manifest 短哈希。
- **测试/实测**：新增 `test_eval_manifest.py`（4 项：确定性 manifest 与变更敏感性、旧表删除但保留模型、EvalLog 契约/状态映射、API manifest + EvalLog + manifest 隔离榜单）；既有评测测试从旧题集隔离更新为 manifest 隔离并断言 `verifierVersion`；浏览器实测 `eval.html`：主视觉 `Manifest melee-eval-v2-2026-12-30 · 53ae9cb7`，运行徽章含 manifest，下载 EvalLog 得到 `melee-eval-<id>.evallog.json`（`version=2`、`status=success`、3 个 sample），零控制台/页面报错。全量门禁通过；未重打 Windows 二进制。

## [2.13.0] — 2026-12-30

### 新增 — Web Coding 的 axe-core 规则目录客观可访问性评分

- **服务端审计引擎（`engine/web_a11y.py`）**：内置 axe-core 4.14.1 的 105 条规则目录（`axe_rules.json`，MPL-2.0 元数据改编，NOTICE 已登记）。默认 `melee-static-axe` 引擎可静态执行 **60 条规则**，覆盖文本替代、名称/标签、地标、标题、列表、表格、ARIA 合法性、焦点/交互结构等；另 45 条依赖布局/动态 DOM 的规则（如 `color-contrast`、`target-size`）明确记为 `incomplete`（`reason=static-runtime-cannot-verify`），不再静默忽略。独立 0–100 `score` 采用 Lighthouse 影响权重（critical 10 / serious 7 / moderate 3 / minor 1）。
- **可选真实 axe-core 浏览器模式**：vendor `vendor/axe-core/axe.min.js` + LICENSE + LICENSE-3RD-PARTY.txt（MPL-2.0）；设置 `MELEE_A11Y_BROWSER=1` 后，经 Playwright + vendored axe-core 离线渲染提交 HTML（拦截全部网络请求、不导航）返回 `mode=browser`、`engine=axe-core-browser`。缺少运行时/浏览器或超时时明确降级为静态并标注 `reason=browser-runtime-unavailable`、`degraded=true`。
- **评分与接口细节**：新增 `evaluate_submission()` 返回四维分数、启发式基线、紧凑 `accessibilityAudit`（engine、mode、降级原因、score、penalty、violationIds、violationsByImpact、违规 id/impact/help/count、passes、incompleteCount、inapplicable）与评级。可访问性 = 旧 0–10 启发式减去规则级扣分（critical 2.4 / serious 1.4 / moderate 0.7 / minor 0.3）；`score_submission()` 保持 `dict[str,int]` 契约。`WebCoding.apply` 在提交里保存 `accessibilityAudit`，并在 `web.submit` effect 负载中暴露 `accessibilityMode` / `accessibilityViolations`。
- **验证器与界面**：`_verify_web_html` 与 `_verify_web_html_spec` 增加 `accessibility_audit` 检查项，详情带模式/引擎；结构门禁不过仍记 0 分。Web Coding 卡片与查看弹窗显示 `可访问性审计 static · 1 项违规` 及规则 ID（中英 i18n 已加）。
- **测试/实测**：新增 `services/match/tests/test_web_a11y.py`（8 项：规则目录/60 静态+45 待复核覆盖、跨四级 impact 的 37 条规则夹具、单调与规则级平扣分、`evaluate_submission` 详情、`WebCoding.apply`、验证器检查、显式降级、Playwright/Chromium 主机上的真实 axe 浏览器对照）。浏览器实测 `webcoding.html`：卡片显示 `可访问性审计 static · 1 项违规`，弹窗显示 `heading-order`，零控制台/页面报错。内置脚本 HTML 得 37/40（静态违规 `heading-order`）；评测 `SAMPLE_HTML` 维持 37/40 且静态零违规；真实 axe 浏览器对照在脚本 HTML 上报 `heading-order`、在 SAMPLE_HTML 上报 `color-contrast`（静态模式明确待复核）。全量门禁通过；未重打 Windows 二进制。

## [2.12.0] — 2026-12-30

### 新增 — Theatre.js 式舞台导演序列、SMAA 抗锯齿与序列驱动的 VFX/灯光

- **声明式舞台导演（`arena3d-sequence.js`）**：借鉴 Theatre.js 的零依赖关键帧引擎——缓动库、标量/向量轨道采样、轨道叠加求和与 cue 跨越检测。内置三条预设：`intro`（1.6 秒宽 FOV + 舞台灯光渐亮）、`winner`（3.2 秒曝光/主光/VFX 抬升 + FOV −1.8° 推近，并在 0.06 秒触发一次舞台中心金色 burst cue）、`capture`（每次吃子/特殊 cue 的 0.9 秒主光/VFX 轻抬）。
- **统一驱动所有舞台通道**：`arena3d.js` 在加载完成后播放 `intro`，终局庆祝时同帧播放 `winner`，棋盘吃子与特殊场景 cue 播放 `capture`；`applyStageState()` 把序列轨道与衰减中的冲击脉冲合成，驱动相机 FOV、色调映射曝光、主光强度与 `arenaShell.setVfxIntensity()`。`reducedMotion` 跳过全部序列；`__arena3dDebug.sequence` 暴露 active/played/tracks，`data-sequence` 同步活跃序列 ID。
- **官方 Three r187 SMAA**：vendor `SMAAPass.js` + `SMAAShader.js`（MIT，NOTICE 已更新），仅在无 MSAA 的 `medium` 档启用；high/ultra 继续使用 2x/4x MSAA，low 直出。`data-smaa` / `__arena3dDebug.quality.smaa` 可查。评估过 pmndrs/postprocessing 6.39.6（zlib，构建 635KB raw／约 158KB gzip），最终采用其效果链思路 + 更轻的官方 SMAA Pass + 现有 Bloom/电影调色。
- **VFX 强度通道**：`arena3d-vfx.js` 新增 `setIntensity(0.1–2.2)`，序列轨道可调光束、余烬与拱门火花；low 档保留空操作接口。
- **测试/实测**：新增 `services/match/tests/test_arena_stage_sequence.py`（5 项）与 `apps/web/test/arena3d-sequence.test.mjs`（4 项）；浏览器实测 Coup 终局 medium/high/ultra：`intro`+`winner` 同时活跃，1 秒时轨道达 fovOffset −1.54 / exposure +0.143 / light +0.50 / vfx +0.59，SMAA 仅 medium 开启，零控制台/页面报错。全量门禁通过；未重打 Windows 二进制。

## [2.11.0] — 2026-12-30

### 新增 — 非棋类关键事件刚体 cue、镜头冲击与 Web Coding / 德州扑克近机位

- **非棋类关键事件物理**：新增纯函数模块 `arena3d-cues.js`，对五个专用场景的公开状态做快照与差分，把真实瞬间交给 cannon-es：Coup 淘汰/翻牌、秘密黑手党夜晚击杀/白天投票出局、海战棋命中/击沉、吹牛骰掉骰、代号翻牌/翻出刺客。`arena3d.js` 把座位/局部坐标解析成世界坐标后调用扩展的 `rigidEffects.burst(x, z, color, count, options)`（可按 cue 调 `scale / spread / up / ttl`），刚体碎屑不再只限棋盘吃子。
- **镜头冲击**：淘汰/击沉/刺客等 cue 触发 `triggerImpact(strength)`——短促 FOV 推近 + 曝光脉冲，指数衰减后恢复基础 FOV/曝光；`reducedMotion` 下静默，`__arena3dDebug.physics.impact` / `data-impact` 暴露脉冲值；cue 同时写 `data-physics="burst"` 供自动化验收。
- **取景拉近**：Web Coding Arena 专用场景尺寸补 `6.6`，2 人工作台放大 16%（3 人 1.02、4 人 0.92），并加专属近机位；德州扑克加独立近机位，牌面、筹码与筹码数更易读。
- **参考项目研究（Phase 0）**：浅克隆并对照 15 个开源项目（`_references/`，不进仓库），产出 `docs/zh-CN/REFERENCE-NOTES.md` 与 `docs/zh-CN/REFERENCE-UPGRADE-PLAN.md`；本版先采用 Theatre.js 的「事件 → 序列 cue」思路做零依赖纯函数，并扩展 cannon-es。
- **测试/实测**：新增 `services/match/tests/test_arena_special_physics.py`（5 项）与 `apps/web/test/arena3d-cues.test.mjs`（7 项）；浏览器实测 Coup（seq 97，impact 0.32）、代号（seq 19）、秘密黑手党（seq 34，impact 0.78）、吹牛骰（seq 17，impact 0.56）、海战棋（seq 26，impact 0.44）均触发碎屑且零页面报错；Web Coding 与德州扑克取景已重拍检查。全量门禁通过；未重打 Windows 二进制。

## [2.10.0] — 2026-12-29

### 新增 — 真实 cannon-es 刚体物理 + 更丰富的演播室 VFX（体积光、余烬、拱门火花、电影调色）

- **cannon-es 物理引擎**：vendor `cannon-es` 0.20.0（MIT）并附 LICENSE 与 NOTICE 登记。新增 `arena3d-rigid.js` 运行真实 `CANNON.World`（重力 11.5、1/60 固定步长、桌面高度平面碰撞体、实例化金箔网格）与对象池刚体：终局胜利礼花（ultra/high/medium 分别 76/44/18 片金箔）与直播棋类单步消失 1–3 枚棋子时的吃子碎屑。刚体受重力抛洒、翻滚、落地弹跳并停留淡出；`reducedMotion` 不发射；`low` 档既不 import 模块也不下载 cannon-es。
- **更多视觉效果**：新增 `arena3d-vfx.js` 加入体积光束（ultra 3 / high 2 / medium 1）、金/青漂浮余烬点云（180/90/42）与沿拱门流动的火花（36/24/0），全部使用主题令牌并按画质增减，low 返回空组。`arena3d-arena.js` 驱动 `vfx.update(now)` 并随外壳释放。
- **电影感调色 Pass**：Bloom 之后新增 `ShaderPass`（`GRADE_SHADER`），按档叠加暗角、轻胶片颗粒和 ultra 专属边缘轻微色散，在 OutputPass 之前执行；low 保持直出。新增画质字段 `vignette` / `grain` / `chroma`，调试接口新增 `__arena3dDebug.rigid` 与 `viewState` 暴露物理就绪/活跃刚体数与对局状态。
- **测试/实测**：新增 `services/match/tests/test_arena_physics_vfx.py`（6 项）锁住 cannon-es vendor/许可证、刚体模块 API、仅 low 以上动态加载、VFX 接线、调色 Pass uniforms 与 low 下限；`arena3d-quality.test.mjs` 补充新调色字段断言。浏览器实测直播象棋吃子碎屑（medium 活跃 32 个刚体）与终局礼花（high 活跃 44 个）均触发且零报错。全量门禁通过；未重打 Windows 二进制。

## [2.9.0] — 2026-12-29

### 新增 — 五档 GPU 感知渲染：Ultra 拉满、Low 兜底、GPU 分级与 auto 动态分辨率

- **五档画质（`auto / low / medium / high / ultra`）**：`arena3d-quality.js` 建模完整阶梯。`low` 是绝对下限（1x 像素比、无阴影、无 PBR 贴图、无 Bloom/MSAA/天际线、直出渲染，不下载贴图包、GLTFLoader 与模型）；`medium` 1–1.5x；`high` 2–3x，2048 软阴影、8x 各向异性、2x MSAA、全套 PBR；`ultra` 拉到 2.5–4x 超采样、4096 软阴影、16x 各向异性、4x MSAA、更强 Bloom（0.30/0.48/1.00）、420 星尘与 1.08 曝光。
- **GPU 能力探测**：读取 `WEBGL_debug_renderer_info`（unmasked 渲染器/厂商）、`MAX_TEXTURE_SIZE`、`MAX_SAMPLES`、`EXT_texture_filter_anisotropic`、`navigator.deviceMemory` / `hardwareConcurrency`、指针类型、Save-Data 与 WebGPU 可用性。`classifyGpu` 区分 `software`（SwiftShader/llvmpipe → low）、`integrated`（medium）、`discrete` / `apple`（8 核 + 8GB + 8K 纹理 → ultra）与未知（high）；探测结果写入 `__arena3dDebug.quality.gpu` 与 `data-gpu-class`。
- **auto 动态分辨率**：`auto` 模式下用平滑帧耗时调速，平均帧耗时超过 18/21ms 时缓慢降低像素比，低于 14.5/12ms 时缓慢回升，并限制在各档 `[minPixelRatio, pixelRatio]` 区间；auto 解析到任何档（包括 low）都生效。手动档位保持固定，选择 Ultra 就按最高画质渲染。
- **真正的 Ultra 管线**：自定义 `WebGLRenderTarget({ type: HalfFloatType, samples })` 喂给 EffectComposer，实现 high/ultra 的 2x/4x MSAA；Bloom 强度/半径/阈值与色调映射曝光随档位变化；擂台贴图各向异性经 `setArenaTextureAnisotropy` 按档设置；low 直接释放 composer/Bloom Pass；天际线仅在 low 以上动态 import GLTFLoader；`loadArenaTexturesForCurrentQuality` 仅在 low 以上懒加载 22 张贴图包（low 后续切高时按需加载）。
- **测试/文档**：`arena3d-quality.test.mjs` 扩展覆盖 GPU 分类、ultra 上限、环境映射与动态分辨率步进；新增 `services/match/tests/test_arena_performance.py` 锁住页面接线、low 资源跳过、MSAA/composer/Bloom/各向异性和双语文案。全量门禁通过；未重打 Windows 二进制。

## [2.8.0] — 2026-12-29

### 新增 — 开源 3D 生态：GLTFLoader + 复用《现代富翁 · 环游四十格》的 Kenney CC0 城市/自然模型

- **官方 GLTFLoader 入 vendor**：引入 Three.js r187 `GLTFLoader.js` 及依赖 `BufferGeometryUtils.js`、`SkeletonUtils.js`（MIT），放在 `apps/web/vendor/three/addons/`；在 `index.html`、`watch.html` 补齐 `three/addons/` importmap（arena3d 页原本已有），真正用 glTF 模型替代纯手搭几何。
- **复用自有开源项目的 CC0 模型**：把本地开源游戏《现代富翁 · 环游四十格》/《行商记》里的 9 个 Kenney GLB（7 栋 City Kit Commercial 建筑 + 2 棵 Nature Kit 树）、共享贴图 `Textures/colormap.png` 和 `License.txt` 复制进 `apps/web/assets/arena/models/`（CC0 1.0，无新增限制）。新增 `arena3d-skyline.js` 在演播室拱门后搭微缩城市天际线：按包围盒归一高度、用 `--a3-skyline-*` 令牌染深蓝/青色立面、窗格轻微自发光、树木点缀、低画质不加载、异步加载不阻塞首帧。
- **主舞台 + 首页/观战迷你舞台**：完整 Melee Studio 擂台在后缘放 11 栋楼 + 6 棵树；首页主视觉和观战 3D 视窗用紧凑版 5 栋楼 + 2 棵树（`compact: true`）。reduced-motion 下迷你舞台等异步模型就绪后补一帧 `renderOnce()`；`skyline.dispose()` 在销毁时释放克隆几何/材质/贴图。
- **测试/文档**：新增 `services/match/tests/test_arena_skyline.py` 校验 9 个 GLB + 共享贴图 + CC0 许可证、GLTFLoader 依赖链、JS 无硬编码颜色、低画质回退、importmap 与两处舞台的销毁逻辑。全量门禁通过；未重打 Windows 二进制。

## [2.7.0] — 2026-12-29

### 变更 — Melee Studio 3D 舞台重做：新擂台、真实 3D 棋子、后期处理与首页新主视觉

- **擂台外壳重做**：去掉过大的头顶光环与青光雾，改为低矮黑曜石转播圆台、紧凑 PBR 桌面、24 段黄铜/玻璃包边、蚀刻刻度、地面光轨与后景黄铜/青色拱门。背景仍由 CSS 径向演播室负责，全景天空只用于 PMREM 环境反射，让舞台更暗、更可控。
- **国际象棋变成真实 3D 棋子**：chess 与 chess-openings 改为 Staunton 风格车削/挤出棋子（兵、车、挤出马头、象、后/王冠与十字），象牙/黑曜石 PBR 材质配金属饰件，摆在带木框和黄铜包边的棋盘上，不再用圆柱加精灵符号。
- **选手舱与 HUD**：选手舱改为轻量黑曜石底座 + 黄铜圈 + 毛毡内垫 + 玻璃铭牌 + 队伍色环 + 3D 核心光球；HUD 显示“思考中 / 胜者”，不再重复显示“IN SEAT”，2–6 人座位自动缩放。
- **Three.js 后期处理**：引入官方 r187 `EffectComposer`、`RenderPass`、`UnrealBloomPass` 与 `OutputPass`（MIT），中/高画质启用克制的 Bloom，低画质保持直出；关闭 `renderer.info.autoReset` 并逐帧归零，让 `__arena3dDebug.stats` 统计整帧渲染而不是最后一个全屏 Pass。
- **相机取景**：棋盘类使用适配紧凑桌面的新机位；专属场景沿用原来的 `max(5, size×0.8)` 半径但换成新的更高转播角度，35 赛制演示库全部回到画面内（Chess、Coup、Codenames、Tak、Battleship、Twenty Questions、Tic-tac-toe、Santorini 已实测桌面、顶视/侧视与 390×844 移动端）。
- **首页 / 观战迷你 3D 舞台重做**：低圆台 + 紧凑木框毛毡桌 + 后景拱门，接入地面/木纹/黄铜/毛毡 PBR 贴图，选手改为底座 + 队伍核心光球，去掉桌面卡牌/筹码杂物，修正中央标记与 HUD 重叠。
- **测试**：`test_halo_textures.py` 更新为演播室背景断言（`scene.background = null` + PMREM 环境），并补充 Composer/Bloom/Output 接线检查。全量门禁通过；未重打 Windows 二进制。

## [2.6.3] — 2026-12-29

### 修复 — 深挖审计：Accept-Language 权重、幂等并发竞态、登录跳转与事件流生命周期

- **Accept-Language 权重**：`language.parse_accept_language` 现在解析 `q` 值、忽略 `q=0`，按权重选择支持的语言（同权重保持请求顺序），不再盲信请求头顺序；非法或越界权重被忽略。
- **幂等并发**：`idempotency.begin` 把清理、查询与占位插入放进 `BEGIN IMMEDIATE` 事务，两个并发的首次请求同 key 会串行化，第二个返回约定的 409 `IdempotencyInFlight`，而不是抛 SQLite 主键冲突。
- **登录开放重定向加固**：`apps/web/src/auth.js` 的 `safeNext` 用固定 origin 的 `URL` 校验目标，拒绝协议相对路径、反斜杠、控制字符、非 http(s) 协议与 `login.html`；`/\evil.example` 这类值登录后无法跳出院站。
- **SSE / 事件流生命周期**：`sse.js` 防止重复 error 事件叠加多个重连定时器，并在关闭时清理等待中的定时器；`main.js` 与 `webcoding.js` 在快速切台时关闭晚到的旧事件流，避免两场比赛事件混在一起；`overlay.js` 按 seq 去重并在重连后清除错误标记。
- **前端细节与清理**：`pageUrl` 让观战/3D/Web Coding 快捷跳转携带 `api`/`token`/`lang`；`shareLink` 的事件深链保留 API/分享 origin；`eval.js` 榜单刷新保留当前排序；Web Coding 切场保留查询参数；触控横滑在忽略目标上重置状态；移除 `roster.py` 未使用的 `cursor` 与 `rehydrate.py`/`control.py` 重复的局部 `sqlite3` 导入。
- **测试**：新增 `services/match/tests/test_deep_audit_263.py`（q 值矩阵、幂等执行中/冲突/重放/abort、并发 begin 串行化）与 `apps/web/test/auth.test.mjs`（safeNext 矩阵）。全量门禁通过；未重打 Windows 二进制。

## [2.6.2] — 2026-12-29

### 修复 — 媒体原子写、媒体 GC 误删与更稳的 JSON 提取

- **媒体原子输出**：`storage.atomic_write_bytes` 改用唯一的 `tempfile.mkstemp` 同目录临时文件 + `os.replace`；分享卡（`card.py`）、高光渲染（`render.py`）与 `LocalStorage.write_bytes` 全部走这条路径。ffmpeg 先写带原扩展名的唯一同目录临时文件（保证格式探测正常），完成后再原子替换目标；失败会清理临时文件，绝不会发布半截 mp4。
- **媒体 GC 误删**：`gc_media` 此前把文件名里任何含 `tmp` 的普通文件都当临时垃圾，match ID 含 `tmp` 的比赛剪辑/分享卡可能被误删；现在只识别真正的 `.tmp-`/`.tmp` 约定。
- **评测 JSON 提取**：`_scan_json` 改为解码所有嵌入 JSON 候选并返回内容最充分的值，而不是遇到第一个 `[`/`{` 就返回（例如 `Step [1]: {"answer": 42}` 以前会被解析成 `[1]`）。
- **测试**：新增 `test_deep_audit_262.py`（4 项）覆盖原子替换/失败清理、含 `tmp` 的 match ID 的 GC、渲染失败清理与 JSON 提取偏好。全量门禁通过；未重打 Windows 二进制。

## [2.6.1] — 2026-12-28

### 修复 — 深挖审计跟进：预览隔离、生成页转义、出站重定向

- **Web Coding 预览隔离**：预览响应新增 `Content-Security-Policy: sandbox allow-scripts`，即使在新标签页直接打开模型生成的页面（「Open in tab」）也不能以应用同源身份运行；`wcOpen` 同时加上 `rel="noopener noreferrer"`。脚本演示页对标题/页脚的选手 ID 做转义、先截断原始 brief 再做 HTML 转义、移除无效的调色板三元表达式，并给 `localStorage` 加 try/catch，避免沙箱预览中点击 Add/Enter 因存储被禁而中断渲染。
- **前端安全存储**：新增 `apps/web/src/storage.js`（`readStored` / `writeStored`），在隐私模式、沙箱 iframe 或 storage 不可用时静默降级；观战、3D 赛场、叠加层与 Web Coding 页接入。
- **出站重定向加固**：`outbound.open_no_redirect` 拒绝 3xx 响应；Webhook、CLI 请求、MCP 服务与 doctor 探测统一使用，避免通过 SSRF 校验的地址重定向到云元数据或把 Bearer Token 带到其它主机。MCP 与 CLI 对比赛/赛季 ID 和查询参数做百分号编码，CLI 默认导出文件名净化路径分隔符。
- **清理与去重**：新增 `db.open_schema` 并在 `lineups`、`stages`、`venues` 复用；合并 `routes/matches.py` 重复的 idempotency 导入；删除死代码 `_b64e`、`_Ask`、`ASPECTS`、`WORDS`、`SHOT_WIDE`。
- **测试**：新增 `test_deep_audit_261.py`（5 项）与 `apps/web/test/storage.test.mjs`（2 项）；Web Coding 预览测试断言 sandbox CSP。全量门禁通过。未重打 Windows 二进制。

## [2.6.0] — 2026-12-28

### 变更 — 全仓质量审计、共享基础原语与成熟依赖替换

- **成熟库替换手写轮子**：实时选手与评测客户端的有界重试改用 `tenacity`；SSE 解析改用 `httpx-sse`；HTML 标题提取与 DOM 判分改用 BeautifulSoup；显示列宽折行改用 `wcwidth`；密码哈希改用 Argon2id（`argon2-cffi`），v2.5.0 遗留的 `scrypt` 哈希仍可校验一次并在成功登录后自动升级。新增依赖均固定版本并登记到 `NOTICE`。
- **共享内部实现、减少重复**：新增 `model_wire.py` 统一 OpenAI / Anthropic / Gemini 的请求构造与响应解码，并修复 Gemini `thought` 思考分片混入最终正文的问题；新增 `engine/seat_game.py` 收拢六款座位制引擎的座位映射、弃权与终局逻辑；新增 `evaluation/models.py` 消除 `catalog ↔ tasks_v2` 导入环；`_FlagEnv` 复用密码学挑战环境的标记判定；`archive.find_by_source` 成为实时桥与导入路径共用的按来源查重实现；`GET /me` 移到 `routes/auth_routes.py`；删除死代码与未接线的云存储空壳（`storage.py` 现在只做本地/共享卷原子写并如实文档化）。
- **前端与工具链**：`npm run check` 改为递归检查 `apps/web/src` 下全部 `.js` 文件；版本与注释同步到 2.6.0。
- **测试与文档**：新增 `test_audit_v260.py`（7 项），覆盖旧哈希升级、三种模型协议、DOM 标题解析、`wcwidth` 组合字符、`find_by_source` 委托与共享弃权行为；同步更新中英架构文档、项目基线、路线图、状态页与更新日志。全量门禁通过。未重打 Windows 二进制；安装包仍未签名。

## [2.5.0] — 2026-12-28

### 新增 — 本地账号：注册/登录，访客只读

- **新增 `MELEE_AUTH=account` 模式**：支持用户名、邮箱、密码的本地账号。本版按需求暂不发送邮箱验证码：邮箱格式正确且未被占用即可注册。密码以每用户独立盐值的 `scrypt` 哈希保存；会话是 256 位随机 token，数据库只存其 SHA-256 摘要，通过 `HttpOnly`、`SameSite=Lax` cookie 下发（HTTPS 部署打开 `MELEE_COOKIE_SECURE=on`，默认 30 天有效）。
- **账号 API**：`POST /auth/register`（201，注册即登录）、`POST /auth/login`（用户名或邮箱均可，大小写不敏感）、`POST /auth/logout`；`GET /me` 新增 `auth`、`authenticated` 与登录用户的 `email`。登录/注册限流 12 次/分钟，account 模式的写请求会校验 `Origin` 防跨站。
- **访客只读权限模型**：新增只有 `read` 权限的 `anonymous` 角色，未登录可浏览首页赛事库、观战/回放与 3D 赛场、赛季、战报、Web Coding 预览和评测榜；写操作与运维接口（建场、赛季、评测 BYOK、教练、渲染、导播、任务/调度/webhook、诊断、ops）返回 `401 请先登录`。注册账号获得 `user` 角色，拥有站内完整使用权限。
- **网页端**：新增 `login.html`（登录/注册双标签、双语、移动端适配），顶栏账号菜单（登录 / 用户名 + 退出登录），访客的无权限按钮禁用并提示「登录后使用」，会话过期自动跳转 `login.html?next=…`，导播/后台等运维页对访客自动引导登录；token/off 模式保持原有界面。
- **测试**：新增 `test_accounts.py`（7 项）覆盖密码哈希、重复/格式校验、会话撤销与过期、访客只读与写拒绝、注册/登录/登出 cookie 流程、CSRF 同源校验、静态 API token 兼容与前端契约；`login.html` 纳入无障碍巡检页面。2.4.0 既有测试保持通过。

## [2.4.0] — 2026-12-28

### 新增 — 评测榜重复运行统计、波动区间与均值分排序

- **评测工作台重复运行**：计划区支持 1 / 2 / 3 轮重复（默认 1 轮）。重复运行在同一组赛道上使用连续种子（显式种子按 32 位上限校验；未填种子时自动生成随机基种子），依次排队；界面显示最后一轮并提示批次进度，批次全部完成后刷新榜单。计划提示与双语文案说明重复运行同时采样模型输出与题面种子差异。
- **榜单统计（后端）**：对每条公开且已完成的 `eval-v2` 评测，按模型/赛道聚合全部尝试：`attempts`、`bestScore`（仍为榜单主分 `score`）、`meanScore`、样本标准差 `stddev`（仅 1 轮时为 `null`）、双侧 95% Student-t 置信区间 `[ci95Low, ci95High]`（自由度 1–30 查 t 临界值表，30 以上用正态 1.96，截断到 0–100）以及任务级通过率 `passRate`。入口级新增 `meanOverallScore`、`avgTrackStddev`、`repeatedTracks`、`totalAttempts`；`runs` 改为统计该模型全部公开已完成评测数。新增第六种排序 `mean`（按赛道均值排序；`overall` 仍按最佳成绩排序），非法值仍返回 HTTP 400。
- **榜单稳定性呈现（前端）**：新增「均值分（重复运行）」排序；入口显示「重复 N 赛道」标签与「均值」行；同一赛道有多次尝试时，能力条绘制 95% 置信区间带与均值刻度（悬停显示最佳/均值/σ/95% CI/通过率/轮数），并显示稳定性摘要与平均全能分标签；对比表扩展到 16 行指标，新增平均全能分、重复赛道与成绩波动（σ，越低越好）；全部文案双语化，320/390px 移动端无横向溢出。
- **验证**：评测测试增至 20 项（新增 `test_leaderboard_repeat_stats_confidence_interval_and_mean_sort`，覆盖尝试聚合、私有评测排除、样本 σ、t 置信区间、通过率、`runs`、赛道筛选上下文与 overall/mean 排序反转）；本地假模型 Playwright 流程实测排队 2 轮（种子 777/778）、种子越界拦截、两轮完成、重复标签、均值刻度与 `sort=mean`；全部 35 个 `arena3d` 场景以中画质复检（35/35 正常渲染、零页面/控制台错误），观战教练/分享/剧场模式与评测 BYOK 工作台流程同步复测。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [2.3.0] — 2026-12-28

### 新增 — 评测榜探索工具、3D 天空/PBR 材质与桌面物理反馈

- **评测榜探索**：第三个标签页「赛道题库」列出 8 个赛道指南与 31 道公开题干（类别、作答格式、单轮/多轮工具、分值）。榜单新增模型/提供方/模型 ID 搜索、服务端排序（`overall`、`coverage`、`cost`、`latency`、`name`；`GET /eval/leaderboard?sort=` 校验未知值返回 400）、可复制深链（`track`、`sort`、`model`），以及最多 3 个模型的对比托架：多序列 Canvas 雷达图 + 指标对比表（全能分、覆盖赛道、最低成本、最快单题、赛道胜出、8 赛道，每行最优格高亮，移动端带左右滑动提示）。
- **3D 赛场天空与 PBR 材质**：`apps/web/assets/arena/` 新增 10 张生成式贴图——2:1 的 2048×1024 天空全景，以及深祖母绿毛毡、深胡桃木、象牙大理石的 1024² 颜色/法线/粗糙度套图（共 22 张、约 2.68 MB）。中/高画质把等距柱状天空作为虚化背景并生成 PMREM 环境反射、缓慢旋转；低画质或 `?textures=off` 保持程序化回退。通用桌台、国际象棋棋盘、代号网格、政变 Coup 桌面木环与选手舱软垫均接入新材质，首页与观战迷你 3D 舞台同步接入。
- **桌面物理反馈**：新增纯函数模块 `arena3d-physics.js`（弹簧、落桌回弹、冲击波）并配 Node 测试。棋子与筹码落桌回弹、移动和镜头预设使用欠阻尼弹簧、落位触发青蓝冲击波纹（专属桌台状态更新为金色），物理按 ≤33 ms 子步进，低帧率软件 WebGL 下也能实时落稳；`window.__arena3dDebug.physics` 暴露 `bouncers`、`shockwaves`、`cameraSpring` 与 `backdrop`。
- **交互修复**：Web Coding 聚焦单页在已有提交或再次点击聚焦按钮时不再整页空白（始终选中有效选手，聚焦态再点返回网格）；导播页消费 `GET /director/{id}` 新增的 `status: live | ended`，比赛结束后禁用切镜并显示中英文只读提示，不再触发 400 控制台报错；Embed SDK 在 `ready` 之前把控制消息放入队列并在就绪后逐条重放（修复双重 shift 丢消息），观战 player 新增非切换语义的 `play()` / `pausePlayback()`，`setLang` 同步 `<html lang>`。
- **测试与验证**：评测测试增至 19 个（新增排序模式顺序与非法排序 API 测试），贴图契约更新为 22 张并补充天空/PMREM/毛毡/木纹/大理石/物理静态断言，新增 `arena3d-physics.test.mjs`（4 项）与 `player.test.mjs`（2 项）；Playwright 覆盖评测榜桌面与 320–390px 移动端、对比雷达/表格、搜索/排序/分享/题库、高低画质 3D、物理落稳，以及全站交互巡检（首页筛选/空态、观战 3D 视窗/回放、赛季弹窗、导播直播切镜与结束锁定、后台、场馆、Web Coding 聚焦/弹窗、嵌入演示）。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [2.2.1] — 2026-12-28

### 修复 — `eval-v2` 榜单与工作台细节打磨

- **第 8 赛道全链路可见**：`TRACK_ORDER`、成绩条（改为 `grid-auto-flow: column`）、能力条、Canvas 雷达与中英短标签全部包含 `code` / 代码推理；清理过时的七赛道文案和字面量 `eval.trackShort.code` 键名。
- **评测记录与状态体验**：启动时自动拉取最近一次已完成评测的完整详情，不再只渲染摘要壳；轮询在快照签名不变时跳过 DOM 重建，保留展开的结果面板和键盘焦点；`selectRun` 失败会恢复上一选中项；seed 校验补充 2147483647 上限；失败任务的 pending 行显示明确的「未执行」状态而非「等待中」；从隐藏标签切回榜单时重绘雷达；角色提示移出 `tablist` 并补齐本地化 ARIA 标签。
- **角色与归属权限**：run 详情/列表/创建/发布响应增加 `owned`；admin 查看他人私有 run 时不再显示点击必失败的发布按钮；director/coach 等有写权限角色显示可写提示而非只读警告；viewer 的模型表单、赛道选择、seed、提交榜单复选框在桌面与移动端均禁用，移动端只读提示可见。
- **旧题集保护**：`POST /eval/runs/{id}/publish` 拒绝非当前题集（`eval-v1`）的评测并返回明确 400 文案；工作台给旧题集 run 加标签并隐藏发布按钮。
- **评分加固**：`web_html_spec` 在必备结构门禁或禁用模式失败时直接返回 0 分（门禁失败的页面不能再保留高分部分分），并补齐声明的全部禁用项校验（`alert/confirm/prompt`、`fetch`、XHR、WebSocket、外链图片/iframe/音视频、CSS `url(http…)`）；`json_close` 正确统计多余键与嵌套列表叶节点，部分分保持 0–1 且多余键不能拿满分。
- **环境与 runner 加固**：`ConfigIncidentEnv` 按解析后的 JSON 对比 staging 与 prod、拒绝未定义的额外 prod 字段并区分「已修复/保持不变」检查；WebChain 根页面不再直接提示请求头链路；runner 捕获单题与环境验证的意外异常，评测仍能收尾并记录明确错误。
- **测试**：`test_evaluation.py` / `test_evaluation_edges.py` 扩展到 18 项覆盖以上修复；实测桌面/移动端、中英文、viewer/admin 角色，以及本地 OpenAI 兼容假模型上的 BYOK → 快速 8 题 → 发布完整 UI 流程。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [2.2.0] — 2026-12-28

### 新增 — 高难题集 `eval-v2` + 多轮工具运行时

- **8 个确定性赛道、31 道难题（`eval-v2`，快速档 8 题 = 每赛道 1 道代表题）**：参考 2026 年开源高难基准（HLE、FrontierMath、Terminal-Bench、SWE-bench Pro、Cybench/CTF、tau-bench、OSWorld/WebArena 等）思路，全部题目显著难于 `eval-v1`，仍保持确定性、无 LLM 裁判。
  - **cyber（5 题）**：3 个多轮工具环境——RSA 共享素数恢复（`math.gcd/modinv/modpow` + `code.int_to_text`）、5 步 Web 鉴权链 HTTP 模拟器（`/` → `robots.txt` → `backup/config.json` → 带 `X-Debug` 的 `/api/v2/profile` → 带 `X-Debug` + `X-User: admin` 的 `/api/v2/notes/{id}`）、OTP 密钥复用；另加自定义栈 VM 逆向追踪与多时区 Base64 取证时间线（含诱饵会话与重复事件）。
  - **code（4 题，新赛道）**：CPython 3.12 闭包/生成器/类属性可变默认值精确 stdout、Node 20 事件循环微任务顺序、带缺陷 LIS 追踪（整数）、`lru_cache` 类型键陷阱（CPython 3.12 fasttype 行为）。
  - **web（3 题）**：更复杂的单文件应用（带撤销/对话框/拖拽的离线看板、原生 Canvas/SVG + CSV 粘贴的预算仪表盘、键盘可用的周计划器）。新增 `web_html_spec` 验证器：四维 `score_submission` **加上**必备结构 regex 门禁（landmark、localStorage、aria-live、addEventListener、@media、题目指定元素）、外部资源禁用模式；≥32/40 通过（周计划器 ≥34/40）且四维均 ≥7；分数 = 总分/40。
  - **sql（4 题）**：含整单/部分退款口径的次月留存、带同一时刻先入后出规则的 FIFO 缺货率（窗口函数）、按类别整单退款中位数（多笔退款聚合）、带退货与最低销量过滤的区域净营收 Top 2；一条只读 SQLite 查询与可信结果集比对。
  - **data（4 题）**：脏数据漏斗（event_id 去重、bot/QA 过滤、UTC+8 窗口）、多币种 2026-10 营收（half-up 汇率与退款截止）、工单 SLA 清洗（重复保留最早、未回复算违约、中位数）、A/B 污染剔除 + 7 天转化窗口 + 提升；`json_close` 数值容差 + 分字段部分分。
  - **agent（3 题，交互状态机）**：4 人 90 分钟会议排期（工作时段/午休/周五禁排/Chen 15:00 截止/最早可行时段）+ 通知邮件（按已创建事件与已发邮件验证）、生产支付 worker 配置事故修复（读部署清单/runbook，只改生产字段、staging 保持不动、解释根因）、只读 SQL 审计并把 5 项精确指标写入 `reports/audit.json`。
  - **math（4 题）**：吸收马尔可夫链命中概率（`fraction` 精确线性方程）、受限三进制字符串计数 DP（`integer`，n=24、恰好 9 个 2、禁 012/210）、i≤20000 的 gcd(i², K) 求和、抽球游戏最优停时（精确有理数 DP，`fraction`）。
  - **office（4 题）**：多币种预算上限 + 共享池优先级分配、银行/总账对账（重复检测与 ±2 天匹配）、中文合同抽取（大写金额转分、日期、通知期、适用法律）、带退货/去重/half-up 的销售透视表。
- **多轮 runner（`mode="interactive"`，`max_turns` 8–16）**：模型每轮输出一个 JSON 工具对象；`services/match/evaluation/environments.py` 的确定性环境把观察结果作为 user 消息返回，只改内存状态；`final` 结束本题，验证检查最终环境状态。不执行模型写的代码、不访问网络或真实文件系统。token/耗时/费用按轮累加；达到最大轮数未 final 会给出明确失败详情。
- **新增确定性验证器**：`text_exact`、`integer`、`fraction`、`json_close`、`web_html_spec`（保留 `flag`、`sql` 等）；`sandbox.run_readonly_sql_table` 返回列名 + 行，供 SQL 审计 Agent 工具使用。
- **榜单按题集隔离**：公开榜单只过滤 `suite_version = eval-v2` 并返回 `suiteVersion`；全能分按 8 个赛道平均（未测按 0）。旧 `eval-v1` 成绩不会混入（store 仍可显式按旧题集查询）。快速档改为每赛道 1 题共 8 题；前端/i18n 文案同步为 8 赛道与 8 题快速档。

### 变更

- `services/match/evaluation/catalog.py` 更新为 8 赛道与 `eval-v2`；`tasks_v2.py` 按 seed 确定性生成 31 题，动态 flag/RSA/OTP/日历忙碌时间随 seed 变化。
- `routes/eval.py` 返回 `quickTasks=8`、每赛道 `quickCount=1`。
- `services/match/tests/test_evaluation.py` 与 `test_evaluation_edges.py` 重写扩充：17 个测试函数覆盖题集/选题、全部验证器正误、6 个交互环境标准流程与错误/作弊路径、多轮 runner 恢复/最大轮数/token 累加、脚本化交互模型的端到端 API 流程、按题集隔离的榜单与前端静态契约。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [2.1.0] — 2026-12-27

### 新增 — 多赛道模型评测榜 + BYOK 工作台

- **7 个确定性赛道、24 道题（`eval-v1`，快速档 14 题）**：网络安全 CTF（6 道离线只读题：凯撒、单字节 XOR、分段 Base64 前端源码、JS 逆向、十六进制取证、反转+Base64，flag 按本次运行 seed 生成）、Web Coding（3 道单文件 HTML，按设计/交互/可访问性/切题度四维评分，按分数给部分分，≥24/40 通过）、数据分析 SQL（3 道单语句查询）、数据分析（3 道 CSV/JSON 数值题）、Agent 工具调用（3 道工具名+参数 JSON）、数学与逻辑（3 道精确/数值题）、办公文档（3 道预算 CSV、电子表格公式、行动项提取）。不使用 LLM 裁判。
- **只读 SQL 沙箱**：全新内存 SQLite、`PRAGMA query_only=ON`、默认拒绝 authorizer（只允许 `SELECT`/`READ`/`FUNCTION`/`RECURSIVE`）、单语句与行数/VM 步数上限。CTF 题面只读文本；服务端不执行模型生成的代码或 HTML。
- **加密 BYOK 模型登记**：`POST/GET/DELETE /eval/models` 与 `POST /eval/models/{id}/test` 小探活。API Key 用 `MELEE_SECRET_KEY` 做 Fernet 加密，只回短指纹，错误与结果脱敏，不进队列 payload。登记时与每次调用前都重新执行出站 SSRF 策略（云元数据永远拒绝；私网需 `MELEE_ALLOW_PRIVATE_ENDPOINTS=1`）。支持 OpenAI 兼容、Anthropic、Gemini 协议。
- **平台执行与持久队列**：`POST /eval/runs` 在服务端保存公开题面与隐藏验证器快照并投入新的 `run-eval` worker 任务（默认 `MELEE_WORKER_KINDS` 已更新）；worker 内才解密 Key、确定性验证、逐题更新进度（重试幂等）、记录 token/费用/耗时，并保存最多 3 万字符输出。`GET /eval/runs/{id}` 返回实时进度与逐题检查；`POST /eval/runs/{id}/publish` 发布已完成评测。`write_eval` 授予 admin/director/coach，viewer 只读；模型与私有用例按 owner 隔离。
- **公开榜单**：`GET /eval/leaderboard?track=` 只聚合平台实际执行且已完成公开的评测；每个模型每个赛道取最佳成绩；全能分 = 7 个赛道最佳成绩均值，未测赛道按 0 计；展示覆盖率、尝试次数、耗时与可选费用；不暴露 owner 名称与 base URL。
- **前端（`eval.html` / `eval.css` / `src/eval.js`）**：默认亮色编辑版，4 指标 Hero，榜单页含赛道筛选、7 段成绩条与 Canvas 能力雷达（HiDPI、缩放/主题切换重绘），评测工作台含模型登记/测试、赛道选择、快速/完整题量统计、实时轮询进度、可展开逐题题面/输出/验证面板、发布按钮与运行历史；中英双语、键盘可操作、skip-link、减弱动效、390px 移动端无横向溢出。共享与静态导航加入 **评测榜**；无障碍门禁覆盖 9 页。
- **文档与测试**：`docs/EVALUATION.md` / `docs/zh-CN/EVALUATION.md`；`services/match/tests/test_evaluation.py` 覆盖题集/选题、各验证器正误、SQL 沙箱拒绝、协议请求格式、Key 加密落盘、SSRF 拒绝、本地 OpenAI 兼容假模型端到端 API 流程、令牌角色/owner 隔离、榜单聚合、前端静态契约。

### 变更

- `scripts/check_a11y.py` 新增 `eval.html`（9 页）。
- `apps/web/src/api.js` 将 FastAPI 校验数组错误拍平为可读文案。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [2.0.0] — 2026-12-27

### 新增 — 路线图 1.20–2.0 全部交付

- **1.20 发布可信**：`.github/workflows/windows-release.yml` 在 `windows-latest` 构建便携包与安装器、探测 `/health` 与 `/games`、生成并验证 `SHA256SUMS.txt`、上传 Release 资产；`scripts/release_checksums.py`；中英文 `RELEASE.md`（签名与回滚演练）。受信任证书签发前仍明确标注未签名。
- **1.21 赛场性能与移动端 3D**：单指环绕 / 双指捏合平移、`touch-action:none`、触控命中区域 ≥44px；`pagehide`/`beforeunload` 释放循环、控制器、几何体/材质/精灵缓存与渲染器；舞台包加载与机位过滤。
- **1.22 回放传播**：`watch.html?match=…&event=N` 精确事件深链 + “复制此刻链接”；`vertical` 1080×1920 H.264 竖屏短片模板（底部字幕安全区）；`embed-sdk.js` v1（`play/pause/seek/setLang`、`ready/event/ended`、来源白名单与版本协商）与 `embed-demo.html`。
- **1.23 选手自检与洞察**：`/matches/{id}/insights`（回合、p50/p95 延迟、输入/输出 token、费用或 n/a、弃权）、`/matches/{id}/diagnostic` JSON/zip 脱敏包、`melee doctor` 环境变量/SSRF/JSON/真实探活、`melee diagnose`、`melee report`、`melee verify-report`。
- **1.24 赛事编排**：赛季 `format` 支持 `round_robin|knockout|swiss`（8 人淘汰赛 7 场并自动晋级、轮空、3 轮瑞士轮不重复交手）；每赛季 `concurrentLimit` 1–8 并发池；到期队列按优先级/FIFO 排序与 `/scheduler` 队列状态；版本化阵容 CRUD 与比赛不可变快照（`/matches/{id}/lineup`）。
- **1.25 可靠性与规模**：共享媒体根目录（`MELEE_SHARED_MEDIA_DIR`）适配层原子写与可选 S3 钩子、`melee media-gc` 干跑/清理、`scripts/restore_drill.py`、Prometheus 告警规则 + Grafana 看板 + 告警手册、`scripts/load_baseline.py` 8 场/32 SSE 可复现压测基线。
- **1.26 跨内核与无障碍**：CI 安装并强制运行 Chromium/Firefox/WebKit（`MELEE_REQUIRE_ALL_BROWSERS=1`）、`scripts/visual_regression.py` 视觉回归与基线、`scripts/check_a11y.py` 键盘/地标/减弱动效检查、`scripts/check_web_budget.py` 前端 gzip 预算。
- **2.0 赛事平台**：`admin/director/coach/viewer` 四种角色令牌权限矩阵、`/me`、403 JSON 与前端 `data-perm` 禁用提示；JSON 舞台包校验、`/stages`、arena 颜色钩子与未知舞台安全回退；场地/桌位总览 API 与 `venues.html`；SHA256 可校验报告包（`/matches/{id}/report` JSON/HTML）与校验器。

### 新增 — Web Coding Arena 同题异构大赛（旗舰）

- 原生 `web-coding` 赛制（2–4 人）：同一道题（三题题库按 seed 选择）、各模型提交单文件自包含 HTML；按设计 / 交互 / 可访问性 / 切题度四维确定性评分（各 0–10，总分 40，评级 S/A/B/C）。
- 沙箱预览端点 `/matches/{id}/preview/{player}`（独立 CSP：禁止外网与同源读取，仅允许内联 CSS/JS）+ `sandbox="allow-scripts"` iframe；服务端从不执行提交内容；事件日志可完整重放。
- 观赛面：2D 并排实时预览、`arena3d.html` 的 `webcoding` 3D 演播台（题目全息板、选手工作台与屏幕、当前/胜者光环）、独立亮色编辑版 `webcoding.html`（题目卡、并排沙箱预览、评分条、单项奖、冠军彩带、放大弹窗、3D 演播厅入口、新开一轮）。
- 注册赛制增至 35 个（含 TextArena），benchmark 目录把 Web Coding Arena 标为 live。

### 验证

- 新增 Web Coding Arena 与 v2 平台测试套件，覆盖 1.20–2.0 的每条退出标准；全量门禁结果见 PROJECT-BASELINE 的 2.0.0 行。
- 本环境未重打 Windows 二进制；证书签发前安装包仍未签名。

## [1.19.4] — 2026-12-27

### 新增

- **Coup 3D 对局桌不再是空绿布：桌面牌具补齐到有真实牌局感。**
  - 每位选手的身份牌放大到 0.70 × 0.98，并向桌心收近（towardX × 2.42）；暗牌使用生成的 Canvas 牌背（深蓝底 + 金/青菱格与菱形徽记），翻开牌使用按角色着色的牌面纹样；文字标签同步放大。暗牌仍然只用牌背，不泄露角色。
  - 中央牌库放大为 5 层带牌背纹样的叠牌（0.74 × 1.02），配金色牌库环与更大的剩余张数标签（7）；旁边增加 3 张弃牌堆。金币改为更大的真实 3D 圆柱（半径 0.125），每位选手最多两摞、最多 5 枚，摆在各自牌面旁边的台呢上。
  - 牌库上方新增 9 张悬浮全息牌环（半透明青蓝牌面 + 白色几何线稿 + 金色轨道环，单次 InstancedMesh 只占 1 个 draw call）；在主渲染循环里通过收集到的 `specialSpinners` 以 0.24 rad/s 缓慢旋转并上下浮动 ±0.05，不新增独立 rAF，重建桌面时自动释放。
  - `test_halo_arena.py` 新增牌背 / 角色牌面 / 全息牌 / 旋转器接线契约，并保留暗牌不泄露角色的信息边界断言。
- 重新实跑一轮 4 人 Coup 直播（seed 33：33 步、211 条事件、丙获胜），重新抓取直播中、质疑/交锋、俯视、终局与高画质胜者近景，桌面端零页面报错；俯视截图能清楚看到牌背、已翻开身份牌、金币、牌库和悬浮全息牌。

### 变更

- Coup 终局场景统计：draw calls 148 → 155、三角面 41,658 → 43,070、GPU 纹理对象 high 34 → 42 / medium 29 → 37；low 为 153 calls / 42,782 三角面 / 29 纹理（不应用高清照片贴图）。高清贴图包仍为 1.62 MB。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [1.19.3] — 2026-12-27

### 变更

- **看完一轮真实 Coup 直播回放后，对环穹擂台材质与观感做了一轮打磨。**
  - 重新烘焙 12 张高清贴图，体积从 2.07 MB 降到 1.62 MB（尺寸不变）：黑曜石地面/环台降饱和、压暗、降低矿脉对比（更柔的法线、0.40–0.52 粗糙度、更低金属度），从“亮大理石 + 金色光斑”收回深色抛光石材；蚀刻玻璃围栏改为与 24 根立柱对齐的 24 片清透玻璃分格（细上下框线 + 极淡霜纹，叠加层透明度 0.24→0.17），不再是密集竖纹墙。
  - 选手舱材质向黑曜石/黄铜雕塑感收拢：底座/上层/坐垫更深、队伍色自发光减弱、当前/响应/胜者光环更细更克制；身份石碑玻璃变暗、渐变与蚀刻底纹透明度降低，金币/状态文字改为白/金色提升可读性；对局台底盘/桌沿收柔、胜者金环脉冲减弱。
  - `glassEtch` 沿围栏圆周改为 24× 重复（原 16×），分格竖框与 24 根立柱对齐；`test_halo_textures.py` 同步更新，贴图尺寸与 2.5 MB 预算测试保持通过。
  - 重新实跑一轮 4 人 Coup 直播（seed 33：33 步、211 条事件、丙获胜），抓取直播中、质疑/交锋、终局与高画质胜者近景，桌面端零页面报错。性能结构与 1.19.2 相同（draw calls 148/146、三角面 41,658/41,370、纹理对象 high/medium/low 34/29/21）；贴图包 1.62 MB。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [1.19.2] — 2026-12-27

### 新增

- **环穹擂台高清质感贴图包——四类材质、12 张生成式高清图烘焙出色彩 / 法线 / 粗糙度 / 静态 AO。**
  - 新增 `apps/web/src/arena3d-textures.js`，加载 `apps/web/assets/arena/*.jpg`（12 张，共 2.07 MB）：拉丝黄铜（色彩 / 法线 / 粗糙度）、黑曜石地面与环台（色彩 / 法线 / 粗糙度 / 静态 AO）、蚀刻玻璃围栏（蚀刻色图 / 法线 / 粗糙度，沿围栏圆周 16× 重复）与全息身份石碑面板蚀刻 / 法线。
  - 静态 AO 贴图由擂台永久几何烘焙（中央桌台接触阴影、黄铜/玻璃内环切缝、台阶边缘、24 根围栏立柱、外缘收边）；法线与粗糙度由 1536 px 生成式材质源图推导。全部贴图同源加载，落在 CSP `img-src 'self' data:` 内。
  - 画质分档：**high** 应用全部 12 张贴图；**medium** 应用基础色 + 粗糙度 + 静态 AO + 玻璃/面板蚀刻（7 张，跳过法线）；**low** 保持程序化材质、零额外贴图采样。切换画质会重建外壳与选手舱，贴图标记 `userData.shared`，场景重建不会误释放共享贴图。
  - 身份石碑动态 Canvas 在高画质升到 512×768，并把按队伍色染色的面板蚀刻直接合进同一张 Canvas（不新增透明平面；队伍色、当前/胜者发光与名字精灵仍由动态层控制）；玻璃围栏增加叠加蚀刻层；地面、环台、选手舱底座/上层/黄铜环与围栏立柱按档位挂接 PBR 贴图。
  - 调试 / 对比入口：`?textures=0|off|false` 关闭贴图包用于 A/B 测量；`window.__arena3dDebug.textures` 返回当前档位、已加载 / 已应用 / 预期贴图键与加载毫秒数。
- 测试：`services/match/tests/test_halo_textures.py` 4 条契约，覆盖贴图尺寸与 2.5 MB 预算、manifest / 画质档 / PBR 接线与无写死颜色、外壳 / 选手舱 / 生命周期接入、同源静态服务与 CSP；`test_halo_arena.py` 同步更新外壳签名断言。

### 变更

- 无头 Chromium / SwiftShader、1440×900、Coup 终局场景交叉 A/B（2 轮中位数）：draw calls 146 → 148（+2）、三角面 41,370 → 41,658（+288，+0.7%）、GPU 纹理对象 high 23 → 34（+11）、medium 23 → 29（+6）、low 21 → 21；12 张贴图合计 2,068,142 字节，本机贴图加载 101–208 ms。软件渲染帧率：high 0.47 → 0.33、medium 1.61 → 0.94；low 使用完全相同的程序化管线，2.08 与 1.73 的差异属于测量噪声。high/medium 的 PBR 采样会拉低软件渲染帧率，low 继续作为零额外采样的性能档。
- Chromium 实测覆盖 Coup 直播/终局/近景、国际象棋、二十问与移动端 Coup/国际象棋/井字棋：零页面报错、零横向溢出；运行时 medium → high → low → medium 切档，应用贴图数正确同步为 12 / 0 / 7。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [1.19.1] — 2026-12-26

### 新增

- **按已确认概念图重建「环穹擂台 / Halo Arena」3D 赛场。**
  - 新增环境层 `apps/web/src/arena3d-arena.js`：直径 24.8 的悬浮台阶玻璃擂台、16 段实例化黄铜转播环与底部发光条、四根悬吊索、实例化玻璃围栏立柱与 96 段青色遥测灯、黄铜/青色同心嵌线、深空星尘与浮金微尘、体积光柱、环下与台底柔光、中央思考核心、当前座位高亮弧、胜者整圈金环、二次贝塞尔思考光束与流动光点，以及 Coup 质疑/阻挡时的全息盾与交锋能量线。
  - 新增雕塑感选手舱 `createArenaPod`（`arena3d-models.js`）：黑曜石双层底座、黄铜环边、队伍色内环、带缓存的全息身份石碑（渐变、扫描线、身份条）、发光心智球；Coup 与全部通用棋盘共用。Coup 选手舱退到半径 5.95 的外圈；中央对局桌新增黄铜/青色嵌线、八条放射刻度、实例化金币堆（每人最多 4 枚），阶段标题上移。Coup 座位颜色按 HUD 选手顺序映射，修复 seed 轮转后座位色与名单不一致。
  - 交互与镜头：点击任意 3D 选手舱或左侧选手行，镜头反打拉近到该选手身份石碑与心智球（镜头补间移入渲染循环，拖拽/滚轮立即取消，再点一次或 Esc 返回广播位）；顶视机位抬到转播环上方；当前座位的高亮弧、追光柱与思考流跟随行动者，终局点亮整圈金环；画布改为透明叠 CSS 深空渐变；新增 `--a3-brass` / `--a3-brass-hi` 令牌；中英文操作提示补充“点击座位聚焦”。
  - 性能护栏：转播环分段/发光条/围栏立柱/遥测灯/金币均实例化，石碑与文字纹理缓存复用，保留像素比封顶、按需阴影与后台标签页暂停。
- 测试：`services/match/tests/test_halo_arena.py` 新增 5 条契约测试；Chromium 实测覆盖 Coup 直播/交锋/近景/顶视/侧视、国际象棋、二十问、移动端 Coup 与井字棋，全部零控制台报错。

### 变更

- 镜头最远距离 32 → 72，广播/顶视/侧视机位按更大的环穹擂台重新适配；座位聚焦真正驱动镜头（`presetPose('close')`）。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [1.19.0] — 2026-12-26

### 新增

- **非棋类专场：政变 Coup（`coup`）——3–6 人隐藏身份吹牛桌游，注册表增至 34 个 live 赛制。**
  - 原生确定性引擎 `services/match/engine/coup.py`：15 张牌（公爵 / 刺客 / 队长 / 大使 / 伯爵夫人各 3 张），每人 2 金币 + 2 张暗置身份牌，座位顺序由 seed 轮转；动作 `[income] [foreign_aid] [tax] [exchange] [coup 座位] [assassinate 座位] [steal 座位]`，响应 `[pass] [challenge]`，阻挡 `[block ROLE]`，失牌 `[reveal 索引]`，换牌 `[keep ROLE ...]`；征税 +3、政变 −7、刺杀 −3、抢劫至多 2；金币 ≥10 强制政变；最后仍有暗牌的玩家获胜；400 手后按暗牌数与金币兜底判定。
  - 隐藏信息边界：`public_state().gameState.hands` 中未翻开牌 `role: null`（仅终局摊牌揭示）；`observe()` 只给本人真实手牌；`thought_visibility` 保持思考私有。
  - 默认 `CoupAgent` 确定性脚本选手（3/4/6 人、多 seed 零非法完赛）、提示词协议段、双语标签、主题色 `--game-34` / 图标 `♛`、演示名单与验收检查（34 个赛制）。
- **专属 Coup 3D 圆桌与二维观战桌面**：圆桌、牌库叠牌与剩余张数、每位选手金币、翻开身份牌按角色着色、座位底座与当前行动/响应者高亮、阶段标题（声称 / 质疑 / 阻挡 / 失牌 / 换牌 / 结束）与终局摊牌；暗牌只保留牌背与单个问号避免标签堆叠；390×844 六人桌二维视图无横向溢出。
- 测试：`services/match/tests/test_coup.py` 20 条引擎/选手/隐藏信息/淘汰/弃权/阶段窗口/弃牌洗回测试；`apps/web/test/arena3d-scenes.test.mjs` 新增 Coup 场景模型测试（前端 54 条）；Chromium 实测覆盖直播与终局的 2D/3D 及六人移动端视图。
- **Matchday Editorial 界面改版——默认日场纸面亮色，夜场转播台深色一键切换。**
  - 亮色优先的主题令牌（暖纸底 `#F2EDE3`、衬线墨色大标题、深绿主色）与午夜转播台暗色主题；重写顶栏、按钮、卡片与编辑版排版；首页、观战页、3D 赛场、赛季、战报、导播与后台全部换装，同时保留原有功能入口与动态 ID。
  - 新增 `apps/web/src/mini-stage.js`：零外部依赖的轻量 Three.js 3D 舞台，首页主视觉与观战页按需切换的 3D 视窗共用。支持拖拽环绕、滚轮 / `+` `-` 缩放、方向键、双击复位；像素比封顶 1.5（粗指针 1.25）；IntersectionObserver 与 `visibilitychange` 离屏/后台暂停；减弱动效静态渲染；WebGL 不可用时降级提示；`dispose()` 清理，并通过 `window.__meleeHero3d.stats()` 暴露指标（默认四人舞台 60 draw calls / 12.9k 三角面）。
  - 3D 赛场 HUD：玻璃选手档案与可点击座位、数字键 `1–5` 切镜头、`h` 沉浸模式、`p` 移动端档案、`f` 全屏、`Esc` 清理；移动端放宽 Coup 镜头适配避免座位裁切；`/scene` 快照状态提前播种桌台，直播开场即显示专用 3D 桌。
- 测试：`services/match/tests/test_editorial_ui.py` 新增 5 条界面契约测试；Chromium UI 审计 49/49；亮/暗对比度 26/26；双语界面巡检 20/0；前端 54/54。

### 修复

- Runner 在 `output.raw` 写入 `thought.delta` 时同步触发 `director.cue`，与 `on_thought` 回调及离线 `apply_director` 对齐，避免原始思考较长时直播与回放镜头序列不一致。
- 终局摊牌时公开状态只为可见牌给出非空 `role`，Coup 视图据此把终局选手手牌正面展示，即使 `revealed` 仍为 false。

### 变更

- `benchmarks.py` 在 Classic tabletop 来源下把 Coup 标为 live（安装 TextArena 时共 34 个 live 赛制）；`scripts/acceptance.py` 校验 34 个赛制；`test_games_parity.py` 对 Coup 使用 `CoupAgent`；`test_benchmark_games_batch4.py` 跟随新总数。
- `scripts/_demo.py`、`scripts/seed_demo.py`、`apps/web/src/i18n.js`、`api.js`、`theme.css` 补齐 Coup 选手名、中英文案与主题令牌。
- 未重打 Windows 二进制；证书签发前安装包仍未签名。

## [1.18.0] — 2026-12-26

### 新增

- **Benchmark 竞技场第四批：Clobber、五子连珠（Five in a Row）与开局国际象棋（Chess Openings），总计 33 个 live 赛制。**
  - **Clobber**（`clobber`）：5 列 × 6 行全盘交错开局（15 枚 X 对 15 枚 O，X 先手）；开局 49 种吃法；每手只能把己方棋子走到上下左右相邻的敌子上吃掉它；没有可吃子的那一方判负。动作 `[r1 c1 r2 c2]`。
  - **五子连珠**（`five-in-a-row`）：10 行 × 9 列（90 格，与 Kaggle Five in a Row 棋盘一致）；X 先手；横、竖、两条对角线连成五枚或更多即胜；棋盘落满判和。动作 `[r c]`。
  - **开局国际象棋**（`chess-openings`）：标准 Chess-v0 规则，开局先按 seed 确定性地走完 20 组热门两 ply 开局之一；开局名称与着法写入 `gameState`，随后轮到白方落子。
- 默认脚本选手新增 Clobber（机动性权衡）与五子连珠（胜/堵/连续子形打分）启发式；三个赛制都补了提示词协议段与双语标签。
- 通用二维观战棋盘改为同时按行数与列数缩放格子，10×9 五子连珠棋盘不再溢出面板。

### 改进

- `benchmarks.py` 将 Clobber、Five in a Row、Chess Openings 标为 live（Kaggle Game Arena 13/19 个条目已 live，全部来源共 56 条 live 条目）；安装 TextArena 时注册表共 33 个赛制。
- `scripts/acceptance.py` 改为校验 33 个赛制；演示 seeding 与选手名单加入新赛制；主题色 `--game-31..33` 与图标补齐。
- 测试：`test_benchmark_games_batch4.py` 14 条引擎/目录测试；一致性测试自动覆盖三个新赛制的解说、导播、战报与渲染。

## [1.17.0] — 2026-12-26

### 新增

- **Benchmark 竞技场第三批：三个纯内置确定性引擎（总计 30 个赛制）。**
  - **点格棋 Dots and Boxes**（`dots-and-boxes`）：4×4 格 / 40 条边；补完 1 或 2 个格子立即得分并继续走下一手；格子多者胜，相同为平局。动作 `[H r c]` / `[V r c]`。
  - **直棋 Nine Men's Morris**（`nine-mens-morris`）：24 个点位、16 条三连线；布子 → 走子 → 飞子，成三吃子只能吃非成三棋子（除非对方所有棋子都在三连里），棋子少于 3 枚或轮到无路可走判负，连续 60 个走子回合无吃子判和。动作 `[place 点位]` / `[move 起点 终点]` / `[capture 点位]`。
  - **Tak**（`tak`）：4×4 棋盘、每人 15 平石 + 1 顶石，对齐 TextArena Tak-v0 参数；堆高与搬运上限均为 4，直线多格分堆，墙阻路，单独一枚顶石可压平墙，己方平石/顶石连通对边形成道路即胜。内置引擎绕过了上游 `set_winner(player_ids=…)` 签名 TypeError 与不完整的移动校验。动作 `[place r c F|W|C]` / `[move r c N|S|E|W 数量…]`。
- **三个赛制都有专属 2D 与 3D 视图**：Three.js 桌台（点格边阵、立体直棋盘、可叠到四层的 Tak 桌台与金色胜利道路）与二维观战桌面（点格棋/直棋为 SVG，Tak 为堆叠格子）；席位颜色跟随真实选手顺序；新增主题色 `--game-28..30` 与中英文案。
- **默认脚本选手策略**：为三个新赛制补启发式走法；`prompting.py` 补协议段、`messages.py` 补赛制名。
- **测试**：`test_benchmark_games_batch3.py` 22 条引擎/目录测试，前端场景模型测试 +3（前端共 53 条），并自动进入解说/镜头/战报/渲染一致性测试。

### 改进

- `services/match/engine/registry.py` 注册三个内置赛制；`benchmarks.py` live 赛制增至 30 个（点格棋、直棋、Tak 从 planned 转为 live）。
- `scripts/acceptance.py` 改为校验 30 个赛制；演示 seeding 与选手名单加入新赛制。

## [1.16.0] — 2026-12-26

### 新增

- **3D 画质档位与高 DPI 超采样。** 3D 界面新增画质选择（自动 / 低 / 中 / 高），按浏览器记忆：高画质在 1x 屏按 2x 超采样、Retina 2.5x（封顶 3x），2048 阴影贴图与 2x 文字纹理超采样；低画质把像素比压到 1.25 以内并关闭阴影。纯决策逻辑拆在 `apps/web/src/arena3d-quality.js`，带单元测试。
- **二维可视化补齐。** 德州扑克、吹牛骰、秘密黑手党、上校博弈新增二维桌面，与 3D 共用同一份 `buildArenaScene` 模型；27 个赛制全部同时具备 3D 与 2D 视图。
- **`GET /events?tail=1&limit=N`** 返回尾部 N 条升序事件，供长对局 3D 加载；已结束的海战棋长局现在能正确显示终局揭盘与剩余舰船数，不再停在第 320 条事件的中盘快照。
- **调试指标** `window.__arena3dDebug`（画质、像素比、阴影、精灵缓存、draw call），用于自动化视觉/性能验收。

### 改进 / 修复

- **渲染性能**：阴影贴图按需刷新而非逐帧重算；标签页隐藏时暂停动画循环；海战棋 10×10 格砖与命中圈改用 InstancedMesh（21 draw calls）；棋盘格砖实例化（国际象棋 184 → 56 draw calls）；3D 文字精灵纹理高画质 2x 超采样并跨场景重建缓存复用。
- **移动端与竖屏**：专属桌台在窄竖屏不再过度后撤；手机 3D 顶栏隐藏 kicker、返回按钮不折行；画质选择随镜头按钮横排滚动。
- **测试**：新增 4 条画质纯函数单测与 1 条 tail 事件 API 测试；前端测试 50/50。

## [1.15.0] — 2026-12-26

### 新增

- **Benchmark 竞技场第二批：四个新的确定性 AI 对抗 benchmark 赛制，总计 27 个可开赛制。** 全部复用现有 TextArena 适配器，补齐精确合法动作枚举与公平性测试：
  - **海战棋**（`battleship`，2 人）— 10×10 标准盘，布舰按比赛 seed 确定性生成，舰队与跟踪板各自私有，260 回合预算，终局摊牌。
  - **圣托里尼**（`santorini`，2 人）— 5×5 高度/工人棋盘，25 个结构化格子，200 回合预算；优先使用上游 `valid_moves` 并附同规则回退枚举。
  - **量子井字棋**（`quantum-tictactoe`，2 人）— 九格幽灵子纠缠、成环固化，40 回合预算；上游“剩不下两个空格”的死局按平局结算。
  - **重复囚徒困境**（`iterated-prisoners-dilemma`，2 人）— 10 轮，每轮 1 次自由沟通 + 同时 `[Cooperate]` / `[Defect]`，收益 3/5/0/1，100 回合预算。
- **四个新专属 3D 场景与配套二维桌面**：海战棋海图、圣托里尼阶梯岛、量子纠缠盘、囚徒困境收益桌。二维观战复用同一份 `buildArenaScene` 模型；3D 文字精灵改为按宽度等比缩小字号，长标题不再被裁切。
- **公平性与确定性修复**：海战棋布舰使用比赛 seed；囚徒困境的待定选择在对手视角、公开历史、`action.proposed`/`action.applied`、解说与 `thought.delta` 中全部隐藏，双方提交后由 `lastRound` 统一揭晓（新增 `public_move_value` 与 `secret_action` 钩子）；量子井字棋无格可放时不再空转到回合上限。
- **目录、i18n 与演示名单**：`GET /benchmarks` 中四项转为 live（总计 27 个 live 赛制）；主题色 `--game-24…27`、双语赛制与场景词条、提示协议、演示名单与验收数量同步。Tak 仍在 planned 中并记录上游 `set_winner(player_ids=…)` 的 TypeError。

## [1.14.0] — 2026-12-26

### 新增

- **Benchmark 竞技场：七个旗舰 AI 对抗 benchmark 赛制可以直接开赛。** 全部复用现有 TextArena 适配器，补齐精确合法动作枚举与隐藏信息测试：
  - **国际象棋**（`chess`，2 人）— 8×8 Unicode 棋盘、FEN、UCI 合法动作，每方 150 回合上限。
  - **德州扑克**（`texas-holdem`，2–4 人）— 10 手锦标赛，只可见自己底牌与已发公共牌，终局摊牌。
  - **秘密黑手党**（`secret-mafia`，6–8 人）— Kaggle 狼人杀代理：夜晚身份行动、白天自由发言、投票、黑手党/村民阵营胜负。
  - **吹牛骰**（`liars-dice`，2–4 人）— 私有骰面、严格递增叫价、开骰。
  - **终极井字棋**（`ultimate-tictactoe`，2 人）— 被指定小棋盘约束，9×9 展平视图。
  - **行动连线**（`lines-of-action`，2 人）— 精确步长枚举，不可越过敌子。
  - **上校博弈**（`colonel-blotto`，2 人）— 9 轮 20 单位分配，分配过程保密。
- **Benchmark 目录与来源。** `GET /benchmarks` 按 Kaggle Game Arena、TextArena、MindGames、经典基准列出 live/planned；`GET /games` 新增 `benchmark` 与 `family`；首页卡片显示来源。详见 `docs/zh-CN/BENCHMARK-ARENA.md`。
- **四个新专属 3D 场景**：德州扑克（绒面牌桌、公共牌位、底池、筹码/下注/弃牌标签）、吹牛骰（骰盅、骰子、叫价盘）、秘密黑手党（月夜圆桌、终局身份揭示与胜方阵营）、上校博弈（A/B/C 指挥柱、轮次与比分）。国际象棋、终极井字棋、行动连线走 3D 网格棋盘。
- **自由发言回合通道**：秘密黑手党白天讨论可接收自然语言句子（新增 `freeText` 观察字段与 LLM 提示词分支）；脚本选手会发一句本地化短发言，默认对局仍能打完。
- **按赛制配置回合预算**：`TextArenaGame.max_turns` 接入 `Runner`（国际象棋 360、行动连线 360、扑克 400、黑手党 300、吹牛骰 300、上校博弈 100）。

### 修复

- **国际象棋合法动作曾经过期。** `Chess-v0` 走子后不更新 `game_state["valid_moves"]`；枚举器改读 `board.legal_moves`。状态比对改用规范指纹（棋盘转 FEN），非法动作仍能被识别。
- **封堵隐藏信息泄露**：扑克（`player_hands`、`community_cards`）、吹牛骰（`dice_rolls`）、秘密黑手党（`player_roles`、`votes`、`pending_elimination`）、上校博弈（`fields`、`player_states`）。公开状态保证可 JSON 序列化（set、enum、tuple、`defaultdict` 归一化，棋盘对象转网格/FEN）。
- **多人胜负与阵营文案。** 扑克/吹牛骰的梯度奖励取最高名次；秘密黑手党团队奖励映射为 `mafia`/`village`；前后端补 `team.mafia` / `team.village` 文案。
- **通用测试按赛制人数区间取选手**，不再假设两人；演示名单、验收数量（23 个赛制）与主题色板（game-17…23）同步更新。

### 测试

- 新增 `test_benchmark_games.py`：注册与来源、默认选手零非法完赛、公开状态 JSON 安全、隐藏键断言、象棋网格/FEN、终极井字棋强制小棋盘、行动连线步长拒绝、扑克摊牌、吹牛骰开骰枚举、上校博弈分配保密、黑手党身份隔离/自由发言、LLM 自由发言提示词、目录 live/planned 不变量。
- `arena3d-scenes.test.mjs` 覆盖四个新场景模型与身份/阵营揭示；前端单测共 42 条。
- 1440×900 与 390×844 实机冒烟全部七个新 3D 页：`data-scene` 正确、加载/错误层隐藏、画布有尺寸、零控制台/页面报错、镜头按钮可点击。

### 说明

- 1.14.0 未重新打包 Windows 二进制或安装包。
- 围棋、Stratego、Settlers of Catan、Battleship、Santorini、Tak、Quantum Tic-Tac-Toe、Diplomacy、Avalon/Resistance、Coup、IPD 仍在目录中标记为 `planned`；外部对局仍可走导入回放。

## [1.13.4] — 2026-12-25

### 修复

- **全部 3D 镜头预设重新取景，文字标签不再互相遮挡。**
  - 代号俯视改为沿卡桌朝向抬升并整体后撤 12%，5×5 词卡横平竖直、整张桌沿也退出底部解说栏；侧视改到右前方四分之三视角。
  - 二十问把方位角限制在广播朝向 ±0.92 rad、俯仰角限制在 0.65–1.54 rad，全息墙拖不到正侧、背面或正顶，俯视与侧视重新对准墙面。
  - 取石子侧视换到斜前方，三个石盘不再叠成一列；库恩扑克与纯策略博弈改用左前方侧视，姓名与筹码/得分拆成两行并拉开间距，俯视俯角略降，避免两行叠字。
  - 棋盘与桌台场景统一限制在 1.16 rad 极角（约 24° 俯角），拖到底也不会把棋盘压成一条线；二十问保留自己的限位范围。
- **镜头补间不再和手势抢控制权。** 自动环绕速度从 0.35 提到 0.8，肉眼能看出在转；拖拽、滚轮或切换预设会取消尚未结束的镜头补间；窗口尺寸变化时重新套用当前预设，不再留下被裁切的画面。
- **手机竖屏重新能看全赛场。** 宽度 ≤700px 时侧栏收起、镜头按钮变成可横滑的一行、底部解说栏收窄；`cameraFitScale` 按宽高比把机位整体后撤，窄屏不再横向裁掉场景。
- **深色界面的滚动条不再刺眼。** 真实浏览器里补上 `color-scheme: dark` 与细滚动条配色，替换此前 HUD 上突兀的白色滚动条。

### 测试

- `test_broadcast_surfaces.py` 补充镜头适配缩放、预设取景、方位/俯仰限位、自动环绕速度、窄屏样式与滚动条主题断言。
- 在 1440×900 的 kiosk Chromium（SwiftShader WebGL）中实录全部 16 个赛制与 5 段镜头交互素材，3D 页零控制台/页面报错。

### 说明

- 1.13.4 未重新打包 Windows 二进制或安装包，证书签发前安装包仍未签名。

## [1.13.3] — 2026-12-25

### 新增

- **全部 16 个赛制都有真正的 3D 赛场，不再只有网格棋盘。** 六个非网格赛制过去只能落回一个通用线框球，现在各有专属桌台：
  - **代号** — 5×5 词卡桌正对广播机位，未翻开为深色、已翻开按红/蓝/中立/刺客着色，上方浮着线索与剩余数量。
  - **手指棋** — 两个座位各两只手台，亮色显示点数、废手压暗，胜者带金色光环。
  - **取石子** — 三个石盘叠放石子，逐堆计数，并显示「剩余石子」总牌。
  - **库恩扑克** — 绿色牌桌、底池筹码与底盘、轮次、每位选手两张背面朝上的牌与筹码数；不绘制底牌牌面。
  - **纯策略博弈** — 奖牌立在台座上，显示奖牌价值与累积奖池、双方得分、手牌数以及两张出价牌。
  - **二十问** — 全息问答墙，列出最近公开提问与「是/否」徽标、剩余候选、手数与胜者。
- 新增纯函数场景模型 `apps/web/src/arena3d-scenes.js` 与 Three.js 搭建层 `apps/web/src/arena3d-models.js`；`arena3d.js` 在网格棋盘与专用场景间切换。

### 调整

- 3×3、4×4 小棋盘的座位凳与名字不再缩到 45% 以下，选手名保持可读。
- 3D 页优先采用 `/scene` 返回的赛制类型，避免尾部快照缺少 `match.created` 的长回放套错默认皮肤。
- 专用桌台在直播更新重建道具时保留当前镜头，只有场景类型切换才回到广播机位。

### 测试

- 新增 7 个前端单测覆盖六个场景模型（席位顺序、废手、石子堆、轮次修正、隐藏底牌、纯策略博弈价值/出价、二十问记录/平局界面）。
- 3D 静态表面测试补充新模块接线与场景色令牌检查。
- 全部 16 个 3D 页均以预期 `data-scene` 类型打开，零控制台/页面报错；六个专用场景补测英文标签与三个镜头预设。

### 说明

- 1.13.3 未重新打包 Windows 二进制或安装包，证书签发前安装包仍未签名。

## [1.13.2] — 2026-12-25

### 修复

- **无棋盘赛制终局后不再显示「等待棋盘状态…」。** 手指棋、库恩扑克、纯策略博弈没有二维棋盘，观战页此前在中央留一块空白。现在按真实状态渲染：手指棋按席位展示两只手的点数（废手标灰），库恩扑克展示轮次、底池与筹码，纯策略博弈展示轮次、奖牌、累积奖池、得分、剩余手牌与出价。公开快照新增席位表 `seats`，让按席位编号存储的手牌/筹码对得上正确选手；缺少席位表的旧回放退回 `#1` / `#2`。
- **3D 赛场兼容非网格棋盘。** 代号把 25 张牌对象放进 `gameState.board`，3D 页此前把它交给字符棋盘渲染器，报 `row.join is not a function` 后整页空白。现在非网格棋盘回落为抽象竞技台，HUD、解说与选手台照常显示。
- **平局结束卡显示「平局」/“Draw”**，不再显示「无人获胜」/“No winner”（13 轮纯策略博弈平局时命中）。

### 测试

- 新增公平性测试：公开状态携带席位表且不泄露底牌；新增前端视图测试：`seats` 在 `state.changed` 与 `match.ended` 之间正确保留。
- 本地逐个验证全部 16 个注册赛制：每个赛制跑完一场，2D 观战页与 3D 赛场均无控制台/页面报错，棋盘或面板都有真实内容。

### 说明

- 逐个进入赛制巡检后的补丁版本。1.13.2 未重新打包 Windows 二进制或安装包，证书签发前安装包仍未签名。

## [1.13.1] — 2026-12-25

### 修复

- **首页「最近 14 天」活动图不再对站内比赛永远为空。** 站内对局只写 `created_at`，统计 SQL 却要求 `played_at IS NOT NULL`，导致原生对局全被过滤（只有导入场次能出现）。站内活动现在用 `created_at` 兜底；导入活动仍只认 `played_at`，倒推日期的历史导入不会堆到今天。新增 `test_overview_activity_counts_native_matches_without_played_at` 与浏览器审计断言。
- **长对局结束卡显示真实胜者，不再落到「无人获胜」。** 事件超过首屏 320 条的对局里，`state.changed(finished=true)` 会先于 `match.ended` 到达；1.2 秒计时器闭包捕获旧视图，读到 `winner: null`。计时器现在重读最新状态，并等终局事件的 `finalState`（`match.ended` 晚到时重新计时，而不是把悬而未决的胜者画成平局）；`audit_ui.py` 增加已结束对局结束卡检查。
- **直播观战不再被教练席把 8×8 棋盘裁掉一半。** 900px 高的舞台里纵向堆叠的教练席会把棋盘视口压到 177px，只露出顶部四行。桌面端教练席改为紧凑双栏，与底部解说重复的「当前局面」在教练在场时让位，8×8 棋格仅在教练打开时略收一格，最新一条教练指令保持单行；发送指令前后棋盘都能完整显示。
- **2D 棋盘不再只靠同色字母区分阵营。** 西洋跳棋 `b/r`、黑白棋 `B/W`、`X/O` 类棋局改用主题青色/琥珀色字与底色，一眼能分清双方；最后一步高亮仍然优先。
- **3D 赛场棋子按赛制着色。** 西洋跳棋黑白双方此前都渲染成同一种青色，黑白棋的黑白因套用国际象棋分值表而明暗相反。现在按赛制解析：跳棋 `b/B` 深色、`r/R` 红色，黑白棋 `W` 浅色，井字棋/四子棋 `X` 深色、`O` 浅色，国际象棋保持原样；HUD 的「子力」只在国际象棋显示，其余赛制显示 `—`，不再出现 `-39` 这类无意义数字。
- `scripts/capture_audit_shots.py` 改用共享的 `launch_browser` 回退，在只装了系统 Chromium 的机器上也能跑，不会因缺少 Playwright 自带 headless-shell 直接崩溃。

### 说明

- 本地端到端验收后的补丁版本。1.13.1 未重新打包 Windows 二进制或安装包，原有「未签名」提示继续适用。

## [1.13.0] — 2026-12-25

### 新增

- **HTTP → 队列 → worker → runner 的分布式追踪。** 用 `MELEE_TRACING=otlp` 与 `MELEE_TRACING_ENDPOINT` 显式开启；FastAPI 与 httpx 自动插桩，`POST /matches` 响应带 `X-Trace-Id`，`/jobs/{id}` 返回同一个 `traceId`。W3C `traceparent` 存进新列 `jobs.trace_parent`（第 6 号迁移；旧库启动时自动补列），独立的 worker 进程据此恢复父上下文。span 包括 `melee.queue.publish`、`melee.job.process`（consumer）、`melee.match.play`、`melee.match.turn`、`melee.agent.act`；失败会记异常并置 ERROR。独立 worker 在 `Worker.__init__` 里初始化自己的 OTLP provider。已在真实 Jaeger 上验证：一场井字棋产生同一条 trace 下的 22 个 span，父子关系正确，内嵌 worker 与独立 worker 进程都跑通（`test_tracing.py`，1.13 验收包附真实 Jaeger 证据）。
- **移动端回放手势。** 观战页棋盘支持双指捏合在 1×–2.5× 间围绕双指中点缩放；放大后单指拖动查看，点标题旁的倍率按钮或双击棋盘复位。页面空白处左右横滑可切换到相邻的已结束比赛并弹出提示；列表首尾回绕，输入框、时间轴、教练席、高光面板与结束卡片不触发。缩放改用 `transform` 加夹取平移，不用 CSS `zoom`，所以放大后仍被面板裁切且能拖动查看。纯计算在 `gestures.js`，DOM 接线在 `touch.js`；`scripts/audit_ui.py` 在 390×844 下用 CDP 真实触摸事件断言捏合、倍率显示、不触发整页缩放、拖动、复位与左右横滑（新增 8 项）。
- **可选的 Windows Authenticode 签名钩子。** `scripts/sign_windows.py` 调用 `signtool sign /fd SHA256 /tr … /td SHA256` 后再 `signtool verify /pa /v`，日志与报错里会隐藏证书密码。设置 `MELEE_SIGN_CERT` 与 `MELEE_SIGN_PASSWORD` 后，`scripts/build_exe.py` 会签 `dist/melee/melee.exe`，`scripts/build_installer.py` 会签安装包；没配时构建照常继续并打印未签名提示。仓库里不含证书：在 SignPath Foundation 或 OV/EV 证书签发之前，`melee-setup.exe` 仍是未签名的，SmartScreen 仍会警告。

### 调整

- `docker-compose.yml` 增加 `tracing` profile 下的可选 `jaeger` 服务（`docker compose --profile tracing up`），`.env.example` 与 `docs/DEPLOY.md` 补上追踪变量说明。
- 质量门禁的 Chromium UI 审计变为 47 项；新增的 8 项是移动端手势检查。

## [1.12.0] — 2026-12-25

### 新增

- **新增四个确定性赛制，注册表扩到 16 种。** 西洋跳棋（`checkers`）、突破棋（`breakthrough`）、手指棋（`chopsticks`）与阿尔克棋（`alquerque`）作为双人赛制接入 TextArena 目录。每种都带规则解说、自动导播切镜、可核验战报、高光剪辑、提示词协议、脚本策略与中英文本地化，跨赛制契约测试自动覆盖（`test_games_parity.py`、`test_fairness.py`、`test_textarena_legal.py`）。
- **四个新赛制的精确合法动作枚举。** 它们的观察里没有 `Available Moves:` 列表——跳棋印的是示例动作，突破棋与阿尔克棋只印棋盘，手指棋印的是 `[attack M O]` 占位符——所以由 `services/match/engine/textarena_legal.py` 从选手可见的 `gameState` 按席位推导全部合法动作（纯函数）。`normalize_action` 同时接受无括号写法 `a2a3`、`a2 a3`、`attack 0 1`、`split 1 2` 与 `5 0 4 1`。
- **策略与前端元数据。** `checkers_move` 优先跳吃，`breakthrough_move` 先吃子再按推进度走，`alquerque_move` 优先跳吃；手指棋走稳定索引。前端新增 13–16 号色调、图标（`◉ ⇧ ✌ ⊞`）、中英文标签与亮/暗两套主题令牌；演示数据脚本覆盖全部 16 个赛制。

### 修复

- **西洋跳棋“无子可走”不再卡死，也不会判错人。** textarena 0.7.4 的 `_check_gameover` 在走子之后检查 `_has_legal_move(current_player_id)`——查的是刚走子的一方而不是对手——触发后还调用不存在的 `set_winners(player_id=…)`（真正的 `TwoPlayerState.set_winners` 收 `player_ids`，自己还会写不存在的 `self.info`）。适配器现在补完被中断的 `state.step()`（回合计数、轮转、回合上限判定、棋盘观察），再按“轮到走的一方无子可走才算输”对对手重判。走子后自己没棋走但对手还有棋走的局面会正确轮到对手继续，不再被提前判负。
- **突破棋被堵死的对局会结算。** 上游 `_check_winner` 只看底线突破与吃光；被堵死的一方轮到走时没有任何合法动作，对局永远悬着（脚本选手会因此弃权）。适配器每次合法走子后用精确枚举器重查对手，对手无子可走就判刚走子的一方胜。
- `scripts/acceptance.py` 改为期望 16 个已注册赛制。

## [1.11.1] — 2026-12-25

### 修复

- **超时弃权不再被写成"选手异常"。** `TurnTimeout` 是 `RuntimeError` 子类，而 runner 的兜底 `except Exception` 排在 `except TurnTimeout` 前面，超时分支根本不可达，`action.rejected` 写成 `选手异常：TurnTimeout: …`；现在超时分支在前（`test_turn_timeout.py::test_timeout_reason_is_not_reported_as_agent_exception`）。
- **流式请求补齐真实的继续与预算契约。** `LLMBudgetExceeded` 移到兜底之外（原先被吞成失败输出，烧穿预算不再判负）；429/5xx 与连接中断走 `retry_for` 退避重试；失败尝试留下的半截正文会清空；流式传输错误保留 `[stream-error]` 前缀（`test_streaming.py` 新增 4 条）。
- **英文战报不再出现「红队 wins」。** 终局高光存的是中文显示名，改为语言无关的引用键（`team.blue`），渲染时按语言落文案（`test_recap.py`）。
- **胜者榜排除全部队伍标识**（`red` / `blue` / 动态 `team3` / `neutral` / `assassin`），不再只排除前两个（`test_archive.py`）。
- **跑完的赛季不再永远"到期"。** 打完的赛程行从未写回 `fixtures.match_id`：调度器反复把已结束的赛季当到期，`load()` 的轮次排序 JOIN 也永远命中不了（退化成字典序，r10 排在 r2 前）。fixtures 改为 UPSERT 保留 `match_id`，`run_season` 打完写回，`load()` 对旧数据从 `{seasonId}_r{n}_{a}_{b}` 命名还原轮次（`test_season.py`）。
- **赛季推进退回没跑掉的配额。** 锁被占（409）时整批预扣原样退回；排期里有未来场次提前收工时退回差额（新增 `auth.refund`；`test_regressions.py`、`test_auth.py`）。
- **默认四子棋策略开始为自己的那一方算棋。** 原先写死 `mine="X"`：执 O 时会帮对手堵四、漏掉自己的胜列（`test_strategy.py`）。
- **观战页恢复 secure 种子默认。** 「新对局」按钮不再塞 `Math.random()` 的 seed（那会让每场都进 replay 模式并公开种子，隐藏信息赛制可被反推；`apps/web/test/secure-seed.test.mjs`）。
- **已结束的比赛带 `limit` 分页读 `reveal=1` 不再误 403。** 揭秘判定改为独立查询 `match.ended` 是否存在，而不是看被截断的那一页（`eventlog.has_ended`，`test_visibility.py`）。
- **一条人工切镜只广播一次。** `EventLog.append` 已经通过 `on_event` 广播过，导播路由又 publish 了一次，SSE 观众会收到两条相同的 `director.cue`（`test_api_routes.py`）。
- **`{env:VAR}` 缺凭据导致的弃权补齐收尾。** 赛季记分与终局 webhook 走统一的 `_after_match`，不再被提前 `return` 跳过（`test_webhooks.py`）。
- **Webhook `User-Agent` 跟随唯一版本源**（`melee-webhook/<APP_VERSION>`），不再硬编码 `1.8.0`。
- **`/metrics/business` 真正做到"最近 50 场"**：按每场最后一个事件时间排序，其余并入 `_other`，并把掉出前 50 的旧 label 从 Gauge 删除，不再只增不减。
- **Redis 订阅改为先清唤醒标志再查缓冲**，消除一个可能把事件拖到 15 秒超时的丢唤醒窗口。
- **浏览器 UI 审计不再和直播场赛跑。** 导播段复用的二十问直播场会被贪心脚本选手以约 5 手 × 3.5 秒（≈ 18 秒）打完；审计走到导播台时它若已结束，一次预期中的切镜 `400` 会因为监听器从不摘除而被记到此前五个区段头上（5 条 FAIL）。现在导播段单独新开一场直播，监听器按区段替换（`scripts/audit_ui.py`）。
- **README 徽章、发布链接与同步说明改指真实存在的仓库。** CI 徽章、Release 徽章与 Windows 下载链接原本指向 `Morningstar202604/melee`——两个已 404 的 GitHub fork 之一；现在统一指向 `badhope/melee`，`VERSIONING.md` 也直接写明 GitHub / Gitee / GitCode 三个镜像，不再指向 `DEPLOY.md` 里并不存在的清单。
- **文档漂移：** 路线图、版本载体表、种子与分享卡注释改为与代码一致。

## [1.11.0] — 2026-11-24

### 新增

- **转播身份**：新标记——两道上升笔画在金色事件核心相遇——加上 wordmark、深色徽标、favicon 与安装包图标。顶栏、3D 赛场、浏览器标签和 Windows 构建从此共用同一枚签名。
- **有立场的 README**：新的 1600×720 头图、1280×640 社交卡，以及一张「意图 → 裁判 → 只追加日志 → 视图」的系统图。截图和社交预览开始说同一种视觉语言。
- **`docs/BRAND.md`**：标记结构、色板、语气、留白、文件地图，以及「logo 是角落里的签名，不是标题」的规矩。

### 调整

- 3D 顶栏、观战页标记和全局导航改为加载共享的 `brand-mark.svg`；没有页面再自己画字母方块。
- Windows 便携版与安装包换用新图标；安装包图标路径进入 PyInstaller spec，不再只属于安装器。

## [1.10.3] — 2026-11-24

### 修复

- **导入直播快照的只读边界下沉到 API**：此前 `POST /matches/{id}/coach` 只要导入局没有 `match.ended` 就会接受指令，虽然 2D/3D 表单已经隐藏；现在导入赛（包括仍在进行的外部快照）统一返回 `409`，直接调用 API 也不能往外部 arena 的事实里写教练事件。

## [1.10.2] — 2026-11-24

### 调整

- **3D 时序窗口改为增量维护**：直播只追加到 20 条有界缓存，不再每个事件重扫全部历史；思考分片更新时也不会重建整个时序列表。
- **长思考可以完整阅读**：超过两行的思考显示「展开全文」，展开后取消截断，跟随面板滚动读完整个模型输出。

### 修复

- **结构化动作不再显示 `[object Object]`**：代号/问答这类对象动作会展开成键值文本，时序里保持可读。

## [1.10.1] — 2026-11-24

### 新增

- **3D 思考流追踪**：左侧面板同时给出选手的完整思考与「回合 / 落子 / 教练 / 解说 / 终局」时序；思考不再是最后一片 token，而是按回合累计的一段话。
- **教练席指引**：直播中的教练表单带一行可执行说明，空思考流和空时序各有明确占位。

### 调整

- 2D 选手卡与 3D 追踪面板都改读 `lastThoughts`，流式思考保持完整。
- `/events` 与 `/stream` 都显式携带 `lang`，直播后续事件与首屏快照使用同一语言。

### 修复

- SSE 直播事件不再在首屏之后回退英文；中文页面的解说条保持中文。
- 3D 时序按 `seq` 排列，教练送达与它影响的那一手能对上。

## [1.10.0] — 2026-11-24

### 新增

- **教练席**：直播中可向指定选手下发 280 字内的策略，队列一次投递，`queued → delivered` 可见；导入回放只读。
- **3D 赛场**：Three.js 渲染同一份事件流，棋盘、选手 pod、五种镜头、无棋盘全息舞台、无 WebGL 降级。
- **12 赛制提示词协议**：目标、信息边界、动作约束与 JSON 契约独立建模，未知赛制安全回退。
- **并发压力脚本**：24/48 场全赛制运行，12/12 覆盖、0 卡死。
- **四模块基线与行业调研**：开源溯源、竞品边界与 3D 可行性路径落档。

## [1.9.10] — 2026-11-24

### 新增

- **数据集解析**：`melee match import-batch --dataset kaggle/chess-text-gameplay` 用 `kagglehub` 解析/下载数据集，并自动补 `sourceUrl`/`sourceLabel`。
- **首页感知导入**：库里只有导入对局时，首页会补取 `?source=import`，把导入侧的活动图表与胜者榜画出来，而不是一张“暂无结果”的空表。

- **转播面扩展**：`GET /matches/{id}/scene` 给 OBS 与第三方字幕条一份紧凑、跨副本一致的场景快照；`/embed/{id}` 提供无产品外壳的 iframe 页；`/overlay.html` 直接做透明浏览器源，带棋盘、最后一手与子力差。跨站嵌入通过 `MELEE_EMBED_ORIGINS` 白名单显式开启。

### 调整

- **直播预览取真实数据**：首页海报不再写死虚构选手，从第一场真实直播取数并链接到观战页。
- **许可证台账清理**：`NOTICE` 拆成运行时与开发依赖两张表；`python-chess` 只用于测试且为 GPL，`kagglehub` 记为 Apache-2.0。

## [1.9.9] — 2026-11-23

### 新增

- **实时外部对局**：`POST /matches/import-episode/live` 用第一帧建场，后续帧只追加新增棋步；`finished: true` 只收尾一次。帧必须前缀稳定（删步返回 409），重复帧幂等，`/state` 不重跑引擎也能直播。
- **重导入幂等**：`matches.source/source_id` 加部分唯一索引，同一 `(source, episodeId)` 只有一场；重导入返回已有 `matchId`，重复 API 调用不再扣配额；旧库的导入场会从 `match.created.config` 回填来源。
- **批量走正式 API**：`--via-api` 逐场走鉴权、配额与限流；日配额耗尽立即停止，不再对 100 个文件做无意义重试。默认 `--sample hash` 按稳定哈希打散取样，不再总取文件名最前面的同一批模型。
- **出处与棋盘语义**：导入记录 `license`、`sourceUrl`、`sourceLabel`、`played_at` 并在观战页展示；国际象棋棋盘有 a–h/1–8 坐标与最后一手起止高亮。`actionHistory` 只有数值 ID 时，用前后 FEN 反推 SAN（`python-chess` 可选，不依赖 `pyspiel`）。
- **资源上限**：单场 10,000 手、60,000 事件、8MB 输入、2,000 字思考片段；批量拒绝超大文件并在报告里记录 `bytes`。
- **标准棋谱出口**：`GET /matches/{id}/export?format=pgn` 和 `melee match export --format pgn` 生成标准 PGN，可直接交给 Lichess/Stockfish/ChessBase，头部带出处、结果，逐手内心戏写成注释；运行时保持无 GPL，测试里用 `python-chess` 读回校验。

1.9.9 演示用正式鉴权 API 导入 100 场真实 `kaggle/chess-text-gameplay`：100 场成功、0 重复、0 失败，8,265 手、42,466 事件，覆盖 40 位选手、18 场平局；再推送 34 手实时快照（206 事件），演示库共 101 场、42,672 事件。

### 调整

- **统计隔离**：`topWinners` 与 14 天 `activity` 只统计 `source='melee'`；`importedMatches`、`importedActivity` 和 `?source=import` 单独展示导入侧。activity 不再把导入时间当比赛时间。
- 赛事库给导入卡片加标记，时间改用 `playedAt`，并说明外部胜场为何不进站内胜者榜。
- `MELEE_RATELIMIT=off` 可显式关闭每 IP 窗口限流，供受信任的离线批量导入；token 鉴权与每日配额仍然生效。

## [1.9.8] — 2026-11-23

### 新增

- **真实 Kaggle 数据集适配**：`kaggle` 导入会自动解包文件顶层的 `root`，从 `steps[*].action.actionString` 读可读棋步（e4、Nf3），从 `info.stateHistory` 取每一手之后的棋盘，用 `observation.playerId` 判定行动席位，用 `rewards` 判定胜负或平局。
- **批量导入**：`melee match import-batch` 接受目录或 glob，单场失败不中断整批，并输出逐场 JSON 成绩单。首次批量导入真实 `kaggle/chess-text-gameplay` 100 场：100/100 成功，9,007 手，13 场平局。
- **模型内心戏**：Kaggle 的 `generate_returns[*].main_response` 会作为 `thought.delta` 保留，导入场次的每一手都能看到选手当时的判断。
- **战报剪辑本地化**：`GET /matches/{id}/clips` 支持 `?lang=` / `Accept-Language`，中英文切换不再出现英文剪辑标题；观战页长模型名也不再挤压“已结束”徽章。

## [1.9.7] — 2026-11-23

### 新增

- **外部对局导入**：`POST /matches/import-episode` 与 `melee match import-episode` 支持 `melee.episode/1`、Kaggle Game Arena episode 和 TextArena `turns` 快照；国际象棋、围棋这类 melee 没有原生规则的棋局也能走同一套观战/战报。
- **只读回放语义**：外部事实直接投影成事件流，`/state` 取最后一个公开快照而不重跑引擎；原始结束原因保存在 `finalState.sourceReason`，对外原因保持可本地化。
- `docs/EPISODES.md` 记录通用 schema、Kaggle/TextArena 适配与 CLI/HTTP 入口；`examples/episodes/` 提供可直接导入的井字棋与 Kaggle 国际象棋样例。

## [1.9.6] — 2026-11-22

### 调整

- **合法落子结果收口**：三个引擎统一走 `engine.base.legal_result()`，不再在每个分支重复构造 `MoveResult` 与公开态。
- **事件日志生命周期收口**：事件对象、插入 SQL、广播失败降级归 `EventLog._new_event()` / `_insert_event()` / `_notify()`，普通追加与终局追加共用。
- **数据库连接生命周期**：新增 `db.open_db()` 上下文管理器，路由不再手写 `try/finally: close()`。
- **文本折行收口**：分享卡与渲染共用 `textfit.wrap_text()`，中文列宽与换行压平变成参数。
- **时间轴构造收口**：观战时间轴的整段构建与增量追加共用 `makeTimeline()`。
- **建场/排赛季校验收口**：赛制可用、id 唯一、人数区间统一走 `routes.common.validate_players()`。
- **演示名单单一来源**：`scripts/_demo.py` 收敛 seed、截图、演示视频与 UI 审计脚本里的四份选手名单。

## [1.9.5] — 2026-11-22

### 调整

- **选手脱敏收口**：`http_agent` 与 `llm` 不再各留一份局部 `_redact`，统一用
  `base.redact_sensitive_text`；HTTP 失败文案归 `agents/errors.py`。
- **重试骨架收口**：选手请求的预算检查、可重试判定与线性退避统一走
  `agents/retry.py`，三条请求路径不再各写一遍循环。
- **票据鉴权收口**：SSE 与媒体下载共用 `routes.common.ticket_principal()`，
  票据优先、Bearer 兜底、401/403 转换只写一处。
- **票据签发/兑换收口**：`auth.py` 的 SSE 与媒体票据共用一套序列化读写，
  媒体绑定场次变成参数，不再复制到期检查。
- **出站校验收口**：BYOK 与外部 HTTP 选手共用 `player_specs._reject_internal()`。
- **扑克取牌收口**：自己的牌/手牌统一走 `_own_value()`，座位号回退逻辑不再两份。
- **CLI 只读请求收口**：只读命令共用 `_fetch()`，token、语言、超时与非 200 处理只写一次。

## [1.9.4] — 2026-11-22

### 调整

- **版本号单一来源**：API、CLI、A2A 卡与两个打包脚本统一从 `services/match/version.py` 取值；
  A2A 卡（1.8.0）与安装器（1.9.2）不会再各自落后于发布版本。
- **SQLite 连接单一工厂**：23 处直接 `sqlite3.connect` 与 4 个私有 `_connect` 全部改走
  `db.connect()`，超时、行工厂、线程开关变成显式参数，不再按模块各猜一套。
- **语言/时间/队伍标签各归一处**：`language.py` 管语言列表与回退、`clock.py` 管 UTC 时间戳、
  `teams.py` 管引用键与中文显示名（含动态 `teamN`）。
- **引擎共用回合守卫**：三个引擎统一调用 `base.ensure_turn()`；四子棋列解析下沉到
  `engine/connect_four.py`，赛事库列表与详情的事件计数子查询合并为一段。
- **字体与色板独立**：视频渲染、分享卡、仓库门面图共用 `font.py` 与 `palette.py`，分享卡不再 import 渲染器的私有 `_font`，门面图也不再抄一份亮色常量。
- **前端公共交互**：分享、错误条、页面启动序列收进 `ui.js`，五个页面不再各抄一遍。
- **脚本工具**：端口探测、健康等待、JSON 客户端、浏览器启动收进 `scripts/_harness.py`，
  替换七个脚本里的本地副本。
- **观察文本判定**：`says_no_moves` 下沉到 `engine/observations.py`，适配器与脚本选手共用。
- **剪辑票据**：前端统一走 `api.clipTicket()`；测试等待任务/终局收进 `support.py`。

## [1.9.3] — 2026-11-22

### 新增

- **响应压缩**：大于 1KB 的 JSON 与 HTML 走 gzip。SSE 明确排除在外，直播仍逐条到达，
  不会被压成一块一块。
- **首屏更快**：观战页先取事件日志的最近一段窗口，再从窗口末尾由 SSE 续传；
  长对局不再等全量日志下载完才画出第一帧。

### 变更

- 演示数据与录屏脚本支持 `--lang en/zh`，截图和视频不再在英文界面里混入中文选手名。
- 文档改为英文优先。每篇核心文档顶部有 `English | 简体中文` 切换，中文版放在 `docs/zh-CN/`。

### 修复

- `docs/` 不再把当前指南和历史审计混在一起；历史报告移入 `docs/archive/` 并标注为当时快照。

## [1.9.2] — 2026-11-08

补齐 1.8.0 就承诺过、但只做了一半的那一项：**webhook 投递可观测**。

### 新增

- **Webhook 投递日志**：每一次投递尝试都落库（成功 / HTTP 错误 / 网络错误 / 目标被拒），
  记录 HTTP 状态码、真实尝试次数（含重试）、可读错误与载荷摘要（不复制请求体全文）。
  保留最近 500 条、30 天，写入时顺带清理，不需要定时任务。
- **`GET /webhooks/deliveries`**：按比赛过滤、分页读取；需要读权限
  （记录里含目标 URL，属于部署基础设施信息）。
- **`POST /webhooks/redispatch`**：接收方修好后补发指定比赛的终局通知。
  同步执行并返回每个目标的结果——手动重发必须能看到成败，不能"已派发"就返回。
- **后台面板**：投递记录表（时间/比赛/状态/HTTP/尝试/错误），失败行带「重试」按钮。
- **CLI `melee webhooks`**：列表与 `--redispatch`，`--json` 可脚本化。

### 修复

- **测试隔离缺陷**：webhook 测试的接收端把收到的请求存在类属性上，
  `shutdown()` 后线程仍在处理迟到请求，下个测试会读到上一条记录——表现为随机失败。
  现在 `join()` 等线程退出并清空状态，连跑三次稳定。

### 验证

- 1033 passed / 1 skipped。
- 真实链路验证：成功投递 → 记录 `ok/200`；停掉接收端 → 记录
  `network_error/尝试 3 次/具体错误`；重启接收端 → 手动重发成功，两条记录都在。
- 韧性门禁增补 webhook 三项（可读、有摘要、输入校验），现 15 项。

## [1.9.1] — 2026-11-07

这一版没有新功能，全部是**技术债与复杂场景下的可靠性**。每一项都是先跑出问题、
再修、再用"回滚修复会变红"验证过的。

### 修复

- **超限请求的错误不可读**：请求体超过上限时中间件直接返回 413，客户端仍在写，
  内核回 RST——调用方只看到 `ConnectionResetError`，不知道是自己发大了。
  现在先把**声明的全部字节**读走再回 413（只读到上限就停仍会被 RST，实测两次），
  并给排空一个 2 秒时间预算，慢客户端不能借此挂住工作线程。
  实测 3MB / 8MB 都在约 75ms 内拿到可读的 JSON 错误。
- **导入失败会留下半场脏数据**：旧实现边校验边 `append`，每条都 commit；
  第 N 条 seq 断号时前 N-1 条已落库，那场比赛永远无法重放且占着 match id。
  改为「先整体校验、再单事务写入」，失败零残留。
- **导入错误无法定位**：六种不同的坏文档都报 `unsupported export format`。
  现在一次列全问题，精确到条目，例如
  `invalid export: event[1].seq should be 1, got 9`。
- **断线期间的事件永久丢失**：SSE 重连后只改连接状态文字，不补拉断线窗口内
  产生的事件。新增 `backfill()` 按 seq 幂等补拉。
  真实浏览器验证：断线前 21 条 → 断线期间服务端 92 条 → 重连后界面 92 条，零缺失。
- **长对局前端卡顿**：直播每来一条事件就整条重建时间轴（O(n²)），
  5000 事件累计约 3.3s 主线程耗时。改为缓存时间戳解析 + 归一化懒计算，
  实测 3.3s → 0.64s（5.2 倍），逐点误差 0，`tl.points` 保持可用（getter）。
- **事件接口没有分页**：超长对局一次返回全量。新增 `limit`（上限 5000），
  下推到 SQL 的 `LIMIT`——不是"查完再切"，分页要真的少读。
- **前端失败静默**：没有 `unhandledrejection` 兜底，async 漏 catch 就是"点了没反应"。
  新增 `fatal.js`：结构化日志（带页面与类型）+ 去重可见提示，允许页面注册降级处理。

### 新增

- **数据库迁移框架** `services/match/migrations.py`：SQLite `user_version` + 有序步骤 +
  每步一个事务 + 幂等。**版本高于程序时拒绝启动**（旧代码读新库会写坏数据）。
  取代了原先散落在 `eventlog` 与 `season` 的「探查列在不在」式补丁。
- **复杂场景门禁** `scripts/check_resilience.py`，接入 `verify_all.sh` 第 13 步：
  12 项真实使用场景（超限可读、导入原子可诊断、分页下推、长对局响应与导出回环、
  迁移幂等、临时文件有界）。每一秒都对应一次真实缺陷，不是凑数的断言。
- `verify_all.sh` 扩到 **14 步**。

### 验证

- 1015 passed / 1 skipped；覆盖率门禁通过；ruff / bandit / 许可证 / OSV / Docker 静态 /
  契约 / 安装器模板全过；浏览器审计 39/39；对比度 22 组合；双语巡检 20/20；
  外部验收 35/35；复杂场景韧性 12/12。

## [1.9.0] — 2026-11-07

这一版的主题是**把界面做成默认可读的产品**，外加三个只有实跑才暴露的运行期缺陷。

### 新增

- **亮色主题（默认）**：全站改为亮场演播室配色，深色保留为可切换的"暗场"。
  所有颜色收进 `apps/web/src/theme.css` 的语义令牌（`--bg`/`--txt`/`--accent`/
  `--game-N`/`--team-N` 等），组件不再写死色值；顶栏有主题切换按钮，
  选择记在 `localStorage`，也支持 `?theme=dark` 直接分享。
- **主题不闪烁**：`src/theme-boot.js` 是同步脚本且排在样式表之前，
  首帧就是最终主题；写成 `type="module"` 会晚一帧执行，用户会看到闪白。
- **分享卡双主题**：`GET /matches/{id}/card.png?theme=dark`，亮/暗两张独立缓存。
- **对比度门禁**：`scripts/check_contrast.py` 用真实浏览器读 computed style，
  在亮/暗两套主题下检查 26 个文本组合是否满足 WCAG AA（4.5:1）。
  已接入 `verify_all.sh` 第 10b 步——改色导致的可读性退化会被拦住。
- **Idempotency-Key**：`POST /matches` 接受幂等键（draft-ietf-httpapi-idempotency-key-header）。
  同键同体重放首次结果、同键异体 422、并发 409；不给键时行为完全不变。
- **标准限流响应头**：成功与 429 响应都带 `RateLimit` / `RateLimit-Policy`
  （draft-ietf-httpapi-ratelimit-headers），429 另带 `Retry-After`。
  客户端可以据此提前退避，不必先撞一次限流。

### 修复

- **secure 模式的比赛完全无法重放**（最严重）：公平性改造把种子移出公开事件后，
  `rehydrate` 仍强制读 `match.created.payload["seed"]`，实测 `/state` 直接 500。
  后果是默认建场的比赛打不完、导播台拿不到状态、worker 崩溃后无法续跑、
  导出导入链条断裂。现在种子优先取事件（replay 模式与历史录像），
  缺失时读服务端 `matches.seed`（不出现在任何 API 响应里）。
- **契约 schema 与实现不符**：`match.created.payload.required` 仍要求 `seed`，
  但 secure 模式有意不写，导致每条事件落盘都报"不符合契约"。已改为可选并注明原因。
- **代号重放用错词表**：`lang` 没进引擎 state，因此没进 `match.created.config`，
  重放时会按中文词表重建棋盘——英文局重放到第 18 手报"场上没有这个词"。
  语言现在随 state 落库，重放逐词一致。
- **英文战报夹中文**（用户直接可见）：胜者参数存的是中文显示名（"红队"），
  英文模板渲染成「红队 wins: ...」；引擎拼进原因的队伍名与棋盘词也原样进英文。
  改为参数存语言无关引用键（`team.red` / `team.3`），原因按句式翻译、
  内容（人名、棋盘词）保留。
- **排行榜查询全表扫描**：`WHERE type='match.ended' ORDER BY seq DESC`
  没有可用索引，计划是 `SCAN events` + 临时排序，事件上万后首页越来越慢。
  补 `idx_events_type_seq (type, seq DESC)`，实测 4.84ms → 0.24ms。

### 验证

- 12 个赛制逐个实跑：建场 → 终局 → 战报 → 高光 → 导出 → 导入回环，
  每场都断言解说数、切镜数、战报 `problems` 为空、双语一句话。
  典型：othello 566 事件 / 60 条解说 / 113 次切镜；codenames 316 / 45 / 70。
- 浏览器审计 39/39（亮色）；对比度 26/26（亮+暗）；外部验收 35/35。

## [1.8.4] — 2026-11-06

这一版来自"只信外部可观测行为"的验收：把每一项对外承诺写成对运行中服务的
断言，逐条跑。两个缺陷是这么发现的。

### 修复

- **代号会出现"中立队获胜"**：中立词被翻完时，旧实现把 `winner` 设成
  `neutral`——而中立不是参赛方。后果是战报直接报"胜者不在参赛名单里"，
  赛季积分榜也不给任何人记分。实测 23 场里出现 1 次。
  规则改为：把最后一张中立词翻开的那一方出局，胜者按轮转顺位给其余队伍。

- **人工切镜原因是硬编码中文**：导播台手动切镜写入 `人工：<备注>`，
  英文界面里显示成 `人工：acceptance`。改为走消息目录（`cue.manual` /
  `cue.manual_with_note`），事件存模板键 + 参数，读取时按语言渲染。
  连带修了它的下游：`recent_cues` 与 `auto_cue_summary` 靠
  `trigger.startswith("人工")` 判断人工切镜，文案本地化后这两个函数
  直接失效（recent_cues 返回空、人工计数归零）。改为按 `triggerKey` 判断，
  老事件回退到旧的中文前缀。

### 验收

新增一套**外部可观测验收**（`scripts/acceptance.py`），不看内部实现，只对
运行中的服务发请求：服务与元信息、种子保密、对局链路、双语内容、导出导入、
赛季（赛程/积分/宿敌）、代号公平性、内容语言、agent 面。共 30 项，全部通过。
`verify_all.sh` 扩到 12 步，最后一步就是它。

### 门禁自身的三处缺陷

- **审计可能跑在旧服务上**：`verify_all.sh` 写死 8187 端口。机器上若已有别的
  实例占着它，新服务静默绑定失败，而 `curl /health` 仍返回旧实例的 200，
  审计于是对着旧代码跑（实测：5 个页面报 400，单独跑却全绿）。改为动态端口，
  并显式断言服务就绪。
- **测试密钥注入自相矛盾**：conftest 在每个测试前塞一把 `MELEE_SECRET_KEY`，
  而 4 个测试要验证"没有密钥"的行为，用 `delenv` 删不掉——只能靠执行顺序
  碰运气，表现是单跑绿、全量偶尔红。改为默认注入 + `no_secret_key` 显式声明。
- **性能测试依赖机器负载**：`/archive` 延迟断言取单次墙钟，在负载高的机器上
  偶发超时。改为 3 次中位数。

## [1.8.3] — 2026-11-05

这一版修的是**能让产品定位站不住的问题**，不是打磨。

### 安全：种子泄漏让全部隐藏信息可被反推

种子同时决定隐藏信息（二十问的目标、代号的配色、库恩的手牌、纯策略博弈的
奖品顺序）和先手，而它以前出现在建场响应、赛事库和 `match.created` 事件里。
任何知道种子的人都能重建答案：实测二十问第一手直接命中，代号对诚实选手
100:0。这不是选手强，是平台把答案和抽签结果一起公开了。

新增 `services/match/fairness.py`，分两种模式：
- **secure（默认）**：服务端用 `secrets` 生成种子，响应/事件/赛事库都不回显，
  客户无法反推。
- **replay（显式给 seed）**：种子公开，因为复现就是它的用途。

### 公平：三处结构性偏移

- **代号先手固定红队**：12 个赛制里唯一"同一选手永远同席位"的。改为
  `seed % 队伍数` 轮转（实测 100 seed 下红蓝各 50）。
- **多人代号词数 7:2**：25-7-1 的余数全塞给首队，6 队时首队要翻的词是
  别人的 3.5 倍。改为余数优先给先手队、每队差额不超过 1（200 局零违规）。
- **弃权/刺客一律判红队胜**：3-6 队时任何非红队弃权都送给红队，超时也走
  这条路径。改为按轮转顺位判给下一支存活队伍。

### 修复：赛季双循环第二回合永不执行

`_played_matches` 用无序选手对判重，第二回合（交换主客）被当成第一回合
已打过：跑完第一轮就 `skipped=12, played=0`，双循环形同虚设。
改为有向对位判重，实测 6+6+0 正确收尾。

单循环的先手次数也被名字哈希决定：固定一名选手枚举 500 个对手名，
219 人整季 5 场全后手、281 人全先手。`_stable_seed` 加赛季盐并把轮次
偏移改为奇数，实测 5/10、250/500 均衡。

### 修复：观察泄漏

- 纯策略博弈的 `prize_deck`（未来 13 轮奖品顺序）进入公开状态与观察，
  赛制的信息结构等于不存在 → 加入隐藏表。
- 同赛制的秘密出牌进入 `history`，后手在轮到自己前就能看到对方暗牌 →
  公开 history 的动作值抹为 `[hidden]`。
- `action.proposed.raw` 是模型原文，实测代号队长原文里带整盘配色 →
  原文改写到私有 `thought.delta`，公开事件只带动作本身。
- `/view/as/{player}` 直播期对任何人开放，等于实时作弊通道 → 直播期只允许
  本人（token 名 = 选手 id），赛后开放。

### 修复：`observe()` 返回内部引用

二十问的 `observe` 直接返回全局 `ASPECTS`：选手往列表里 append 就能改掉
整台服务器的规则表，且跨对局持续（实测复现）。改为深拷贝；代号的 `hint`
同样改为拷贝。

### 新增：内置选手真的有策略了

默认选手原先用 `_stable_index(name, moves)` —— 按自己名字的哈希取第 N 个
合法动作，与局面无关。实测井字棋 40 局全部先手赢（最优对弈应平局），
说明双方都在乱下，"AI 对战"名不副实。

新增 `services/match/agents/strategy.py`，按赛制给出可解释的决策：
井字棋/反井字棋/野井字棋用带 alpha-beta 剪枝的极小极大，取石子用 Nim
异或最优，四子棋"立刻赢>堵四连>中心优先"，黑白棋角位估值，库恩扑克按
牌力加注/跟注/诈唬，纯策略博弈按奖品价值出大牌或小牌。只读 `observe()`
裁剪后的信息，与 LLM 选手对等。

实测：井字棋 40:0 → 20:20（最优对弈的平局分布），取石子、四子棋同样均衡。
性能上，alpha-beta 剪枝是必需的：没有它空盘单次决策超过 3 分钟，把 3 分钟
的测试套件拖成 18 分钟；加剪枝加局面缓存后，80 局对局 14 秒跑完。

### 修复：异常与预算

- 选手抛异常会把比赛挂死（停在 `turn.started`，永久"直播中"）→ 兜底判负。
- token 预算耗尽判平局，落后方可以烧预算"消局" → 改为判该选手负。

### 文档

README 从 103 行精简到 59 行：删掉徽章堆砌、开场理念和功能清单，只留
一句话介绍、安装、四张截图、常用命令。

## [1.8.2] — 2026-11-04

这一版只做一件事：**让界面读起来像给同一群人看的**。之前的双语只翻了界面外壳，
内容数据（棋盘词、内心戏、解说参数）仍是中文，英文用户看到的是
`Red Spymaster gives the clue "玻璃相关"`——本地化做了一半比不做更伤信任。

### 修复

- **内容数据跟随界面语言**：新增英文/中文两套代号词表（各 30 词，种子决定取词，
  同种子同语言仍完全可复现）；内置选手内心戏接入消息目录（5 条模板）；
  解说里的队伍名改为语言无关引用键（`team.red`），渲染时才翻译。
  一条事件现在可以按任意语言重读——这是"事件流存事实、措辞后置"原则的延伸。
- **英文线索必须是单个词**：代号引擎规则禁止线索含空格。修复过程中曾用
  "Glass clue" 这种形式，直接导致英文局必然弃权；改为语义联想词
  （Prairie → Grassland、Glass → Window），既符合规则也像真人出题。
- **前端补发 `Accept-Language`**：浏览器建场时后端才知道该用哪套词表。
  这条链路断在三个地方（前端没发、后端白名单丢字段、引擎没读），
  只修一处仍然表现为中文棋盘。
- **首次开赛默认最简单的赛制**：原来默认是字母序第一的 Codenames
  （4 人、隐藏信息、两阶段），第一次点"开赛"的人要先学规则才能开始。
  改为井字棋优先，并按"易上手"排序。
- **内置选手默认 900ms/步节奏**：不加延迟时一局井字棋两秒跑完，
  用户点"开赛并观战"看到的是一个已经结束的页面，观战页失去意义。
  BYOK 真实模型自带延迟，不叠加。
- **两个测试不再依赖机器负载**：`/archive` 性能测试取 3 次中位数
  （单次墙钟含 GC 与调度噪声，实测出现"单跑绿、全量偶红"）；
  `test_cipher_from_env_warns_without_key` 清 `settings()` 缓存，
  消除跨测试环境变量污染。

### 新增测试

`test_content_language.py`：英文局不得出现中文棋盘/内心戏/解说；
中文局保持中文；同一条事件的队伍名必须是语言无关引用键。
这三条锁住的是"模板翻了、参数没翻"这类缺陷——之前的 20 项双语巡检
只查界面 chrome，查不到内容数据。

## [1.8.1] — 2026-11-04

### 修复

- **宿敌面板不可达**：`rivalries()` 要求每组对手交手 ≥2 场，而 `build_round_robin`
  只排单循环，任意人数下宿敌永远为空——功能存在但永远不会触发。新增
  `doubleRoundRobin`（API 默认 `false` 保持既有调用方的场次数，赛季弹窗默认勾选）。
  实机验证：12 场跑完，4 人双循环产生 6 组宿敌数据（每组交手 2 场）。
- **测试顺序污染**：`test_cipher_from_env_warns_without_key` 单独跑绿、全量跑红，
  根因是 `settings()` 的 lru_cache 被前序测试设过的 `MELEE_SECRET_KEY` 污染。
  已显式清缓存；全仓扫描其余 91 处 `MELEE_*` 环境改动，无同类问题。

### 文档

- README 下载入口指向 Release 页（便携 zip 是 Release 资产，不入 git 历史）。

## [1.8.0] — 2026-11-04

### 新增

- **CLI 与 exe 交付**：`services/match/cli.py` 一个二进制驱动全部产品面（serve/games/stats/archive/health/match create|get|events|export|import|open/seasons/season-run/mcp），全局旗标 `--api/--token/--lang/--json` 顶层与子命令级都可用；PyInstaller onedir 打包 `melee.exe`，`scripts/build_exe.py` 一键产出便携 zip。
- **管理后台**：新增 `admin.html`（双语）：服务健康、运维快照、任务队列、配额用量、赛季调度器（可手动 tick）、站点合计；导航入口加入全部页面。
- **Agent harness**：官方 `mcp` SDK（锁定 1.x）实现 `melee mcp` stdio 服务器（7 个工具）；A2A `Agent Card`（`/.well-known/agent-card.json`，路由冻结测试覆盖）；比赛终局 webhook（HMAC 签名 + 退避重试 + 回环防护）。
- **可移植对局文件**（Lichess PGN 类比物）：`GET /matches/{id}/export` 单文件事件流快照（含 16 位可复现指纹）；`POST /matches/import` 导入为只读回放场次；空库可导入；CLI `match export/import`。
- **赛季调度自动发现**：建赛季给了 `startAt` 现在会到点自动开赛——不再要求 `MELEE_SCHEDULE` 点名；点名退化为过滤，`off` 显式关闭。
- **凭据格式宽容**：`MELEE_API_TOKENS` 接受裸 token（自动命名 token-1/2）。
- **注册时实测探测**：每个 TextArena env 注册前 `ta.make` 一次，装配失败的赛制不再进入目录。
- **双循环赛季**：`POST /seasons` 新增 `doubleRoundRobin`（API 默认 `false` 保持兼容，赛季弹窗默认勾选）。单循环下 `rivalries()`（阈值 ≥2 场）永远为空——功能存在但不可达，实测发现；双循环让宿敌面板真的有数据。

### 变更

- `docs/RESEARCH-2026-11-04.md`（17 项目深度借鉴映射）、`docs/AGENT-HARNESS.md`（协议接入面与边界）。
- 新增 4 个测试模块（cli/harness/webhooks/portable）；双语巡检覆盖 admin 页。
- exe 打包：动态收集 openskill mypyc 模块与 TextArena 全部子模块。

### 修复

- CLI `serve` 用 `uvicorn.Server(config).run()`（曾把 Config 误当 app 传给 `uvicorn.run()`，exe 绑到 8000）。
- exe 缺文件三连修：契约 schema 入 datas；mypyc ABI 后缀模块按 import 名收集；TextArena 动态 env 全量收集。
- `admin.html` 未闭合标签。

## [1.7.0] — 2026-11-02

### 新增

- **双语界面（英文为默认，中文可切换）**：五个页面全部走统一字典，
  顶栏提供语言切换并记住选择；`?lang=en|zh` 可把语言钉在链接上。
- **语言无关的事件流文案**：解说、战报一句话、高光标题、导播触发器与终局原因
  改为存 `msg` + `params`（英文 `text` 作为老客户端兜底），读取时按请求语言
  重新渲染。今天录的比赛以后仍可用任一语言重读。
- **API 全面对语言敏感**：`/games`、`/archive`、`/stats` 的赛制名跟随
  `?lang=` 与 `Accept-Language`；`/matches/{id}/events` 的解说与切镜触发器、
  `/recap`、`/share` 同样按请求语言渲染。界面语言还会探测浏览器偏好。
- **双语截图库**：`docs/screenshots/{en,zh}/` 各 12 张，全部在真实服务与真实
  比赛上拍摄；`scripts/capture_gallery.py` 支持一次拍两种语言，页面报错即失败。
- **`scripts/audit_i18n.py`**：双语界面巡检，覆盖 5 页 × 2 语言 + 2 个移动端视图。

### 变更

- **README 改为英文主版**，中文版移到 `README.zh-CN.md` 并双向互链；
  两版都改为对外展示语气，截图与视频入口放在首屏。
- `services/match/api.py` 的 `version` 与 `CHANGELOG` 顶部条目现在由
  `test_architecture.py` 强制一致。
- 新增 `docs/VERSIONING.md`：语义化版本口径、发布流程、变更日志规则。
- `docs/ROADMAP.md` 重写：每个条目都带验收标准，1.3–1.7 的已完成项回填。

### 修复

- 顶栏在 1440px 下把「剧场」按钮挤到第二行、压住舞台：改为强制单行，
  工具栏在自身内部横向滚动。
- 导播台在未打开任何比赛时显示绿色「已连接」：连接状态改为跟随是否正在导播。
- 「最近 14 天」图表里零值柱几乎不可见，被读成图表没渲染：零值改为可见矮桩。
- 英文界面胜者榜单复数错误（`1 wins` → `1 win`）。
- 战报「最慢一手」里的动作类型显示为原始枚举（`ask`）：改为按语言输出动词。
- 旧 README 引用的截图路径在重构后失效，已与双语截图库同步。

### 文档

- `docs/screenshots/README.md` 改为英文，并说明双语目录结构与复现步骤。
- `docs/STATUS.md`、`docs/QUALITY.md` 与当前门禁保持一致。

## [1.6.0] — 2026-11-02

### 新增

- **选手能力面**：`ModelSpec` 新增 `systemPrompt`、`topP`、`seed`、`stop`、
  `frequencyPenalty`、`presencePenalty`、`stream`、`includeHistory` 与 `protocol`
  （OpenAI-compatible / Anthropic / Gemini）；`maxTokens` 上限从 4000 提升到 32000。
- **回合墙钟**：`config.turnTimeoutMs`（1–600 秒）由 runner 真实强制，超时按弃权处理；
  HTTPAgent 请求体携带真实 `deadlineMs`，`timeoutS` 上限放宽到 600 秒。
- **凭据引用**：`apiKey` 支持 `{env:VAR}`，由 worker 在解封后解析；缺失按结构化 player id 弃权。
- **前端高级参数**：快速开赛弹窗可配置协议、采样参数、自定义提示词、自记忆与回合时限。

### 安全

- 缺少 `MELEE_SECRET_KEY` 时，带外部 API Key 的建场直接返回 503，不再明文写入队列。
- `baseUrl` / `endpoint` 拒绝 URL userinfo、query 与 fragment，避免凭据经队列与管理接口回显。
- 422 校验响应过滤 `apiKey`、authorization、token、password 等敏感输入。
- LLM 成功输出、失败输出与流式输出在写入事件前统一脱敏。

### 修复

- `PacedAgent` 现在透传 `set_deadline` 与 `record_history`，`delayMs` 与回合墙钟组合不再失效。
- `judge_missing_key` 使用结构化 player id，重叠 ID 不再误判弃权方。
- 导播台在直接打开场次时不显示「没有正在进行的比赛」，消除空态与已连接状态矛盾。

### 文档

- README 中英文改为品牌首屏 + 真实截图 + 演示视频入口；重写截图说明与复现步骤。
- 更新 API、质量、状态与能力审计文档，移除过期测试数字和无证据的性能承诺。
- 社交卡移除旧「433 tests / 91.1% / 8 gates」，改为当前品牌主张。

## [1.5.0] — 2026-10-29

### 新增

- **多 AI 编队（不止红蓝两端）**：`POST /matches` 新增 `config: {teams, teamSize}`。
  代号支持 2–6 队 × 每队 2–4 人（4–16 个 AI），默认仍是经典 4 人。
  3 队及以上各自分到自己的词（旧实现只给红蓝上色，第三队永远没有自己的词）。
- **`roster.py` 编队层**：严格区分 player（身份）/ seat（位置）/ team（阵营），
  11 条纯函数测试；取代原来"players[0] 就是红队队长"的隐含约定。
- **公平性门禁**（`test_fairness.py`，52 条参数化）：信息隔离、先手轮转、
  回合对称、资源独立、多队可重放、自然能力完成度。
- **`MinimaxAgent`**：只吃 `observe()` 的极小极大选手，用来证明"同等强度下平台无偏袒"。
- **赛后摊牌**：终局后 `public_state` 恢复完整隐藏信息（扑克转播的收尾时刻）。

- **多队展示层三处缺陷**：第 3 队获胜时战报自检误报「胜者不在参赛名单里」
  （`verify_summary` 白名单只认红蓝）；一句战报显示原始字符串 `team3`；
  战报/解说/分享卡/视频/前端五处各自维护队名表。统一收敛到
  `codenames.team_label`（前端 `teamLabel` 同规则），观战页新增编队入口
  （队数/每队人数，仅代号显示），棋盘支持 N 队配色（8 色板自动编号）。

### 修复（全部为实测复现的真实缺陷）

- **隐藏信息泄露 3 处**（High）：
  - Kuhn Poker 的 `gameState.player_cards` 含双方手牌；
  - GOPS 的 `player_hands` 含双方手牌；
  - GOPS 的 `pending_bids` 让后手看到先手的秘密出牌——赛制竞技性直接归零。
  现在按赛制声明的 `hidden` 表裁剪：观察只留自己那份，公开状态整个删掉。
- **先手固定**（High）：上游先手永远坐 0 号位，六种子实测全同一人先手。
  现在 `seats` 按 seed 轮转，40 局严格 20/20。
- **二十问回合不对称**（High）：`maxQuestions=21` 让 A 问 11 次、B 问 10 次；
  且"问满上限判给提问者"在偶数预算下永远偏袒后手。现在预算取人数整数倍、问满一律平局。
- **二十问模型永远不可能合法猜中**（High）：`legal_moves` 只给
  `guess:<candidate-name>` 占位符，观察里没有候选名单。现在候选名单进观察与提示词。
- **Othello 第 18 步卡死**（High）：无子可下时上游自动 skip，但适配器不给 `[pass]`。
- **GOPS 第 18 步被迫弃权**（High）：手牌快打完时观察不再印 Available Moves。
  新增 `_hand_moves()`：合法动作 = 自己手里尚未打出的牌。
- **Connect-four 第 6 步非法**（Medium）：从观察文本正则抠棋盘，`rows[0]`
  不保证是顶行。改用结构化 `gameState.board`。
- **多队编队三处缺陷**（High）：
  - 3 队时第三队没有自己的词（配色只按红蓝分配）；
  - 每队多队员时只有第一个队员出过场（索引用了全场步数 `turnIndex`，取模跳号）；
  - 编队参数没写进 `match.created`，重放退回默认 2 队，胜负与原局不一致。

### 变更

- 代号 `player_range` 从 `(4,4)` 扩到 `(4,16)`。
- `CreateMatch.players` 上限从 8 扩到 16。
- 测试 629 → **729 passed / 1 skipped**（+100 条）；行覆盖 94.13%、分支 86.35%。

## [1.4.0] — 2026-10-29

### 新增

- **身份化多视角回放**：`GET /matches/{id}/view/as/{player}` 返回该选手当时可见的
  事件子集与折叠视图。`visibility` 契约此前只用于"隐藏"，现在能按身份重建视角。
- **赛后揭秘**：`GET /matches/{id}/events?reveal=1` 在比赛结束后解锁私有事件
  （队长内心戏等）；**直播期返回 403**——隐藏信息赛制的看点就是直播期看不到。
- **逐手耗时与用量**：`action.applied` 新增 `elapsedMs` / `usage`（真实观测，不编数），
  战报新增 `timing` 聚合（累计、最慢一手、tokens）。LLM 选手报真实墙钟；
  脚本选手无网络延迟时不显示 0 值行。
- **回放时间轴按真实时间缩放**：新增 `apps/web/src/watch/timeline.js`（纯函数）。
  旧实现按事件序号排布，一局二十问里提问与思考片段差一个数量级，
  拖动条前 90% 原地打转、最后 10% 跳完整局。时间戳缺失时退化为按序号插值。
- **时间轴切镜点可点击跳转**：橙点标出 `director.cue` 与终局，像素级重叠时合并
  （保留终局），避免按钮互相 intercept。
- **前端单测**：`apps/web/test/` 9 条 `node --test` 用例，覆盖时间映射、逆运算、
  退化路径、重叠去重、空流；已接入 `verify_all.sh` 第 6b 项。
- **夹具样式图标**：`favicon.svg`，消除每个页面的 `/favicon.ico` 404。

### 修复

- **十个棋类赛制的高光只有"比赛结束"**（High）：`recap.py` 的 `_EFFECT_HIGHLIGHTS`
  缺少 `action` 分支，而 TextArena 适配器统一发 `kind=action`。README 宣称
  "十二种赛制都有高光剪辑"，实测 10/12 剪不出过程镜头。现在按开局/中后盘/决胜手
  三档权重生成 `board_move` 高光，实测每场 6 条高光 / 2 段剪辑。
- **`/state` 在建场窗口内 404**（High）：worker 尚未写下第一条事件时返回 404，
  而同一时刻 `/events` 是 200 空列表。现在返回 200 + `pending: true`。
- **终局弹窗把键盘用户锁死**（High）：`trapFocus` 关住焦点，但弹窗无关闭按钮，
  Escape 又因"焦点在按钮上"被提前 return。现在有 × 按钮，Escape 优先处理且不受焦点位置影响。
- **代号默认选手整局重复同一线索**（Medium）：固定取 `mine[0]`，该词翻开后仍给
  「XX相关 1」，实测 15 条线索只有 5 个唯一值、318 事件才终局。现在跳过已翻开目标
  并保证线索唯一，同种子事件数降至 107–253。
- **契约校验热路径 21.7 倍慢**（Medium）：`jsonschema` 每次重新遍历 schema。
  改用 `fastjsonschema` 编译版（1.769ms → 0.082ms/次），失败回退参考实现并保留
  带字段路径的报错。
- **契约 `--check` 漏检 payload 字段漂移**（Medium）：旧检查只比对事件类型与
  `action.kind` 枚举，新增 `elapsedMs` 时生成物没跟上仍全绿。现在逐个 payload 属性比对。
- **浏览器审计内核缺失时静默失败**（Medium）：`audit_ui.py` 在未安装 firefox/webkit
  时抛异常崩溃，`verify_all.sh` 用 `tail` 掩盖成"看起来通过"。现在明确 SKIP 并区分
  "跑过且通过"，一个内核都跑不起来才返回非零；chromium 可用系统 Edge 兜底。

### 变更

- 契约新增 `elapsedMs` / `usage`（可选字段，向后兼容）；`battle_event.py` 与
  `battle-event.zod.ts` 同步生成。
- `verify_all.sh` 从 10 项扩为 11 项（新增前端单测）。
- 测试 611 → 629 passed / 1 skipped；行覆盖 93.8%、分支 85.4%（门禁 91% / 85%）。
- 浏览器审计 35/35 通过。

## [1.3.0] — 2026-10-27

### 新增

- **赛制 9 → 12**：Simple Tak、狂野井字棋、十字军。入选依据是把 TextArena
  全部 105 个环境用适配器实跑一遍，只留"零犯规、能终局、观察直接给合法动作"的三种，
  各用 5 个种子验证。排除项也写进代码注释（Chess 不终局、HighSociety 重拍无动作）。
- **`visibility` 私有事件落地**：`events` 表新增 `visibility` 列（旧库自动迁移），
  `Game.thought_visibility()` 决定内心戏能否公开。代号队长思考标记为本人可见，
  `/events` 与 SSE 出口按观看者过滤。此前队长的配色推理会直接播给所有观众。
- **跨副本在线人数**：Redis 计数器 + TTL，`/presence` 与 `/stats` 增加 `scope`
  字段（global / process），读失败退回本进程订阅数且不显示 0。
- **高光三套模板**：`broadcast`（信息最全）/ `spotlight`（一句话+大数字）/
  `scorecard`（双方记分卡），`POST /clips/render?template=` 选择。战报页有选择器。
- **运维健康**：`/ops/health`（任务积压、最老 pending 等待、失败率、卡住的直播，
  超阈值 503）与 `/ops/metrics`（Prometheus 文本）。
- **无障碍**：`a11y.js` 的 `trapFocus`（弹层 Tab 循环 + 关闭归还焦点）、
  `activateOnKey`（div[role=button] 补 Enter/Space）；首页/赛季/观战终局卡接入；
  初始焦点给表单控件；对战状态加 `role=status aria-live`。
- **卡片化信息架构**：赛季页新增 4 张 KPI 卡、赛程改一场一卡并标出胜者；
  导播台统计改 2×2 KPI 卡；战报页增加版式选择器。

### 修复

- **Redis 连不上时不退回内存广播**（High）：旧实现只判断"包能否导入"，
  连接失败时监听线程静默死掉，跨副本事件永久不再到达，而 `/health` 仍 200。
  现在建连时 `ping()` 探测，失败即抛，由 `global_broadcaster` 退回内存。
- **Redis 订阅线程一次异常就永久退出**（High）：改为指数退避重连（1s→30s 上限），
  并关闭旧 pubsub 再新建。
- **`render_clip` 的 ffmpeg 语义**（Medium）：`ffmpeg or find_ffmpeg()` 让显式传空串
  被系统 ffmpeg 接管，调用方想禁用渲染时静默生效。改为只在 `None` 时回落 PATH。
- **事件写入重试耗尽时漏出 `sqlite3.OperationalError`**（Medium）：上层按
  `EventLogError` 捕获会接不住。统一成 `EventLogError` 并保留异常链。
- **移动端赛季页横向溢出 411px**（Medium）：新增 KPI 卡后网格轨道被 min-content 撑开；
  给轨道加 `minmax(0,...)`，并把窄屏列宽覆盖移到 `.rank` 规则之后（同优先级下后写生效）。
  修复前选手名被挤成一条竖线（118px → 6px）。
- **导播台初始文案「未连接」是假的**（Low）：连接正常、只是没选比赛，改为明确空态。
- **赛程卡片把双方都标成胜者色**（Low）：只高亮胜者。

### 工程

- **分支覆盖率 81.7% → 85.5%**（合入全部修复后的最终实测）：新增 `test_resilience.py`（68 条）专攻外部依赖
  失败路径，不 mock 业务逻辑——真实制造 Redis 断连、事件循环关闭、锁冲突、
  编码失败、坏游标、租约丢失等条件。
- **覆盖率门禁升级**：`scripts/check_coverage.py` 分别断言行 ≥91%、分支 ≥85%。
  pytest-cov 的 `--cov-fail-under` 只卡行+分支的混合值，单独的分支覆盖率它拦不住。
- **路由冻结测试**按设计拦住新端点，`/ops/*` 已登记进契约清单。

## [1.2.0] — 2026-10-27

### 重构（行为不变，测试从 479 → 485）

- **HTTP 路由按域拆分**：`api.py` 从 1160 行降到 152 行，只留组合根（CORS、安全头、
  指标鉴权、生命周期、挂载）。33 个端点分到 `routes/`：matches / season / media /
  director / share / system，共享前置逻辑收敛到 `routes/common.py`。
- **删除死代码**：`MatchHandle` 与 `MATCHES` 从未被写入却仍被 4 处业务逻辑与 10+ 测试
  引用；`Bus` 两个方法实现相同；`_AUTH_CACHE` 定义后未使用。全部移除。
- **观战页三层拆分**：`main.js` 从 673 行降到 400 行；播放状态机抽到
  `watch/player.js`，渲染抽到 `watch/render.js`；`watch.html` 的 233 行内联 CSS
  抽到 `src/watch.css`。
- **前端 HTTP 客户端合并**：`sse.js` 原先第二套 fetch（ticket / 媒体票据 / clipUrl）
  统一走 `api.js`，超时与错误格式只剩一份。
- **测试夹具收敛**：`client` / `wait_finished` / `create` 在 6 个文件里各写一份，
  现由 `tests/conftest.py` + `tests/support.py` 提供；新增 `local_client`
  专门处理 BYOK 需要"先允许本机端点再建 app"的顺序约束。
- **依赖分层**：`requirements.txt` 只留运行时；pytest / datamodel-code-generator
  等移入 `requirements-dev.txt`，镜像不再装测试工具。

### 修复

- **`/scheduler` 端点 500**（High）：拆分路由时它调用了不存在的 `scheduler.current()`。
  旧测试只断言 token 模式 401，正常路径从未覆盖。现补 `current()` / `stop_current()`
  与 200 正常路径测试。
- **事件日志共享类级锁**（Medium）：`lock: threading.Lock = threading.Lock()` 是可变默认值，
  所有 `EventLog` 实例共用一把锁，把并发写退化成全进程串行。改为 `field(default_factory=...)`。
- **WAL 每次 open 重切**（Low）：`journal_mode=WAL` 是库级持久设置，但每次打开连接都重切
  一次、要抢写锁（SSE 每 15 秒回查最热）。现只在首次建表时切。
- **Redis 广播内存泄漏**（Medium）：`_pending` 每场缓存 200 条却从未被读取，长跑无界增长。
  删除；订阅者改用 `asyncio.Event` 唤醒，不再 50ms 空转轮询。

### 工程

- **事件类型单一来源**：`eventlog.EVENT_TYPES` 从 JSON Schema 派生（`contract.event_types()`），
  不再与 schema 各写一份。
- **Lint 规则扩容**：从 5 条白名单改为 `F` / `E9` / `I` / `B` 四组，修掉 25 处 import 乱序、
  7 处 `zip()` 缺 `strict`、1 处 `raise ... from`。
- **新增架构守卫** `test_architecture.py`：事件类型来源、每实例独占写锁、33 条路由清单冻结。

### 文档

- `services/match/README.md` 从 334 行"第 N 批"历史堆叠重写为当前模块清单与扩展指引，
  历史统一由 CHANGELOG 承载。
- `docs/ARCHITECTURE.md` 更新接入层结构与前端三层拆分。

## [1.1.0] — 2026-10-27

### 新增

- **赛制扩到九种**：接入反井字棋（`ReverseTicTacToe-v0`）、库恩扑克（`KuhnPoker-v0`）、
  纯策略博弈（`GameOfPureStrategy-v0`）。三种均为双人确定性环境、无需 LLM 主持，
  每种用 5 个种子连跑验证能正常终局。`test_games_parity.py` 改为对
  `registry.available()` 全量参数化（53 条），新赛制必须同时通过解说/镜头/战报/渲染。
- **赛事库搜索**：`GET /archive?q=` 同时匹配选手名与 matchId，200 场实测 3–4ms。
  首页赛事库新增搜索框（250ms 防抖）。
- **`deploy/Caddyfile`**：compose 形态下前端与 API 同源反代，SSE 单独关缓冲。

### 修复

- **赛季重跑写坏事件流**（High）：`run_season` 对同一 fixture 无条件 `game.init + play()`，
  结果丢失后重跑会追加第二条 `match.created`，`rehydrate` 永久失效（实测：64 条 → 127 条、
  `match.created` 2 条）。现在先读既有日志：已跑完的只补记分，有前半段的从重放状态续跑。
- **推进赛季绕过配额**（High）：`/seasons/{id}/run` 不传 `maxFixtures` 时固定扣 1 格，
  一次请求可跑完整个赛季（6 场只记 1 次用量）。改为按剩余场次扣，配额不足直接 429。
- **SSE 断线永久失联**（High）：EventSource 自动重连复用旧 URL，60 秒票据过期后
  服务端 401、浏览器持续退避重试同一个废票。前端改为自管重连（每次换票 + 显式
  `lastEventId` 续传），后端 `/stream` 同时接受该查询参数。
- **compose 部署全站 404**（High）：Caddy 只做静态文件、API 另开 8099，
  页面上 `/stats`、`/archive`、SSE 全部打在静态站。改为同源反代。
- **赛季内赛制混用**（Medium）：`seasonId` 所属赛季的赛制与建场赛制不一致时返回 400。
- **`seasonId` 未校验字符**（Medium）：它会拼进对局 id 与文件路径，现限制为 `[A-Za-z0-9_.-]{1,64}`。
- **DDL 每次调用都执行**（Medium）：`EventLog.open`/`read_match`/`workqueue`/配额每次建表，
  导播台 1.5 秒轮询反复抢写锁；新增 `db.ensure_schema` 按库缓存。
- **worker 并发线程无法回收**（Medium）：`start()` 只记第一个线程，`stop()` 只 join 一个。
- **SSE 游标不前移**（Low）：backlog 发完后 cursor 未更新，每 15 秒重复从库里读同一批事件。
- **分享卡全表扫描**（Low）：`card._find` 遍历最近 500 场找一条，改为单行查询 `archive.find_match`。
- **赛事库 N+1**（Low）：每行单独查一次终局 payload，改为批量查询。
- **观战页在线人数不显示**（Low）：空状态隐藏人数后未恢复。
- **回放循环可叠加**（Low）：只 `cancelAnimationFrame`，已排队的 `setTimeout` 未清。
- **库恩扑克合法动作退化**：观察里的 `Your available actions are` 句式未被解析，
  `legal_moves` 只回格式提示，模型必然犯规。已补进两处解析器。

- **单场 token 预算**（ROADMAP 1.1 欠账）：`maxTotalTokens` 默认 60000，
  prompt+completion 累加、重试与流式请求一并计入；超限时整场写 `match.ended`，
  reason 为「token 预算用尽」，不再让免费额度被慢速耗尽。
- **契约漂移**（High）：schema 的 `action.kind` 只允许 ask/guess，而 runner 弃权时写
  `forfeit`；`contract.py` 的校验器从未接在写路径上，433 条测试全绿也发现不了。
  schema/zod/pydantic 三处补齐 `forfeit`，`EventLog.append`/`append_terminal` 落库前校验。
- **`codegen --check` 是假门禁**（High）：原先只判断生成物文件是否存在，
  schema 改了照样绿。改为逐项比对事件类型与 `action.kind` 枚举，人为回退后实测 exit=1。
- **预算终止时回合数报 0**（Low）：`play_with_budget` 原先把 `turns=0` 写进结果，
  日志看不出跑到第几手；改为记录实际完成回合数。
- **token 模式下分享链接打不开**（High）：`/share/{id}` 与 `/card.png` 都要求 Bearer，
  而社交平台爬虫带不了请求头，OG 预览 100% 返回 401。新增 `MELEE_PUBLIC_SHARE`（默认 on），
  只公开战报摘要与分享卡；`off` 可恢复鉴权。

### 性能

- 字体按字号缓存：30 帧高光渲染 335ms → 158ms。
- 分享卡单行查询、赛事库批量终局查询（见上）。

### 重构

- `run_season` 抽出 `_play_fixture`，圈复杂度 14 → 5；`radon` 全库超 10 的函数从 10 个降到 9 个，
  其中 5 个是测试函数。

### 界面（全部五个页面，三内核实测）

- **导播台缺 h1**：三内核审计都报「h1 数量 0」，补 visually-hidden 标题，读屏可用。
- **首页 KPI「赛制」显示 2**：取的是"已开过赛的赛制数"，实际可用 9 种；改为读 `/games` 的数量。
- **首页筛选条挤压搜索框**：9 个赛制 chips 与搜索框挤在同一 flex 行，搜索框被压成竖条；
  拆成独立 `.filter-bar`，移动端搜索与状态各占整行。
- **搜索无命中时提示错误**：原先直接复用"还没有比赛"，用户会以为赛事库空了；
  现在区分"没有命中"并给「清空搜索」按钮。
- **最近 14 天柱状图无日期轴**：14 根柱子读不出哪根是哪天；补首/中/末三个刻度，
  零值柱用低对比色与 3% 高度区分。
- **赛季页无赛季时永远「加载中…」**：`loadSeason()` 直接 return，积分榜与赛程停在占位文本；
  补 `renderNoSeason()` 明确空状态。
- **镜头显示英文枚举**：观战页直接显示 `wide`/`close`/`slowmo`；补 `shotLabel()` 中文映射，
  导播台的人工记录与「已切」提示同步中文化。
- **移动端顶栏挤成三行**：观战页工具栏 5 个控件在 360–390px 换行成 4 行（实测 171px 高）；
  包成 `.tools` 容器独占一行横向滚动，顶栏回到 3 行、无横向溢出。

### 验证

- **Redis 集成测试不再靠外部服务**：conftest 用 fakeredis 的 TcpFakeServer
  在进程内起 RESP 服务端并注入 `MELEE_TEST_REDIS_URL`，原先两条长期 skip 的用例
  现在真跑（广播解析、限流后端选择）。只剩 1 条 skip：`limits` 的 MovingWindow
  依赖 Lua `EVALSHA`，fakeredis 的 TCP 层未实现——原因写进 skip 消息，不伪装成通过。
- **新增第 9 道门禁：镜像静态校验**（`scripts/verify_dockerfile.py`）。
  本机只有 docker CLI、没有 daemon，无法 `docker build`；把 Dockerfile 每条指令
  翻成可执行断言：COPY 源存在、运行时 import 全在 requirements、入口可解析、
  最终 USER 非 root、HEALTHCHECK 路由存在、MELEE_DB 落在 /data、compose 挂载路径存在、
  match 不重复开 ports（否则前端同源请求会打错地址）。人为删掉 USER / 改错 COPY 源
  后实测 exit=1；并在文档里明确「这不等于镜像能构建，CI 的 docker job 才是判据」。
- **新增第 10 道门禁：浏览器 UI 审计**（`scripts/audit_ui.py`）。自己起临时服务，
  用 Playwright 三内核（chromium / firefox / webkit）跑 35 项/内核：
  页面无 pageerror、关键内容真的渲染、无横向溢出、h1/alt/按钮可读名、
  搜索与赛制筛选、拖动进回放、导播台真实切镜写库。
- Playwright 未安装时打印 `SKIP ... 不是通过`，不伪装成绿。

### 依赖

- `requirements.txt` 显式声明 `prometheus-client`（`api.py` 直接 import，原先靠传递依赖）。

### 文档

- README / README.en / STATUS / QUALITY / API / DEPLOY / services README / apps README
  全部对齐到实测值（479 passed、91.2% 行、81.6% 分支、九种赛制、53 条赛制契约测试、10 道门禁）。

## [1.0.1] — 2026-10-24

### 修复

- CI 冒烟脚本的两条断言：首页文案已改为「把 AI 对抗做成节目」，原 grep「转播台」不再命中；
  `recap` 的 `problems` 是紧凑 JSON，`grep` 需用 `-F` 否则 `[]` 被当作字符类。
- 产品行为无变化。

### 文档

- 新增 `docs/BENCHMARK.md`：7 维度 × 6 项目的完整对标矩阵与采集命令。
- 新增 `docs/assets/social-card.png`（1280×640）与生成脚本 `scripts/make_social_card.py`。
- `apps/web/README.md`、`services/match/README.md`、`services/match/DESIGN.md` 同步到五页结构与当前模块。

## [1.0.0] — 2026-10-24

v1.0 的目标是把项目从"能演示"推到"能对外展示"：补齐观众入口、分享、统计与运维缺口，
修掉真实模型联调暴露的判罚缺陷，把所有声明对齐到实测值。

### 新增

- **首页与赛事库**：`GET /archive`（分页、按赛制/状态筛选）+ 五页统一导航与设计系统。
- **全站统计**：`GET /stats`（比赛数、事件数、赛制分布、胜者榜、近 14 天活动、在线人数）。
- **分享能力**：`GET /matches/{id}/card.png` 生成 1200×630 PNG；`GET /share/{id}`
  输出带 OG / Twitter 标签的落地页；前端「分享」按钮优先走 Web Share API。
- **真实在线人数**：`GET /matches/{id}/presence`，读数来自广播后端的订阅计数。
- **赛季赛制**：`POST /seasons` 支持 `game` 字段，赛季内所有对局使用同一引擎；
  旧库自动 `ALTER TABLE` 补列。
- **赛季操作**：`GET /seasons` 列表、前端「新建赛季」「推进赛程」。
- **开赛面板**：首页可直接选赛制、改选手名、填种子、接入 BYOK 真实模型。
- **剧场模式**：观战页 `F` 键隐藏侧栏与控制区。
- **分享与连播**：终局卡新增「看战报」「下一场」。
- **截图与录屏脚本**：`scripts/capture_gallery.py`（12 张）、`scripts/record_walkthrough.py`（46 秒 mp4）。

### 安全

- **剪辑下载路径穿越**：`match_id` 参与文件路径拼接，`..` / 盘符 / 分隔符可读走 SQLite 主库与系统文件；现由 `_safe_match_id` 拒绝（400）。
- **SSRF 漏 CGNAT / ULA**：`100.64.0.0/10` 与 IPv6 `fc00::/7` 现在同样拒绝，阿里云元数据 `100.100.100.200` 单独列出。
- **token 模式下 `/metrics` 公开**：指标端点纳入鉴权。
- **缺 CSP**：新增 `Content-Security-Policy`。

### 修复

- **赛季并发跑同一 fixture**：`run_season` 加数据库级赛季锁，冲突返回 409；调度器遇到锁跳过。
- **终局事件 TOCTOU**：`EventLog.append_terminal` 用 `BEGIN IMMEDIATE` 把「查重 + 插入 + 标记 ended_at」放进一个事务。
- **`mark_ended` 非幂等**：改为 `COALESCE(ended_at, ?)`，重试不再把结束时间往后推。
- **`create_match` 用 `INSERT OR REPLACE`**：重跑同一场会抹掉 `ended_at`，已结束比赛变回"直播中"；改为 `INSERT OR IGNORE`。
- **worker 轮询线程遇异常即死**：`_loop` 加自愈，`claim` 撞锁不再让 4 个线程全部退出。
- **续租线程遇锁冲突即死**：`renew` 加 3 次重试，`renew_loop` 捕获异常后下周期继续。
- **失租者写 `complete`/`fail`**：改为只允许当前 `lease_owner` 更新，避免把别人正在跑的任务标成 done。
- **重试次数用尽的 running 任务永久卡住**：新增 `workqueue.reap()`，每次轮询前回收。
- **赛季 `results` 顺序不稳定**：读取按 `fixtures.round` 排序，OpenSkill 评分不再因 `match_id` 字典序而变。
- **同 id 重建赛季混入旧选手**：`persist(..., replace=True)` 先清 roster/fixtures/results。
- **配额先扣后校验**：参数校验通过后才扣；渲染在确认有可剪内容后才扣；`/seasons/{id}/run` 按场数扣。
- **`inlineWorker` 绕过 `MELEE_INLINE_WORKER=off`**：服务端配置优先。
- **非法 JSON / 非法 startAt 返回 500**：改为 400。
- **赛季 404 留下孤儿比赛**：先校验赛季再写库。
- **直播中生成的分享卡被永久缓存**：结束后重新生成。
- **代号：对手翻掉你最后一个词不判胜**：现在该队直接获胜。
- **Redis 广播异常抛进事件写入**：广播失败降级为告警，事件照常落库。
- **`quotaRemaining` 语义错误**：改名为 `rateRemaining`（它是每分钟限流余量，不是每日配额）。
- **TextArena 观察一次性队列**：`observe()` 读空后 `legal_moves` 退化为格式提示，
  真实模型两次犯规弃权。改为在 `init` / `apply` 时抓取并缓存观察。
- **裸动作被判犯规**：棋类模型只回 `[4]` / `[col 3]` / `[0 2]` 时，现按"与 legal_moves
  逐字符相同"接受；其余仍严格拒绝。
- **取石子动作枚举不全**：只给"每堆取 1 个"，现枚举每堆 `1..n`。
- **弃权局战报自检误报**：`perPlayer` 只从 `action.applied` 推导，胜者可能不在名单里；
  改为以 `match.created` 的参赛名单为准。
- **崩溃后比赛卡在"直播中"**：worker 重试时若重放状态已 `finished` 但缺 `match.ended`，
  自动补写终局事件并标记 `ended_at`。
- **终局事件重复**：`Runner._finish` 先查后写，任务重试不再产生两条 `match.ended`。
- **429/5xx 直接记犯规**：LLM 选手加有限退避重试（默认 2 次，0.8s / 1.6s）。
- **token 模式下 `/metrics` 公开**：指标端点纳入鉴权。
- **缺 CSP**：新增 `Content-Security-Policy`（同源脚本、内联样式、`frame-ancestors 'none'`）。
- **移动端布局**：`body` 固定高度导致选手卡被裁；`display:contents` 后卡片均分高度留白。
- **已结束比赛无限重连**：前端在收到 `match.ended` 或快照已结束时主动关闭 SSE。
- **导播台空列表**：从 URL 打开的比赛会补进左侧列表；事件数改用总数而非最近 12 条。
- **赛事库伪随机柱状图**：换成"本场事件数 / 本页最大值"的真实比例条。
- **胜者榜混入团队名**：`red` / `blue` 不再进个人胜者榜。

### 变更

- 前端从 `index.html` 单页拆为 `index.html`（首页）+ `watch.html`（观战）；
  `?match=` 旧链接自动跳转，不破坏已有书签。
- 页面渲染统一走 `paint.js`：首次绘制前清空静态占位，之后走 lit-html 增量。
- 观战页顶栏重排，`matchId` 输入框与按钮不再撑破 52px 高度。

### 文档

- 重写 README：入口、截图、能力表、BYOK、API、质量、对标、边界。
- 新增 `docs/ARCHITECTURE.md`、`docs/API.md`、`docs/QUALITY.md`、`docs/ROADMAP.md`。
- `docs/screenshots/README.md` 更新为 12 张新截图与复现命令。

### 移除

- 旧的 10 张截图（被 `capture_gallery.py` 重新生成的一组替代）。

## [0.9.0] — 2026-10-23

### 变更

- 用成熟库替换手写实现：`limits`（限流）、`itsdangerous`（票据）、
  `prometheus-fastapi-instrumentator`（指标）、`APScheduler`（调度）、
  `pydantic-settings`（配置）、`lit-html`（模板）。
- worker 支持并发（默认 4 线程），慢对局不再阻塞新场次。

### 修复

- worker 长任务不续租导致同一场被两个副本重跑（出现两条 `match.ended`）。

## [0.8.0] — 2026-10-22

### 新增

- Dockerfile / compose / 健康检查 / Prometheus 指标。
- 许可证台账（NOTICE）与 `check_licenses.py`。
- GitHub Actions：test + docker 两个 job。

### 修复

- 存储型 XSS（选手名未转义）。
- `X-Forwarded-For` 轮换绕过限流。
- SQLite 并发写 `database is locked`。
- 管理接口未鉴权且回显 API Key。
- 视频下载无鉴权（改为媒体票据）。
- SSE 假直播（事件要等 15s 心跳才到）。
- 棋类零解说零镜头；代号战报自检恒失败；高光面板硬编码二十问语义。

## [0.7.0] — 2026-10-21

### 新增

- 赛制从 1 扩到 6：自研代号（4 人隐藏信息）+ TextArena 井字棋/四子棋/黑白棋/取石子。
- 赛季：OpenSkill 积分、循环赛程、宿敌。
- 赛程到点开赛（`scheduled_at`）。
- 前端按 `gameKind` 切换中央面板（二十问 / 代号 / 棋盘 / 堆条）。
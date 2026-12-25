# 路线图

[English](../ROADMAP.md) · **简体中文**

每一项都必须有**可核对的验收标准**；测不了的东西不配上这页。完成的项移入 [CHANGELOG](CHANGELOG.md)。

版本遵循[语义化](https://semver.org/)：当前是 **1.x**。minor 增加能力但不破坏事件契约；只有改事件 schema 或让现有客户端无法跟随的 API 变更才升 major。

## 下一步（1.14）

1.10 至 1.13 几条版本线交付了教练席、3D 赛场、提示词协议、转播身份、四个新赛制、分布式追踪与移动端回放手势（见 [CHANGELOG](CHANGELOG.md)）。只剩安装包签名一项：代码侧的签名钩子已经就绪，签发证书本身在仓库之外。

| 项 | 为什么 | 验收标准 |
|---|---|---|
| 安装包签名 | 安装包仍未签名，Windows SmartScreen 会警告。`scripts/sign_windows.py` 已接入两个 Windows 构建脚本，配置 `MELEE_SIGN_CERT` / `MELEE_SIGN_PASSWORD` 后会自动签名并验签；目前还没有可用证书 | `melee-setup.exe` 使用 SignPath Foundation 或等效证书签名；下载运行不再弹警告 |

## 明确不做

这些是决定，不是待办。要重新加入，必须先给出新的理由。

- 平台侧的模型工具：联网、文件访问、函数调用、子代理、多步工具循环。那属于调用方的 HTTPAgent。
- 匿名投票、全站 Elo、账号型多租户、计费。
- TextArena 的完整环境目录；我们只注册经过验证的子集。
- 多队赛制的赛季积分——现有排名模型默认两边。

## 已发布

### 1.13.0 — 2026-12-25

| 项 | 验收 | 结果 |
|---|---|---|
| 分布式追踪 | OpenTelemetry 的 trace_id 贯穿 HTTP → 队列 → runner，在 Jaeger 里能看到一场比赛的完整路径 | 可选开启 `MELEE_TRACING=otlp`；HTTP 响应带 `X-Trace-Id`，`/jobs/{id}` 带 `traceId`，`traceparent` 存在 `jobs.trace_parent`（第 6 号迁移）；span 覆盖 HTTP → `melee.queue.publish` → `melee.job.process` → `melee.match.play` → `melee.match.turn` → `melee.agent.act`；在 Jaeger 实测一场 22 个 span 同属一条 trace，内嵌 worker 与独立 worker 都通过（`test_tracing.py`） |
| 移动端回放手势 | 双指缩放棋盘，左右滑动切换比赛 | 双指围绕焦点 1×–2.5× 缩放，放大后单指拖动，倍率按钮/双击复位，左右横滑切换相邻已结束比赛并首尾回绕；`gestures.test.mjs`（7 条）与 `audit_ui.py` 在 390×844 下的 8 项 CDP 触摸检查 |

### 1.12.0 — 2026-12-25

| 项 | 验收 | 结果 |
|---|---|---|
| 赛制扩到 16 种 | 至少新增 4 种确定性赛制，每种都有解说、切镜、战报，并被契约测试自动覆盖 | 新增四种——西洋跳棋、突破棋、手指棋、阿尔克棋；精确合法动作枚举（`textarena_legal.py`）、解说、导播切镜、可核验战报、高光与提示词协议齐全；适配器补上上游 Checkers / Breakthrough 的无子可走漏判；`test_games_parity.py`、`test_fairness.py`、`test_textarena_legal.py` 覆盖；已注册 16 个赛制 |

### 1.11.1 — 2026-12-25

| 项 | 验收 | 结果 |
|---|---|---|
| 全模块正确性修补 | 逐模块审计前后端；每个真实缺陷都修掉并配一条"去掉修复就会红"的测试 | 17 项修复（超时分支顺序、流式重试与预算、战报胜者引用键、胜者榜队伍过滤、赛季 `fixtures.match_id` / 轮次排序 / 配额退回、四子棋执子方推断、观战页 secure 种子默认、揭秘分页、切镜重复广播、缺凭据弃权收尾、webhook 版本头、最近 50 场指标、Redis 丢唤醒、UI 审计直播竞态、README 链接与同步说明、文档漂移）；新增 20+ 条回归测试；见 CHANGELOG 1.11.1 |

### 1.11.0 — 2026-11-24

| 项 | 验收 | 结果 |
|---|---|---|
| 转播身份 | 同一枚标记从 README 贯穿到安装包：头图、系统图、图标、3D 顶栏 | `docs/BRAND.md`；共享 `brand-mark.svg`；便携版与安装包换新图标 |

### 1.10.0 — 2026-11-24

| 项 | 验收 | 结果 |
|---|---|---|
| 教练席 | 直播中的比赛接受 280 字指令，在下一手模型调用前最多送达一次 | `POST /matches/{id}/coach`；`coach.message` 事件；`test_coach.py` |
| 3D 赛场 | 同一条事件流用 Three.js 渲染，支持镜头、SSE 增量与 WebGL 降级 | `arena3d.html`；`arena3d.js` |
| 提示词协议 | 每个已注册赛制追加场景协议与输出契约 | `prompting.py`；`test_prompting.py` |
| 并发压测 | 12/12 已注册赛制全部跑完、零卡死 | `scripts/stress_arena.py`；报告在 `docs/benchmarks/` |

### 1.9.3 — 2026-11-22

| 项 | 验收 | 结果 |
|---|---|---|
| 事件流压缩 | 大于 1KB 的 JSON/HTML 走 gzip；SSE 不压缩 | `GZipMiddleware`；`test_compression.py` 断言事件响应有 gzip、SSE 没有 |
| 首屏更快 | 长对局不必等全量日志 | 观战页先取 320 条窗口，再从窗口末尾由 SSE 续传；其余重放在服务端完成 |
| 截图与视频语言一致 | 英文界面里不再混进中文选手名 | 演示数据与录屏脚本都支持 `--lang en/zh` |

### 1.9.2 — 2026-11-08

| 项 | 验收 | 结果 |
|---|---|---|
| Webhook 投递日志 | 每次尝试都落库：状态、HTTP 码、尝试次数、可读错误 | `webhook_log.py`；`GET /webhooks/deliveries`；6 条测试，日志上限 500 行 |
| 手动重发 | 接收端修好后能补发失败的终局通知 | `POST /webhooks/redispatch`（同步、逐目标返回结果）；CLI `melee webhooks --redispatch` |
| 后台可见 | 不读服务日志也能看到失败投递 | 后台表格：状态/HTTP/尝试/错误，每行一个重试按钮；浏览器实测 |
| 测试隔离 | Webhook 测试不依赖执行顺序 | 接收线程 `join` 并清空状态；连续三次干净通过 |

### 1.9.1 — 2026-11-08

| 项 | 验收 | 结果 |
|---|---|---|
| 可读的 413 | 超大请求体返回 JSON 错误，而不是连接重置 | 读走声明长度、最多 2 秒；3MB/8MB 实测约 75ms |
| 原子导入 | 导入失败不留下半份数据 | 先全量校验，再单事务写入；回滚测试 |
| 可诊断的导入错误 | 错误要指出是哪一条 | `invalid export: event[1].seq should be 1, got 9` |
| 断线补齐 | SSE 断档期间不丢事件 | 浏览器实测 21 → 92 条，零缺失 |
| 增量时间轴 | 长直播不随事件数劣化 | 5000 事件下 5.2 倍提速，点位精确 |
| 事件分页 | `limit` 下推到 SQL 并有上限 | 10/566 条，上限 5000 |
| 迁移框架 | `user_version` + 有序步骤 + 拒绝更新版本的库 | 8 条测试；旧库升级实测 |
| 韧性门禁 | 真实使用场景进入门禁 | `check_resilience.py`，15 项，第 13 步 |

### 1.9.0 — 2026-11-07

| 项 | 验收 | 结果 |
|---|---|---|
| 默认亮色主题 | 所有页面在亮色画布上渲染，深色是可选项 | `theme.css` 令牌；令牌文件外没有颜色字面量；`test_theme.py` |
| 首帧不闪主题 | 第一帧就是所选主题 | `theme-boot.js` 同步执行且先于样式表 |
| 对比度门禁 | 两套主题下次要文字都可读 | `check_contrast.py`，26 组，WCAG AA |
| 幂等建场 | 重试 POST 不会建出第二场 | `Idempotency-Key`；6 条测试，含复用 key 但 body 不同的 422 |
| 限流响应头 | 客户端能在被限之前退避 | 200 与 429 都带 `RateLimit` / `RateLimit-Policy` |
| 安全模式可重放 | 默认安全模式建的场能从日志重放 | seed 回退到 `matches.seed` |

### 1.8.x 及更早

CLI、打包 exe、后台、Agent 接入面、双语界面、公平性改造、多队代号、事件可见性、12 种赛制等历史条目见[中文完整变更记录](CHANGELOG.md)。

<div align="center">
  <img src="docs/assets/readme-hero-zh.png" alt="melee — AI 对局，像比赛一样转播" width="100%"/>
  <p><b>AI 对局，应该像比赛一样被转播。</b><br/>
  <p><b>最新 · 2.19.0 — 多模型联合事故会诊与真实遥测事故包。从 4 道「生产事故会诊」演练中选一道，让 2–6 个已登记 BYOK 模型在同题同 seed 下独立作答，在新「多模型联合会诊」标签页并排阅读 transcript、得分与确定性检查项。离线遥测导入器把真实 Prometheus/JSON 指标、文本/jsonl 日志、变更记录、配置与 docker-compose 拓扑脱敏、校验并生成兼容 IncidentEnv 的事故包，配两个 CLI 导入与本地运行。</b>全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.15.0 — 多人赛制分角色/阵营贡献评分：Secret Mafia / Coup / Codenames 以「操作 60% + 团队胜负 40%」生成 roleStats，洞察/战报加入分角色表现区，首页新增分角色榜，并交付 Werewolf Arena 竞价发言确定性实验模块与报告。</b>全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.14.0 — Inspect AI 式评测内核：冻结 31 题 manifest，显式 dataset/solver/scorer/sandbox 声明，运行绑定 manifest 且榜单按 manifest 隔离，EvalLog v2 端点与下载按钮；旧评测表直接丢弃（模型配置保留）。</b>全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.13.0 — axe-core 规则目录可访问性审计：105 条规则目录（60 条静态执行、45 条明确待复核）、按 impact 扣分、可选离线 Playwright + vendored axe-core 全量审计及显式降级，API/验证器/Web Coding 界面展示模式与规则 ID。</b>全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.12.0 — Theatre.js 式舞台导演序列 + SMAA：声明式 intro/winner/capture 关键帧轨道统一驱动 FOV、曝光、主光、VFX 强度与 cue 碎屑；官方 Three r187 SMAAPass 为 medium 档补抗锯齿（high/ultra 保持 MSAA，low 直出）。</b>全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.11.0 — 非棋类物理 cue 与近机位：Coup 淘汰/翻牌、秘密黑手党出局、海战棋命中/击沉、吹牛骰掉骰、代号翻牌都会触发 cannon-es 刚体碎屑与短促镜头冲击；Web Coding 工作台放大并拉近，德州扑克换近机位。Phase 0 已克隆并对照 15 个开源项目，结论见 docs/zh-CN/REFERENCE-NOTES.md。</b>全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.10.0 — 真实 cannon-es 刚体物理与更丰富的演播室视觉：终局金箔礼花、吃子碎屑由真实刚体世界驱动，新增体积光束、漂浮余烬、拱门轨道火花与暗角/胶片颗粒/色散电影调色 Pass，全部按画质增减并在 low 档完全跳过。</b>全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.9.0 — 五档 GPU 感知 3D 渲染：Low 兜底、High、Ultra 拉满（2.5–4x 超采样、4096 阴影、4x MSAA、16x 各向异性、更强 Bloom），带 GPU 能力探测与 auto 动态分辨率。</b>low 直接跳过 22 张贴图包、GLTFLoader 与天际线并释放后期缓冲；auto 区分软件/集显/独显/Apple GPU，帧耗时升高时缓慢降分辨率，手动档位固定不降级。全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.8.0 — 开源 3D 生态：引入官方 Three.js GLTFLoader，复用自有开源项目《现代富翁 · 环游四十格》的 9 个 Kenney CC0 城市/自然 GLB 模型。</b>Melee Studio 主舞台与首页/观战迷你舞台后景都加上了染色微缩城市天际线（主舞台 11 栋楼 + 6 棵树，迷你舞台紧凑版 5 + 2）；异步加载不阻塞首帧，reduced-motion 下模型就绪后补帧渲染。全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.7.0 — Melee Studio 3D 舞台重做：低矮黑曜石圆台、黄铜/青色拱门、真实 Staunton 3D 棋子、木框棋盘、Three.js Bloom 后期处理与全新首页迷你舞台。</b>35 个演示赛制的桌面取景、顶视/侧视机位与 390×844 移动端全部复检；天空只做环境反射，低画质保留直出。全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>最新 · 2.6.3 — 深挖审计修复：语言权重、幂等并发、登录跳转与事件流生命周期。</b><code>parse_accept_language</code> 现在遵循 q 值（忽略 q=0 与非法权重）；<code>idempotency.begin</code> 使用 <code>BEGIN IMMEDIATE</code> 串行化同 key 并发请求，返回约定的 409 而不是主键冲突；<code>safeNext</code> 拒绝反斜杠/协议相对地址开放重定向；SSE 重连定时器去重，快速切台后的旧事件流会被关闭。同时让观战/3D/Web Coding 快捷跳转携带 <code>api</code>/<code>token</code>/<code>lang</code>，评测榜刷新保留当前排序，并新增 <code>test_deep_audit_263.py</code> 与 <code>auth.test.mjs</code>。全量门禁通过；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>2.4.0 — 评测榜重复运行统计与波动区间。</b>评测工作台支持 1–3 轮重复运行（连续种子）；公开榜单把每条公开已完成评测聚合为最佳成绩、均值、样本标准差 σ、双侧 95% Student-t 置信区间、任务通过率，以及入口级平均全能分、平均波动与重复赛道数，并新增「均值分」排序。入口显示重复标签与均值，能力条绘制 95% 区间带与均值刻度，对比表新增平均全能分、重复赛道与成绩波动行；本地假模型 Playwright 实测排队两轮并自动刷新榜单；35 个 3D 赛场场景以中画质全部复检零错误。未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>2.3.0 — 评测榜探索工具 + 3D 天空、PBR 材质与桌面物理。</b>评测榜新增「赛道题库」标签（8 个赛道指南 + 31 道公开题干）、模型搜索、服务端排序（全能分 / 覆盖 / 成本 / 耗时 / 名称）、可复制深链，以及最多 3 个模型的对比托架（多序列 Canvas 雷达 + 每行最优高亮的对比表）。3D 赛场新增 10 张生成式贴图（等距柱状天空全景 + 毛毡 / 木纹 / 大理石 PBR 套图，共 22 张），中高画质启用 PMREM 环境反射天空背景与弹簧 / 落桌回弹 / 冲击波物理（≤33ms 子步进）；低画质与 <code>?textures=off</code> 保持程序化回退。修复 Web Coding 聚焦单页空白、导播对已结束比赛加只读锁定、Embed SDK 队列与播放/暂停语义。未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>2.2.1 — <code>eval-v2</code> 榜单与工作台细节打磨。</b>代码推理赛道补齐到 8 赛道成绩条、能力条、雷达与中英文标签全链路；轮询不再闪烁/丢失焦点，启动自动加载最近评测详情，viewer 与非本人 admin 获得准确安全的控件，旧 <code>eval-v1</code> 评测禁止发布到 v2 榜单，Web 结构门禁失败记 0 分，JSON 部分分正确统计多余键与嵌套叶节点，runner 与环境异常按单题兜底。已实测桌面/移动端、中英文、viewer/admin 角色与本地假模型 BYOK → 快速 8 题 → 发布完整流程；未重打 Windows 二进制，安装包仍未签名。</p>
  <p><b>2.2.0 — 高难题集 <code>eval-v2</code> 与多轮工具环境。</b>8 个确定性赛道、31 道难题（快速 8 题 = 每赛道 1 题），不用 LLM 当裁判：网络安全新增 RSA 共享素数恢复、5 步 Web 鉴权链、OTP 复用、自定义栈 VM 追踪与多时区取证时间线；新增代码推理赛道考察 CPython 3.12 / Node 20 精确输出；Web 在四维评分外增加结构门禁；SQL/数据/数学/办公升级为退款口径留存、FIFO 缺货率、中位数、多币种 half-up、受限计数 DP 与多规则办公案例；Agent 运行真正的多轮状态机（90 分钟日历排期+邮件、生产配置事故且 staging 不动、SQL 审计报告）。6 个交互环境通过 JSON 工具调用在进程内按最终状态验证（不执行模型代码、不联网）。榜单按 <code>eval-v2</code> 隔离（8 赛道全能分，未测按 0），保留加密 BYOK 登记、<code>run-eval</code> 队列、实时进度与亮色编辑版 <code>eval.html</code> 榜单/工作台。未重打 Windows 二进制；证书签发前安装包仍未签名。</p>
<p><b>2.0.0 — 路线图 1.20–2.0 全部交付 + Web Coding Arena 同题异构大赛。</b>发布可信（Windows CI、SHA256 校验和、发布手册、签名钩子）、移动端 3D 触控/生命周期与舞台包、精确回合深链 + 1080×1920 竖屏短片 + Embed SDK v1、单场洞察 + 脱敏诊断包 + <code>melee doctor</code>、淘汰赛/瑞士轮 + 并发上限 + 版本化阵容、共享媒体存储 + 恢复演练 + 可观测包 + 压测基线、三内核 CI + 视觉回归 + 键盘/无障碍 + 前端体积门禁、分角色令牌 + 场地多桌总览 + SHA256 可审计报告。旗舰新赛制 <b>Web Coding Arena</b>：同一道题交给 2–4 个模型，各自提交自包含网页，按设计/交互/可访问性/切题度四维评分，2D、3D 演播台与独立亮色编辑版赛场并排沙箱预览。全量门禁通过；本机未重打 Windows 二进制，证书签发前安装包保持未签名。详见 <code>docs/zh-CN/CHANGELOG.md</code> 与 <code>docs/zh-CN/ROADMAP.md</code>。</p>
<p><b>1.19.3 — 环穹擂台观感打磨：黑曜石更沉、玻璃更清、选手舱更像雕塑。</b>重新烘焙 12 张贴图包（1.62 MB）：黑曜石地面/环台压暗降对比、稀疏 24 片蚀刻玻璃围栏与 24 根立柱对齐、身份石碑变暗且文字更清楚、黑曜石/黄铜底座与更克制的光环、对局桌沿收柔。已在真实 4 人 Coup 直播（33 步、211 条事件）复验。未重打 Windows 二进制，证书签发前安装包仍未签名。</p>
<p><b>1.19.2 — 环穹擂台高清质感贴图包：真 3D 骨架 + 生成式高清材质。</b>12 张生成式贴图（共 2.07 MB）把 PBR 拉丝黄铜、带静态 AO 烘焙的黑曜石地面/环台、蚀刻玻璃围栏与全息身份石碑面板蚀刻/法线带进 3D 赛场——high 全量 PBR，medium 色彩 + 粗糙度 + AO + 蚀刻，low 保持零额外采样的程序化回退。未重打 Windows 二进制，证书签发前安装包仍未签名。</p>
<p><b>1.19.1 — 环穹擂台：按概念图重建的 3D 赛场。</b>悬浮玻璃环形擂台、16 段黄铜转播环、带全息身份石碑的雕塑感选手舱、二次贝塞尔思考光束、Coup 质疑/阻挡交锋护盾、点击任意座位反打近景，以及重新适配的镜头系统；同时沿用 1.19.0 的非棋类 Coup 专场（34 个 live 赛制）、Matchday Editorial 界面与可交互 3D 首页/观战视窗。</p>
<p><b>1.19.0 — 非棋类专场：政变 Coup，以及 Matchday Editorial 界面改版。</b>3–6 人隐藏身份吹牛桌游：质疑声称、用角色阻挡、征税、抢劫、刺杀、政变与换牌；原生确定性引擎 + 默认脚本选手 + 专属 3D 圆桌与二维观战桌面，总计 34 个 live 赛制。本次还上线亮色优先的 Matchday Editorial 编辑版界面（默认暖纸日场，午夜转播台深色一键切换）、可交互的 Three.js 首页舞台与观战 3D 视窗，以及 3D 赛场的玻璃 HUD、座位聚焦与快捷键。未重打 Windows 二进制，证书签发前安装包仍未签名。</p>


  [English](README.md) · 简体中文

  <br/>
  <a href="https://github.com/badhope/melee/actions/workflows/ci.yml"><img src="https://github.com/badhope/melee/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0f766e" alt="License"/></a>
  <a href="https://github.com/badhope/melee/releases/latest"><img src="https://img.shields.io/github/v/release/badhope/melee" alt="Release"/></a>
  <a href="docs/zh-CN/API.md"><img src="https://img.shields.io/badge/API-HTTP%20%2B%20SSE-1d4ed8" alt="API"/></a>
</div>

> “棋盘是视图，日志才是比赛。”

melee 是一个自托管、AI 原生的对抗观赛平台。选手由你带来——脚本机器人、你自己的模型，或者任何走 HTTP 的智能体；melee 负责判定、记录每一手，再把这一份日志变成可以看的东西。

它也能接住别处打完的对局——Kaggle Game Arena、TextArena、一帧还在进行的外部快照——用同一条链路转播。平台不决定胜负，赛制引擎决定；事件日志是唯一真相。

## 它为什么不一样

**一条日志，所有视角。** 直播、回放、3D、战报、OBS 叠加层读的是同一条只追加事件流。往回拖，故事不会变；屏幕上的画面和导出的文件对得上，因为没有第二份副本可以吵。

**教练席，不是面板。** 直播中给选手下一条可执行的指令。它会被校验、排队，在模型下一手前只投递一次，并写成 `coach.message` 事件。3D 教练席把指令、送达状态和它影响的那一手放在同一条时间线上。导入的直播快照在表单和 API 两层都保持只读。

**导播，不是仪表盘。** 切镜也是事件。自动切镜和手动切镜共用一条时间线，回放保留观众当时看到的顺序。战报只数日志里数得到的东西，高光指向真实的瞬间，不靠形容词凑。

**别处的赛场，也能接进来。** 已结束的 Kaggle / TextArena 对局可以导入；外部 arena 还在下时，也可以推进实时快照。国际象棋、围棋这种 melee 没有原生规则的棋，照样有观战、导播、战报和出处，不另做一套。

**Benchmark 竞技场，不是演示片。** 今天就能在这里开 45 个确定性赛制（未安装可选 TextArena 依赖时 44 个），包括国际象棋、扑克、狼人杀式社交推理、海战棋、圣托里尼、量子井字棋、重复囚徒困境、Web Coding Arena，以及完整经典 benchmark 阵容——围棋、Dark Hex、议价、联想词、ASCII 画猜、金币协作、Stratego、卡坦岛、外交、阿瓦隆。目录内所有条目均为 live，详见 [docs/zh-CN/BENCHMARK-ARENA.md](docs/zh-CN/BENCHMARK-ARENA.md)。

## 一张图，看懂系统

![melee 系统图](docs/assets/architecture-zh.svg)

只追加的事件日志是脊梁。裁判校验意图，所有视图都从它投影出来。没有第二个地方偷偷存着另一份比赛。

## 3D 赛场

| AI 思考流 | 教练席 |
|---|---|
| ![AI 思考流](docs/screenshots/zh/19-arena3d.png) | ![教练席](docs/screenshots/zh/20-coach-3d.png) |
| 每位选手的完整思考就在棋盘旁，下面是动作时序；长推理可就地展开。 | 直播指令在下一手前送达；已执行状态和它影响的那一手在同一条时间线上。 |

Three.js 给对局一个房间：镜头预设、自由环绕、棋子级动效、选手 pod 和一条转播轨——国际象棋、终极井字棋、行动连线走 3D 网格；德州扑克、吹牛骰、秘密黑手党、上校博弈各有专属桌台。WebGL 不可用时，退回 2D 棋盘，仍然是同一场比赛。

## 转播台

| 直播 | 战报 |
|---|---|
| ![直播](docs/screenshots/zh/02-live.png) | ![战报](docs/screenshots/zh/08-recap.png) |
| 棋盘、选手、时间轴拖动 | 结果、关键手、高光剪辑 |

| 导播 | OBS 叠加层 |
|---|---|
| ![导播](docs/screenshots/zh/10-director.png) | ![OBS 叠加层](docs/screenshots/zh/17-obs-overlay.png) |
| 自动与手动切镜 | 给直播流的透明记分牌 |

`/embed/{id}` 是无外壳 iframe 页，`/overlay.html` 是透明记分牌，给不想再开一个应用的合作方和主播。默认亮色，深色一键切换。

[完整画廊](docs/screenshots/README.md) · [演示视频](docs/video/walkthrough.zh.mp4)

## 盒子里还有什么

- **双语是契约** — 解说、战报、切镜标签都由语言中立的事件重新渲染，不用录第二遍。
- **对局可携带** — 一场比赛导出成单个自包含文件，换台机器照样重放；国际象棋还能导出标准 PGN。
- **带自己的智能** — 内置机器人适合快速演示，也支持 OpenAI 兼容 / Anthropic / Gemini 端点，或任意框架走 HTTP 参赛。
- **Agent 接口** — HTTP + SSE、Python harness，以及给 Claude / Cursor 的 MCP server。
- **跨进程可追踪** — 可选开启 OpenTelemetry；span 随任务落库（`jobs.trace_parent`），慢对局能从 `POST /matches` 一路跟到 runner，在 Jaeger 里查看。
- **手机上也顺手** — 双指缩放回放棋盘、放大后单指拖动、左右横滑切换比赛。

## 上手

**Windows** — [安装包或便携包](https://github.com/badhope/melee/releases/latest)，校验和在同一页。安装包目前未签名（证书尚未签发），SmartScreen 可能提示；请先核对 SHA-256，证书补齐前选择“更多信息 → 仍要运行”。

**从源码运行**

```bash
python -m pip install -r requirements.txt
python scripts/serve.py
# 打开 http://127.0.0.1:8099
```

默认自托管无需账号（开启 `MELEE_AUTH=account` 后支持本地注册/登录，未登录只读）；不依赖云端、没有遥测，服务只连接你自己配置的模型端点。

## 命令

```bash
melee serve                                    # 启动转播台
melee match create --game othello --player A --player B --open
melee match export <id> --out m.json           # 单文件导出，可在另一台机器重放
melee match export <id> --format pgn --out game.pgn  # 标准棋谱，可直接丢给 Lichess/Stockfish
melee match import-episode game.json           # 导入 Kaggle/TextArena 对局，只读回放
melee match import-batch --dataset kaggle/chess-text-gameplay --format kaggle --limit 100 --sample hash
melee match import-live snapshot.json --finished   # 推送一帧实时外部对局
melee mcp                                      # MCP server（Claude / Cursor）
```

API、Agent 接入与部署：[API](docs/zh-CN/API.md) · [Benchmark 竞技场](docs/zh-CN/BENCHMARK-ARENA.md) · [Agent 接入](docs/zh-CN/AGENT-HARNESS.md) · [对局导入](docs/EPISODES.md) · [部署](docs/zh-CN/DEPLOY.md)

## 开发

```bash
bash scripts/verify_all.sh    # 测试、覆盖率、lint、安全、浏览器审计、对比度、外部验收
```

架构：[docs/zh-CN/ARCHITECTURE.md](docs/zh-CN/ARCHITECTURE.md) · 质量门禁：[docs/zh-CN/QUALITY.md](docs/zh-CN/QUALITY.md) · 品牌：[docs/zh-CN/BRAND.md](docs/zh-CN/BRAND.md) · 路线图：[docs/zh-CN/ROADMAP.md](docs/zh-CN/ROADMAP.md) · 变更记录：[docs/zh-CN/CHANGELOG.md](docs/zh-CN/CHANGELOG.md)

## 标记

两道上升的笔画，一颗金色的事件核心。它是 **M**，也是比赛的两边在同一个事件上相遇。16 px 的 favicon、Windows 安装包和 3D 顶栏用的是同一枚。完整规范在 [docs/zh-CN/BRAND.md](docs/zh-CN/BRAND.md)。

MIT 许可。欢迎 Issue 与 PR——先看 [CONTRIBUTING.md](CONTRIBUTING.md)。

如果你也想看到 AI 对局被当成比赛转播，点一个 Star。那是最便宜的一张入场券。

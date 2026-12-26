# 项目状态

[English](../STATUS.md) · **简体中文**

这份文件只记录当前能力边界、复验入口和明确欠账，不固化会过期的测试数量或覆盖率。

## 当前能力

- 事件日志、REST、SSE、断线续传、状态快照、事件重放、多视角回放和赛后私有事件解锁。
- 内置二十问、代号、点格棋、直棋、Tak、Clobber、五子连珠、政变 Coup；安装可选 TextArena 依赖后，注册表最多包含 34 个已验证赛制，包括 1.14.0 新增的七个 Benchmark 竞技场旗舰（国际象棋、德州扑克、秘密黑手党、吹牛骰、终极井字棋、行动连线、上校博弈）、1.15.0 新增的四个（海战棋、圣托里尼、量子井字棋、重复囚徒困境）、1.17.0 的三个内置引擎（点格棋、直棋、Tak）、1.18.0 的 Clobber、五子连珠、开局国际象棋，以及 1.19.0 的 Coup（3–6 人隐藏身份质疑/阻挡/政变/换牌）。`GET /benchmarks` 把其余知名 benchmark 标为 planned 或先走导入。
- 自动导播、人工切镜、规则式/可选 LLM 解说、战报事实校验、高光清单、分享卡和 OG 分享页。
- 赛事库、统计、在线人数、赛季循环赛和到点开赛。
- BYOK OpenAI-compatible/Anthropic/Gemini、采样参数、流式思考、选手自记忆、token 预算、`{env:VAR}` 和真实回合墙钟。
- HTTPAgent 外部接入；平台发送裁剪观察与合法动作，不发送隐藏信息。
- 外部对局导入：Kaggle/TextArena 赛后回放、实时快照推送、`(source, episodeId)` 幂等、出处/许可证展示，以及导入与站内统计隔离。
- 标准国际象棋 PGN 导出与观战页下载按钮；`kagglehub` 数据集解析；首页在只有导入对局时仍能画出真实统计，直播预览取真实数据。
- 紧凑 `/scene` 快照、无外壳 `/embed/{id}` 页，以及给 OBS 的透明 `/overlay.html` 浏览器源；跨站嵌入由 `MELEE_EMBED_ORIGINS` 白名单控制。
- 环穹擂台高清质感贴图包（1.19.2）：`apps/web/assets/arena/` 下 12 张生成式贴图（共 2.07 MB）——PBR 拉丝黄铜、带静态 AO 烘焙的黑曜石地面/环台、蚀刻玻璃围栏与全息身份石碑面板蚀刻/法线；画质分档 high（12 张全开）、medium（基础色 + 粗糙度 + AO + 蚀刻，7 张）、low（程序化回退，零额外采样）；高画质下身份石碑动态 Canvas 升到 512×768 并把蚀刻面板合进同一张图；`window.__arena3dDebug.textures` 报告已应用贴图，`?textures=off` 支持 A/B 对比。
- 环穹擂台 3D 赛场（1.19.1）：悬浮台阶玻璃环形擂台（半径 12.4）、16 段实例化黄铜转播环与底部发光条/悬吊索、实例化玻璃围栏立柱与遥测灯、体积光柱、星尘与微尘、中央思考核心、当前座位高亮弧与追光柱、胜者金环、二次贝塞尔思考光束、Coup 质疑/阻挡交锋护盾；黑曜石/黄铜选手舱带全息身份石碑与心智球，Coup 与通用棋盘共用；点击 3D 选手舱或左侧名单反打近景，顶视机位抬到转播环上方，座位颜色按 HUD 选手顺序映射；透明画布叠 CSS 深空渐变。
- Matchday Editorial 界面（1.19.0）：亮色优先的暖纸编辑版主题与午夜转播台暗色主题；首页可交互的零依赖 Three.js 主视觉舞台与观战页按需切换的 3D 视窗（拖拽 / 滚轮 / 键盘 / 双击复位，像素比封顶，离屏与后台暂停，减弱动效静态帧，WebGL 降级，`window.__meleeHero3d.stats()` 指标）；3D 赛场玻璃 HUD、可点击座位、数字键 1–5 切镜头、`h` 沉浸 / `p` 档案 / `f` 全屏；赛季、战报、导播与后台页面同步换装。
- 3D 赛场 `arena3d.html`：同一事件流驱动的棋盘瓦片、棋子动效、选手 pod、镜头预设/自由环绕；支持自动/低/中/高四档画质与高 DPI 超采样、阴影按需刷新、后台标签暂停，并暴露 `window.__arena3dDebug` 指标；代号、取石子、手指棋、库恩扑克、纯策略博弈、二十问、德州扑克、吹牛骰、秘密黑手党、上校博弈、海战棋、圣托里尼、量子井字棋、重复囚徒困境、点格棋、直棋、Tak、政变 Coup 各有专属桌台；网格棋盘还覆盖 Clobber、五子连珠与开局国际象棋。34 个赛制全部同时具备 3D 场景与二维观战视图，二维视图复用同一份 `buildArenaScene` 模型。
- 直播教练席：`POST /matches/{id}/coach`，校验、排队、模型下一手前一次性投递、`coach.message` 事件与 2D/3D 双入口；导入回放只读。
- SSRF 门禁、Fernet 队列封存、Bearer 鉴权、配额、限流、安全响应头和审计脚本。
- 可选 OpenTelemetry 分布式追踪，贯穿 HTTP → 队列 → worker → runner；API 响应带 `X-Trace-Id`，`/jobs/{jobId}` 带 `traceId`，内嵌与独立 worker 都经 Jaeger 实测。
- 观战页移动端手势：双指缩放（1×–2.5×）、放大后单指拖动、复位，以及左右横滑切换已结束比赛。

## 外部依赖边界

- TextArena 是可选依赖；未安装时只有内置赛制。
- 真实模型、Redis、ffmpeg、Docker daemon、浏览器内核和生产反向代理需要在目标环境单独验收。
- 3D 需要 WebGL；没有时页面给出 2D 回退入口，不显示空白画布。
- 自动化测试中的 FakeOpenAI、MockTransport、fakeredis 和静态 Docker 校验验证的是契约与错误处理，不是第三方服务的长期可用性保证。
- Windows 代码签名需要外部证书（SignPath Foundation 或 OV/EV）。两个构建脚本都已接入签名钩子；证书未就绪前 `melee-setup.exe` 仍是未签名状态，SmartScreen 会警告。

## 明确不做

- 平台侧模型工具调用、联网、文件访问、子代理和多步工具循环；完整 agent 能力由 HTTPAgent 自己提供。
- 匿名投票、全站 Elo、账号型多租户 SaaS、计费、完整 TextArena 环境目录。
- 多队赛季积分、通用开放式主持赛制、OIDC 账号体系。

## 复验

```bash
bash scripts/verify_all.sh
```

门禁命令和每一步的解释见 [QUALITY.md](QUALITY.md)。

## 深入文档

- [API](API.md)
- [架构](ARCHITECTURE.md)
- [公平性](FAIRNESS.md)
- [部署](DEPLOY.md)
- [路线图](ROADMAP.md)
- [变更记录](../../CHANGELOG.md)
# 项目状态

- v2.24.0 是**门面发布**：重写 `README.md` 与 `README.zh-CN.md`，聚焦核心亮点、品牌头图、24 秒真实浏览器动态演示（`docs/video/demo-en.gif`、`demo-zh.gif`）、用当前 3D 演播室重拍的每语言 12 张截图，以及在线演示入口；在 EN/ZH-CN 之外新增八种 README 翻译（zh-TW、ja、ko、es、fr、de、pt-BR、ru）。旧截图/旧视频、过时截图脚本与旧 v1.x GitHub Release 全部删除；`scripts/capture_gallery.py`、`record_walkthrough.py`、`seed_eval_demo.py`、`make_brand_assets.py` 可对真实本地实例复现全部素材。新增 `test_brand_v224.py`；全量门禁、三端同步与 melee-hk 部署记录见 `docs/archive/plans/2027-01-01-v2.24-brand-launch-plan.md`。未重打 Windows 二进制，安装包未签名，仅 BYOK 边界不变。

- v2.23.0 收口剩余可执行事项：赛季推进任意异常退回预扣配额；建房入队成功才是提交点，提交前失败清理半建事件/比赛/编队快照/未领取任务并退回 1 格配额（入队后内联 worker 启动失败只记日志不回滚）；新增 3D 联合会诊演播（`consult3d.html` + `consult3d.js`/`.css`），2–6 个实时讲台、CanvasTexture 评分牌、胜者金冠/粒子、点击讲台聚焦、镜头预设/自动环绕、五档 GPU 感知画质与 auto 动态分辨率、默认亮色/暗色主题、移动端布局与 WebGL 回退；`collect_incident_bundle.py` + `incident_ingest/collect.py` 从真实 Prometheus HTTP/日志/配置/变更/git/compose/拓扑/docker inspect 采集遥测，落盘前脱敏，经官方导入器校验后仅原子发布到空输出目录。新增 12 项回归测试、真实 Chromium 3D 验收与全量门禁记录见 `docs/archive/plans/2026-12-31-v2.23-remaining-work-plan.md`。外部阻塞不变（无受信任 Windows 签名证书；仅 BYOK）；未重打 Windows 二进制。

- v2.22.0 完成全仓 bug 扫描与加固：请求体上限按路径区分（8 MiB episode 导入 + 16 KiB 包装）并用纯 ASGI 中间件按实收字节拦截 chunked；导入/导播/webhook 的非法 JSON 统一返回 400；导入失败退回预扣配额；SSE 票据 TTL 与对外 60 秒一致；流接口 429 带限流头；账号模式 CSRF 校验完整 host:port；`limits` 重置时间换算为相对秒数；双循环剩余场次与已打标记按有序对判断；ffmpeg 失败路径 terminate/wait/关管道；LLM/HTTP 选手关闭自有 httpx 连接池；实时 EventLog 异常关闭并改弱引用锁表；compose/Prometheus/邮箱解析改用 PyYAML、prometheus-client、email-validator；Web Coding 赢家徽标不再重复叠加、叠加层容错畸形视图。全量门禁、三端同步与 melee-hk 部署记录在 `docs/archive/plans/2026-12-31-v2.22-bug-scan-plan.md`。未重打 Windows 二进制。

- v2.21.0 完成评测子系统深挖：35 题 eval-v2 题库从单文件拆为 `evaluation/tasks_v2/` 包（`common`/`builder` + 九个赛道模块，`build_v2_tasks` 公开导入与题目顺序不变）；`store.py` 运行列表/详情/摘要/meta 统一 `_RUN_PUBLIC_COLUMNS` 投影，新增 `get_run_meta`、批量 `get_run_summaries`、`get_run_result_statuses`，删除死代码 `get_run_internal`/`published_run_for`，榜单聚合 JOIN 限定当前 manifest 公开完成运行，管理员列表与会诊历史消除 N+1 查询，`run_eval_job` 续跑只取状态映射，运行详情/日志先鉴权后加载结果；会诊详情与历史共用 `_consultation_status()`，`eval-consult.js` 用详情/历史签名跳过无变化轮询重绘并正确显示进行中/全部完成状态（中英键）。全量门禁、浏览器验收、三端同步与 melee-hk 部署记录在 `docs/archive/plans/2026-12-31-v2.21-code-deepening-plan.md`。未重打 Windows 二进制。

- v2.20.0 完成全仓代码体检：账号只接受 Argon2id 并移除旧 scrypt 校验、`judge_missing_key` 改用结构化 `player_id`、清理旧别名/死参数/不可达 return；`incident_ingest.py` 拆为 `evaluation/incident_ingest/` 包，会诊持久化拆出 `consultation_store.py`，会诊界面控制器从 `eval.js` 拆出 `eval-consult.js`；新增 `store.get_run_summary()` 供会诊历史轻量读取；README 旧发布横幅压缩，架构/评测/平台文档刷新。全量门禁通过；未重打 Windows 二进制，安装包仍未签名。

- v2.19.0 新增多模型同场事故会诊（2–6 个 BYOK 模型在同一道 `incident` 题、同一 seed 下并排作答，展示 transcript/得分/检查项，运行中 2 秒轮询，默认私有并按 owner 隔离，可选发布榜单），eval 页新增「多模型联合会诊」标签；新增离线遥测事故包导入器（Prometheus/JSON 指标、文本/jsonl 日志、changes、configs、topology/docker-compose.yml，凭据脱敏与校验，`import_incident_bundle.py` + `run_incident_pack.py` 两个 CLI）生成兼容 `IncidentEnv` 的事故包；新增 13 项测试（会诊 4 + 导入 9）。全量门禁通过；未重打 Windows 二进制，安装包仍未签名。

- v2.18.0 在 eval-v2 落地首个现实工程场景：「生产事故会诊」`incident` 赛道含 4 道确定性多轮演练（发布超时配置、报表长事务锁表、热点缓存雪崩、合作方 TLS 证书过期），由 `IncidentEnv` 工具（指标/日志/变更/配置/拓扑/runbook/apply_mitigation）驱动，按根因、已查看证据 id、已执行安全缓解、回滚对象与变更安全六项严格确定性判分；eval-v2 现为 9 赛道 / 35 题（快速 9），manifest 哈希重算，`eval.js`/i18n/`eval.html` 与双语 EVALUATION 文档更新，新增 14 项事故演练测试。全量门禁通过；未重打 Windows 二进制。

- v2.17.0 完成 Benchmark 竞技场全部计划：原 planned 的最后 10 个知名 benchmark 全部落地为原生纯函数确定性引擎——围棋、Dark Hex、议价、联想词、ASCII 画猜、金币协作、Stratego、卡坦岛、外交、阿瓦隆——补齐默认策略、10 份 PromptProfile、双语 `game.*`/阵营标签、演示名单、2D 与通用 3D 矩形棋盘、隐藏信息安全的 `observe()`、23 项规则/边界新测试与完整 269 项跨赛制契约测试；`/benchmarks` 目录零 planned，45 个 live 赛制（未装 TextArena 时 44 个）。全量门禁通过；未重打 Windows 二进制。



- v2.16.0 新增回放/高光/转播层：CasparCG 式叠加层生命周期 `window.meleeOverlay.update/play/stop`（`stop()` 保留最后一帧、`play()` 重连 SSE、中英文档）；Editly 式声明式高光故事板 `highlight_spec.py` 与 `render_storyboard()` 产出带淡入叠化、标题/副标题/旁白图层的 1080×1920 多镜头短片及可下载 `storyboard.json`（`GET /matches/{id}/storyboard`、`POST /matches/{id}/storyboard/render`、战报页按钮）；Web Coding 预览接入 vendored rrweb 2.4.2 操作回放（`?record=1` 按需注入沙箱预览、postMessage 桥接、Replayer 弹窗）。全量门禁通过；未重打 Windows 二进制。

- v2.15.0 新增多人赛制分角色/阵营贡献评分：`role_stats.py` 为 Secret Mafia、Coup、Codenames 推导角色/阵营/关键动作/存活，计算操作分与 `roleScore = 60% 操作 + 40% 团队胜负 credit`，队内 creditShare 之和为 1、确定性 MVP（不触碰单挑 Elo）；`/matches/{id}/insights` 与 `/recap` 返回 `roleStats`；`/stats` 新增最近站内多人赛制 `roleLeaderboard`；战报与首页加入分角色界面；交付 Werewolf Arena 竞价发言确定性实验模块与报告（`docs/zh-CN/WEREWOLF-AUCTION-REPORT.md`），不改默认 Secret Mafia 规则。全量门禁通过；未重打 Windows 二进制。

- v2.14.0 将评测内核升级为 Inspect AI 式冻结 manifest：31 题/8 赛道，显式 dataset/solver/scorer/sandbox 声明、确定性 manifest 哈希、运行绑定 manifest 与 manifest 隔离榜单；新增 `/eval/runs/{id}/log` EvalLog v2、runner 记录 `verifier_version`、前端 manifest 徽章与下载按钮；首次连接直接删除旧评测表（保留 `eval_models`）。全量门禁通过；未重打 Windows 二进制。

- v2.13.0 为 Web Coding 提供 axe-core 规则目录客观可访问性评分：`engine/web_a11y.py` 静态执行 axe-core 4.14.1 105 条规则目录中的 60 条（45 条布局规则明确记为 `incomplete`），按 impact 扣分（critical 2.4 / serious 1.4 / moderate 0.7 / minor 0.3），并提供可选离线 Playwright + vendored axe-core 浏览器模式与显式降级；`evaluate_submission()` 暴露审计详情，验证器新增 `accessibility_audit`，Web Coding 卡片/弹窗展示模式与规则 ID。全量门禁通过；未重打 Windows 二进制。

- v2.12.0 新增 Theatre.js 式舞台导演：纯函数 `arena3d-sequence.js` 的 intro/winner/capture 关键帧轨道、叠加求和与 cue 碎屑驱动相机 FOV、曝光、主光与 VFX 强度（`applyStageState()`）；官方 Three r187 SMAAPass 为 medium（无 MSAA）补抗锯齿，high/ultra 保持 MSAA、low 直出；`arena3d-vfx.js` 暴露 `setIntensity`。全量门禁通过；未重打 Windows 二进制。

- v2.11.0 补齐非棋类场景物理 cue 与近机位：纯函数 `arena3d-cues.js` 对 Coup、秘密黑手党、海战棋、吹牛骰、代号做公开状态差分，触发 cannon-es 碎屑与衰减的 FOV/曝光冲击脉冲；Web Coding 工作台放大并换近机位，德州扑克换更近机位。Phase 0 已对照 15 个开源参考仓库；全量门禁通过；未重打 Windows 二进制。

- v2.10.0 补齐物理引擎与更多视觉效果：vendor cannon-es 0.20.0（MIT）驱动真实刚体层 `arena3d-rigid.js`，实现终局礼花与直播吃子碎屑，仅 low 以上动态加载；新增 `arena3d-vfx.js` 提供体积光束、漂浮余烬与拱门轨道火花；`ShaderPass` 电影调色加入暗角/胶片颗粒/ultra 边缘色散；调试接口暴露 `rigid` 与 `viewState`。浏览器实测直播吃子碎屑与终局礼花均触发且零报错；全量门禁通过。未重打 Windows 二进制。

- v2.9.0 把赛场渲染做成五档 GPU 感知阶梯：`low`（1x 直出，无 PBR/Bloom/MSAA/天际线，跳过贴图包 + GLTFLoader/模型下载并释放 composer）→ `medium` → `high`（2–3x、2048 阴影、2x MSAA、8x 各向异性）→ `ultra`（2.5–4x、4096 软阴影、4x MSAA、16x 各向异性、更强 Bloom、420 星尘）。auto 通过 unmasked 渲染器/厂商 + MAX_TEXTURE_SIZE/MAX_SAMPLES/各向异性/内存/核心/Save-Data/WebGPU 判定 GPU 分级，并在 auto 模式按帧耗时动态升降分辨率；手动档位固定不降。全量门禁通过；未重打 Windows 二进制。

- v2.8.0 接入开源 3D 资产管线：Three.js r187 GLTFLoader（+ BufferGeometryUtils / SkeletonUtils），index/watch 补 importmap；从自有开源项目《现代富翁 · 环游四十格》复用 9 个 Kenney CC0 GLB（7 栋 City Kit Commercial 建筑 + 2 棵 Nature Kit 树）。新增 `arena3d-skyline.js` 在演播室拱门后搭令牌染色的微缩城市天际线，首页/观战迷你舞台用紧凑版；低画质跳过加载、异步不阻塞首帧、reduced-motion 载入后补帧、dispose 释放克隆资源。全量门禁通过；未重打 Windows 二进制。

- v2.7.0 把 3D 观感重做为 Melee Studio：低矮黑曜石圆台配黄铜/玻璃包边与后景拱门，紧凑 PBR 桌面，Staunton 风格车削/挤出真实 3D 棋子与木框棋盘，轻量黑曜石选手舱配队伍核心光球，中/高画质启用 Three.js r187 EffectComposer + UnrealBloomPass + OutputPass（低画质直出），天空只做 PMREM 反射，35 赛制演示库重新取景，首页迷你舞台重做。桌面、顶视/侧视与 390×844 移动端实测通过；全量门禁通过。未重打 Windows 二进制。

- v2.6.3 完成新一轮深挖审计：`parse_accept_language` 按 q 值选语言，`idempotency.begin` 用 `BEGIN IMMEDIATE` 串行化并发，前端 `safeNext` 拦截反斜杠/协议相对地址开放重定向，SSE 重连去重，观战与 Web Coding 快速切台会关闭晚到的旧事件流；页面跳转保留查询参数，评测榜刷新保留当前排序，叠加层按 seq 去重；新增 `test_deep_audit_263.py` 与 `auth.test.mjs`。全量门禁通过。未重打 Windows 二进制。
- v2.6.2 加固媒体输出与评测解析：高光渲染与分享卡使用唯一同目录临时文件 + 原子替换（渲染失败清理且绝不发布半截 mp4），媒体 GC 不再把 match ID 含 `tmp` 的文件误当临时垃圾，评测 JSON 提取选择内容最充分的嵌入 JSON 而非第一个括号标记。新增 `test_deep_audit_262.py` 覆盖四种情况；全量门禁通过。未重打 Windows 二进制。
- v2.6.1 为深挖审计跟进：Web Coding 预览 CSP 增加 `sandbox allow-scripts`（新标签页直接打开也与应用同源隔离），脚本演示页转义选手 ID 并兜底沙箱 `localStorage`，新增 `storage.js` 在存储不可用时安全降级，Webhook/CLI/MCP/doctor 统一经 `outbound.open_no_redirect` 拒绝重定向，MCP/CLI 编码标识符且 CLI 导出净化文件名，另补 `db.open_schema` 与死代码清理及回归测试。全量门禁通过。未重打 Windows 二进制。
- v2.6.0 完成全仓质量审计：有界重试改用 `tenacity`，SSE 解析改用 `httpx-sse`，HTML 标题/DOM 判分改用 BeautifulSoup，显示列宽折行改用 `wcwidth`，密码哈希改用 Argon2id（`argon2-cffi`）并保留 v2.5.0 旧 `scrypt` 哈希的一次性校验与登录自动升级。共享 `model_wire.py` 统一 OpenAI/Anthropic/Gemini 协议（Gemini 思考分片不再混入正文）；`engine/seat_game.py` 收拢六款引擎的座位/弃权/终局逻辑；`evaluation/models.py` 消除 catalog 与 tasks_v2 导入环；`archive.find_by_source` 成为唯一来源查询；`GET /me` 归位 `auth_routes.py`；删除死代码与未接线云存储空壳（`storage.py` 只做本地/共享卷原子写）。`npm run check` 改为递归检查全部 JS；新增 `test_audit_v260.py` 守回归；全量门禁通过。未重打 Windows 二进制。
- v2.5.0 新增 `MELEE_AUTH=account` 本地账号模式：用户名/邮箱/密码注册（本版暂不发送邮箱验证码，格式正确且唯一的邮箱即可注册）、用户名或邮箱登录、退出登录；密码使用独立盐值 scrypt 哈希，会话为随机 token 的摘要存入 SQLite 并通过 HttpOnly SameSite=Lax cookie 下发。未登录访客只有 `anonymous` 只读角色（公开页面与只读接口可用，写/运维接口返回 `401 请先登录`）；注册 `user` 账号拥有站内完整使用权限。新增双语响应式 `login.html`、顶栏账号菜单（登录 / 用户名+退出）、无权限控件「登录后使用」提示、401 自动跳登录与导播/后台等运维页访客跳转；token/off 模式保持原行为。未重打 Windows 二进制。
- v2.4.0 让评测结果具备重复运行统计：工作台可排队 1–3 轮（连续种子），每条公开已完成 `eval-v2` 评测按模型/赛道聚合为最佳成绩、均值、样本 σ、双侧 95% Student-t 置信区间与任务通过率，并给出入口级平均全能分、平均波动与重复赛道数；新增 `mean` 排序按赛道均值排名；入口显示重复标签与均值，能力条绘制 95% 区间带与均值刻度，对比表新增平均全能分、重复赛道与波动行。评测测试 20 项与假模型两轮 Playwright 流程覆盖；35 个 arena3d 场景同步复检。未重打 Windows 二进制。
- v2.3.0 补齐评测榜的探索层与 3D 赛场升级：新增「赛道题库」标签（8 个赛道指南 + 31 道公开题干）、榜单搜索、服务端排序、可复制深链，以及最多 3 模型对比托架（多序列雷达 + 最优格对比表）；新增 10 张生成式贴图，把等距柱状天空全景（PMREM 反射、虚化背景、缓慢旋转）与毛毡/木纹/大理石 PBR 套图接入桌台、选手舱软垫以及首页/观战迷你舞台；弹簧/落桌回弹/冲击波物理按 ≤33ms 子步进并暴露调试计数。修复 Web Coding 聚焦单页空白、导播对已结束比赛禁用切镜、Embed SDK 队列与播放/暂停语义。未重打 Windows 二进制。
- v2.2.1 打磨 `eval-v2` 榜单与工作台：代码推理赛道补齐到成绩条、能力条、雷达和中英标签全链路；轮询不闪烁、不丢焦点；启动自动加载最近评测详情；viewer 与非本人 admin 获得准确且安全的控件；旧 `eval-v1` 评测不能发布到 v2 榜单（返回 400 并隐藏按钮）；`web_html_spec` 门禁失败记 0 分、`json_close` 正确统计多余键与嵌套叶节点、runner/环境异常按单题兜底。未重打 Windows 二进制。
- v2.2.0 上线高难题集 `eval-v2`：8 个确定性赛道、31 题（快速 8 题 = 每赛道 1 题），含 6 个多轮工具环境（RSA 共享素数、Web 鉴权链、OTP 复用、日历+邮件、配置事故、SQL 审计）按最终状态验证，新增代码推理赛道与 text_exact/integer/fraction/json_close/web 结构门禁验证器，公开榜单按题集隔离（8 赛道全能分，旧 eval-v1 不混入）。无 LLM 裁判；交互工具均为固定确定性处理器，不执行代码、不联网。
- v2.0.0 收口路线图 1.20–2.0：Windows CI + 校验和 + 发布手册、移动端 3D 触控/生命周期 + 舞台包、事件深链 + 1080×1920 竖屏短片 + Embed SDK v1、洞察/doctor/脱敏诊断、淘汰赛/瑞士轮 + 并发上限 + 版本化阵容、共享媒体存储 + 恢复演练 + 可观测包 + 压测基线、三内核 CI + 视觉/无障碍/预算门禁、角色令牌 + 舞台包 + 场地总览 + SHA256 报告；旗舰 Web Coding Arena（共 35 个赛制）。
[English](../STATUS.md) · **简体中文**

这份文件只记录当前能力边界、复验入口和明确欠账，不固化会过期的测试数量或覆盖率。

## 当前能力

- 事件日志、REST、SSE、断线续传、状态快照、事件重放、多视角回放和赛后私有事件解锁。
- 内置原生赛制 19 个：二十问、代号、点格棋、直棋、Tak、Clobber、五子连珠、政变 Coup、Web Coding Arena、围棋、Dark Hex、议价、联想词、ASCII 画猜、金币协作、Stratego、卡坦岛、外交与阿瓦隆；安装可选 TextArena 依赖后注册表共 45 个已验证赛制（未安装 44 个），`GET /benchmarks` 全部 live、无 planned。
- 自动导播、人工切镜、规则式/可选 LLM 解说、战报事实校验、高光清单、分享卡和 OG 分享页。
- 赛事库、统计、在线人数、赛季循环赛和到点开赛。
- BYOK OpenAI-compatible/Anthropic/Gemini、采样参数、流式思考、选手自记忆、token 预算、`{env:VAR}` 和真实回合墙钟。
- 多赛道模型评测榜（v2.4.0）：8 赛道 / 31 道难题（`eval-v2`，快速 8），无 LLM 裁判的确定性验证器（多轮工具环境 + 最终状态验证、seed 动态 flag、text_exact/integer/fraction、只读 SQLite 沙箱、json_close 部分分、Web 结构门禁），API Key 加密登记并只回指纹，SSRF 校验、owner 隔离、`write_eval` 权限，公开榜单按 `eval-v2` 隔离（每赛道最佳，8 赛道全能分未测按 0 计）及亮色编辑版 `eval.html` 工作台（实时进度、逐题检查、Canvas 能力雷达、搜索/排序/分享深链、最多 3 模型对比雷达与对比表、赛道题库、重复运行统计与均值/σ/95% t 置信区间/通过率、均值分排序与 16 行对比表）；详见 [EVALUATION](EVALUATION.md)。
- HTTPAgent 外部接入；平台发送裁剪观察与合法动作，不发送隐藏信息。
- 外部对局导入：Kaggle/TextArena 赛后回放、实时快照推送、`(source, episodeId)` 幂等、出处/许可证展示，以及导入与站内统计隔离。
- 标准国际象棋 PGN 导出与观战页下载按钮；`kagglehub` 数据集解析；首页在只有导入对局时仍能画出真实统计，直播预览取真实数据。
- 紧凑 `/scene` 快照、无外壳 `/embed/{id}` 页，以及给 OBS 的透明 `/overlay.html` 浏览器源；跨站嵌入由 `MELEE_EMBED_ORIGINS` 白名单控制。
- Coup 桌面牌具（1.19.4）：台面身份牌放大并向桌心收近，暗牌用生成牌背（不泄露角色）、翻开牌用角色纹样牌面；5 层牌库 + 金环 + 张数、3 张弃牌堆、更大的 3D 金币堆，以及牌库上方 9 张半透明全息牌在主渲染循环中旋转/浮动（单次 InstancedMesh 1 个 draw call，`specialSpinners`）。
- 环穹擂台观感打磨（1.19.3）：重新烘焙 12 张贴图包（1.62 MB）——黑曜石地面/环台压暗降对比、稀疏 24 片蚀刻玻璃围栏与 24 根立柱对齐、身份石碑变暗且金币/状态文字改为白/金色、黑曜石/黄铜选手舱底座、更克制的光环与更柔的桌沿；真实 4 人 Coup 直播复验（33 步、211 条事件、丙获胜）零页面报错。
- 赛场天空、PBR 桌面材质与物理反馈（2.3.0）：`apps/web/assets/arena/` 新增 10 张生成式贴图，总计 22 张（约 2.68 MB）——2:1 2048×1024 等距柱状天空全景，以及深祖母绿毛毡、深胡桃木、象牙大理石的 1024² 颜色/法线/粗糙度套图；中/高画质启用虚化天空背景 + PMREM 环境反射与缓慢旋转，接入通用/国际象棋/代号/Coup 桌台、选手舱软垫及首页/观战迷你舞台；低画质或 `?textures=off` 保持程序化回退。`arena3d-physics.js` 提供落桌回弹、弹簧移动/镜头与落位冲击波纹，按 ≤33ms 子步进；`window.__arena3dDebug.physics` 报告 bouncers、shockwaves、cameraSpring 与 backdrop。
- 环穹擂台高清质感贴图包（1.19.2）：`apps/web/assets/arena/` 下 12 张生成式贴图（共 2.07 MB）——PBR 拉丝黄铜、带静态 AO 烘焙的黑曜石地面/环台、蚀刻玻璃围栏与全息身份石碑面板蚀刻/法线；画质分档 high（12 张全开）、medium（基础色 + 粗糙度 + AO + 蚀刻，7 张）、low（程序化回退，零额外采样）；高画质下身份石碑动态 Canvas 升到 512×768 并把蚀刻面板合进同一张图；`window.__arena3dDebug.textures` 报告已应用贴图，`?textures=off` 支持 A/B 对比。
- 环穹擂台 3D 赛场（1.19.1）：悬浮台阶玻璃环形擂台（半径 12.4）、16 段实例化黄铜转播环与底部发光条/悬吊索、实例化玻璃围栏立柱与遥测灯、体积光柱、星尘与微尘、中央思考核心、当前座位高亮弧与追光柱、胜者金环、二次贝塞尔思考光束、Coup 质疑/阻挡交锋护盾；黑曜石/黄铜选手舱带全息身份石碑与心智球，Coup 与通用棋盘共用；点击 3D 选手舱或左侧名单反打近景，顶视机位抬到转播环上方，座位颜色按 HUD 选手顺序映射；透明画布叠 CSS 深空渐变。
- Matchday Editorial 界面（1.19.0）：亮色优先的暖纸编辑版主题与午夜转播台暗色主题；首页可交互的零依赖 Three.js 主视觉舞台与观战页按需切换的 3D 视窗（拖拽 / 滚轮 / 键盘 / 双击复位，像素比封顶，离屏与后台暂停，减弱动效静态帧，WebGL 降级，`window.__meleeHero3d.stats()` 指标）；3D 赛场玻璃 HUD、可点击座位、数字键 1–5 切镜头、`h` 沉浸 / `p` 档案 / `f` 全屏；赛季、战报、导播与后台页面同步换装。
- 3D 赛场 `arena3d.html`：同一事件流驱动的棋盘瓦片、棋子动效、选手 pod、镜头预设/自由环绕；支持自动/低/中/高四档画质与高 DPI 超采样、阴影按需刷新、后台标签暂停，并暴露 `window.__arena3dDebug` 指标；代号、取石子、手指棋、库恩扑克、纯策略博弈、二十问、德州扑克、吹牛骰、秘密黑手党、上校博弈、海战棋、圣托里尼、量子井字棋、重复囚徒困境、点格棋、直棋、Tak、政变 Coup 各有专属桌台；网格棋盘还覆盖 Clobber、五子连珠、开局国际象棋及第 7 批的 10 个原生 benchmark（围棋、Dark Hex、议价、联想词、ASCII 画猜、金币协作、Stratego、卡坦岛、外交、阿瓦隆）。45 个赛制全部同时具备 3D 场景与二维观战视图，二维视图复用同一份 `buildArenaScene` 模型。
- 直播教练席：`POST /matches/{id}/coach`，校验、排队、模型下一手前一次性投递、`coach.message` 事件与 2D/3D 双入口；导入回放只读。
- SSRF 门禁、Fernet 队列封存、Bearer 令牌鉴权与本地账号鉴权（`MELEE_AUTH=account`：注册/登录/登出、HttpOnly cookie 会话、访客只读、写操作与 Origin 校验）、配额、限流、安全响应头和审计脚本。
- 可选 OpenTelemetry 分布式追踪，贯穿 HTTP → 队列 → worker → runner；API 响应带 `X-Trace-Id`，`/jobs/{jobId}` 带 `traceId`，内嵌与独立 worker 都经 Jaeger 实测。
- 观战页移动端手势：双指缩放（1×–2.5×）、放大后单指拖动、复位，以及左右横滑切换已结束比赛。

## 外部依赖边界

- TextArena 是可选依赖；未安装时只有内置赛制。
- 真实模型、Redis、ffmpeg、Docker daemon、浏览器内核和生产反向代理需要在目标环境单独验收。
- 3D 需要 WebGL；没有时页面给出 2D 回退入口，不显示空白画布。
- 自动化测试中的 FakeOpenAI、MockTransport、fakeredis 和静态 Docker 校验验证的是契约与错误处理，不是第三方服务的长期可用性保证。
- Windows 代码签名需要外部证书（SignPath Foundation 或 OV/EV）。两个构建脚本都已接入签名钩子；证书未就绪前 `melee-setup.exe` 仍是未签名状态，SmartScreen 会警告。

## 明确不做

- 对局中的平台侧模型工具调用、联网、文件访问、任意函数调用和子代理；完整 agent 能力由 HTTPAgent 自己提供。评测榜只提供固定确定性工具（日历、内存文件、HTTP 模拟器、只读 SQLite、算术/hex），不联网、不执行 shell 或模型写的代码；刻意不包含 LLM 当裁判与任意代码执行沙箱。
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
- [评测榜](EVALUATION.md)
- [路线图](ROADMAP.md)
- [变更记录](../../CHANGELOG.md)

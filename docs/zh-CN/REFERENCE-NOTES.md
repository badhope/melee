# 参考项目对照笔记（Phase 0）

> 2026-12-30 · 参考仓库浅克隆到 `/home/user/Doubao/chats/38461865443486210/_references/`（不在 melee 仓库内、不入公开仓）。
> 每个结论都对应到 melee 的具体文件与版本阶段，见 `docs/zh-CN/REFERENCE-UPGRADE-PLAN.md`。

## 1. 克隆清单与许可证

| 仓库 | commit | 日期 | LICENSE | 体积 |
|---|---|---|---|---|
| `UKGovernmentBEIS/inspect_ai` | `abc6a8e` | 2026-12-29 | MIT | 97 MB |
| `harbor-framework/terminal-bench` | `9b10a68` | 2026-12-28 | Apache-2.0 | 804 MB |
| `theatre-js/theatre` | `6ea82b9` | 2024-04-11 | core Apache-2.0 / studio AGPL-3.0-only | 18 MB |
| `pmndrs/postprocessing` | `a1f1035` | 2026-11-01 | zlib（非 MIT，需保留版权声明） | 116 MB |
| `dequelabs/axe-core` | `a2d21d2` | 2026-12-17 | MPL-2.0 | 59 MB |
| `LeonGuertler/TextArena` | `1e3160d` | 2026-10-03 | MIT | 85 MB |
| `modelscope/agentscope` | `818e574` | 2026-12-29 | Apache-2.0 | 40 MB |
| `google/werewolf_arena` | `4e8994e` | 2024-07-22 | Apache-2.0 | 2.5 MB |
| `google-deepmind/open_spiel` | `4956843` | 2026-11-13 | Apache-2.0 | 67 MB |
| `rrweb-io/rrweb` | `437e348` | 2026-12-29 | MIT | — |
| `motion-canvas/motion-canvas` | `7b91435` | 2026-07-02 | MIT | — |
| `mifi/editly` | `dc46674` | 2025-02-20 | MIT | — |
| `balrog-ai/BALROG` | `b7afe79` | 2026-04-09 | MIT | — |
| `a16z-infra/ai-town` | `9a1bd4c` | 2026-12-08 | MIT | — |
| `colyseus/colyseus` | `60def28` | 2026-12-28 | MIT | — |

## 2. 逐仓库「怎么用 / 不搬什么」

### Inspect AI（MIT）→ v2.14.0 评测内核
- 结构：`src/inspect_ai/dataset/_dataset.py`（Dataset/Sample）、`scorer/_scorer.py`（`Scorer` Protocol + `ScorerSpec`）、`solver/_solver.py`（`Solver` Protocol + `SolverSpec`）、`log/_log.py`（EvalLog）、`_eval/` 运行器。
- 借：任务 = dataset + solver + scorer + sandbox 的显式拆分；每次运行产出一份带样本、得分、token、错误、sandbox 隔离声明的 EvalLog；支持外部提交任务包。
- melee 落点：`services/match/evaluation/{tasks_v2,runner,verifiers,store}.py`；新增 `manifest.py`、EvalLog 导出与 manifest_hash 榜单隔离。
- 不搬：完整 inspect_ai 框架与 200+ 预置评测；不引入新运行时依赖。

### Terminal-Bench（Apache-2.0）→ v2.14.0 冻结任务集 / 验证器
- 结构：每个任务一个目录：`instruction.md`、`task.toml`、`environment/Dockerfile`、`tests/`（含 `reward.toml` 与校验脚本）、`solution/`。`task.toml` 声明确切版本、`[verifier] timeout_sec`、`environment_mode = "separate"`、`[agent] timeout_sec`、CPU/内存/存储/GPU 配额。47 个任务目录；仓库带 canary 标记。
- 借：冻结任务清单 + 任务版本 + 独立评分环境 + 配额/超时声明；评分器版本进入运行记录，榜单只比较同一版本。
- melee 落点：任务 manifest 生成 `suite-v2-<date>`、`eval_runs.manifest_hash`、`/eval/manifest` 与 `/eval/runs/{id}/log`。
- 不搬：Docker 逐题镜像体系（melee 的 eval-v2 是进程内确定性环境，保持轻量）；不复制 canary 任务。

### Theatre.js（core Apache-2.0 / studio AGPL-3.0）→ v2.12.0 舞台序列
- 结构：`packages/core/src/{sequences,sheets,propTypes}`；核心思路是把任意 JS 变量（Three.js 的相机、灯光、材质）绑定到带关键帧与缓动的 sequence，编辑器只负责产出状态。Studio 包是 AGPL-3.0，只作开发期参考。
- 借：声明式 `stage-sequence`：cue → 相机位置/FOV、灯光强度、曝光、VFX/粒子强度、礼花时间轴的关键帧与 easing；`reducedMotion` 直接跳到终态；低画质跳过高级轨。
- melee 落点：新增 `apps/web/src/arena3d-sequence.js`（替代散落 tween 的导演层），与 `arena3d-cues.js` 对接。
- 不搬：Theatre Studio 编辑器、React 绑定、AGPL 代码；不增加运行时依赖。

### pmndrs/postprocessing（zlib）→ v2.12.0 后期效果链
- 结构：`src/effects` 含 `BloomEffect`、`SMAAEffect`、`DepthOfFieldEffect`、`VignetteEffect`、`NoiseEffect`、`ChromaticAberrationEffect`、`GodRaysEffect` 等；自带 EffectComposer/Pass 管理与合并。
- 借：SMAA 作为无 MSAA / 低中档抗锯齿回退；Bloom / 调色 / 颗粒 / 暗角 / 色散可合并为统一 Pass；高画质可选 DOF。
- melee 落点：`apps/web/src/arena3d.js` 的 `setupComposer`/`GRADE_SHADER`；先测体积与 SwiftShader 帧耗时，超出 gzip 门禁就只借设计不引库。
- 不搬：R3F 绑定；zlib 许可证需保留版权声明并登记 NOTICE（如果 vendor/打包）。

### axe-core（MPL-2.0）→ v2.13.0 Web Coding 可访问性客观评分
- 结构：`lib/rules/` 155 个规则 JSON + matches 脚本，覆盖 WCAG 2.0/2.1/2.2 A/AA/AAA；每个规则带 `impact`（critical/serious/moderate/minor）。
- 借：a11y 维度从关键字命中改为规则违规扣分 + 规则 ID/影响级别回传给评分详情；保留结构门禁 0 分红线。
- melee 落点：`services/match/engine/web_coding.py::score_submission` 与 `evaluation/verifiers.py::_verify_web_html_spec`；浏览器可用时跑真实 axe，服务端没有 Playwright 时走明确标注的规则子集回退。
- 不搬：整套 axe-core 打包进服务端（MPL 文件级 copyleft；若 vendor 前端需带 LICENSE 并在 NOTICE 登记）。

### TextArena（MIT）→ v2.14.0 / v2.15.0 环境与排行榜
- 已有适配层 `services/match/engine/textarena_adapter.py`；仓库用于对照环境接口、TrueSkill 排行榜与多语言观察格式。
- 借：更多确定性环境接入时保持「观察/动作/合法动作」结构；真技能评分思路。
- 不搬：不照搬其全部 100+ 环境（melee 只收可确定性复现的）。

### AgentScope（Apache-2.0）→ v2.15.0 多智能体社交赛制
- 借：消息分组/订阅（MsgHub）、主持人—私聊—公共发言的角色隔离、并发调度与可视化调试；用于黑手党/狼人杀/组队 Codenames 的讨论阶段参考。
- 不搬：AgentScope 框架本体（melee 继续用自带事件日志 + SSE + 确定性引擎）。

### Werewolf Arena（Apache-2.0）→ v2.15.0 竞价发话
- `werewolf/game.py`：`get_max_bids`、`_get_bid`、按竞价决定发言顺序；评测带 viewer 查看私有推理、投票、竞价。
- 借：为 `secret-mafia` 提供可选的竞价发话配置与评测展示；保留默认固定顺序不破坏事件契约。
- 不搬：OpenAI/Gemini 调用脚本。

### OpenSpiel（Apache-2.0）→ v2.14.0 / v2.15.0 游戏适配规范
- 支持 n 人、零和/合作/一般和、回合制/同时行动、完美/不完美信息；70+ 环境；API 与 PettingZoo 风格接近。
- 借：统一 `reset/step/observation/legal_actions` 适配器接口与游戏清单；让「把知名 benchmark 搬过来」变成写一个适配器而不是重写规则。
- 不搬：C++ 学习算法库与 RL 训练代码。

### rrweb（MIT）→ v2.16.0 会话回放
- 快照 + 增量 DOM/交互事件流 + replayer，支持播放/暂停/拖动/倍速。
- 借：Web Coding 提交预览页的用户操作/交互回放，或评测失败现场回放；比赛事件日志仍是唯一真相。
- 不搬：替代比赛日志。

### Motion Canvas（MIT）/ Editly（MIT）→ v2.16.0 高光短片
- Motion Canvas：TS generator 编排矢量动画、实时预览、FFmpeg 导出，适合旁白 + 动效。
- Editly：JSON/JS 声明 clips、转场、字幕、Canvas/GLSL、音频混音，直出 MP4/GIF。
- 借：把 `render.py` 的固定高光模板抽成数据驱动 `highlight spec` / `storyboard.json`，按事件自动生成 1080×1920 短片与字幕。
- 不搬：运行时依赖大改；优先借 JSON 结构与渲染流程。

### BALROG（MIT）→ v2.14.0 评测指标与长程任务
- 6 个 RL 环境（BabyAI/Crafter/TextWorld/Baba Is AI/MiniHack/NetHack），细粒度进度指标；可参考「部分完成/长时间步」的指标设计，补 melee 的 Agent 赛道。

### AI Town（MIT）→ 社交模拟展示（低优先级）
- Convex + PixiJS 小镇，角色记忆/关系/对话；可参考关系图谱与记忆展示，不改 melee 引擎。

### Colyseus（MIT）→ 未来实时房间（低优先级）
- 房间、匹配、schema 增量同步、客户端预测；若 future 做「真人+模型同房观战」可参考。

## 3. 本版（v2.11.0）立刻采用
- 直接借鉴：Theatre.js 的「事件 → 序列/cue」思路做成纯函数 `arena3d-cues.js` + `arena3d.js` 差分触发；不引 Theatre 依赖。
- 已有 cannon-es 扩展 `burst(x,z,color,count,options)` 参数化；新增 `triggerImpact` 镜头冲击（FOV 推近 + 曝光脉冲，自动衰减）。
- 镜头：Web Coding 2 人工作台放大 16%、场景尺寸补 `6.6`、专属近机位；德州扑克近机位。
- 测试：`apps/web/test/arena3d-cues.test.mjs`（7 项）+ `services/match/tests/test_arena_special_physics.py`（5 项）。
## 4. v2.12.0 采用记录（2026-12-30）
- **Theatre.js → `apps/web/src/arena3d-sequence.js`**：实现与 Theatre 同构的「关键帧轨道 + 缓动 + cue」模型（标量/向量轨道、叠加求和、cue 跨帧检测），内置 `intro / winner / capture` 三条预设；不引 React/Studio，不复制 AGPL 代码。
- **pmndrs/postprocessing 评估**：6.39.6 构建 `build/index.js` 635KB raw / 约 158KB gzip（zlib）。完整引入会放大解析与首屏成本；本轮采用官方 Three r187 `SMAAPass` + `SMAAShader`（MIT，约 65KB raw）补 medium 档抗锯齿，Bloom/调色沿用现有自定义 Pass；`VFX.setIntensity` 为后续效果链留好统一入口。若以后要上 DOF/SSAO 再按需评估整包。
- **SMAA**：`SMAAPass` 在 `medium`（msaa=0、smaa=true）启用，`high`(2x)/`ultra`(4x) 保持 MSAA，`low` 直出；`data-smaa` 与 `__arena3dDebug.quality.smaa` 暴露。
- **测试**：`apps/web/test/arena3d-sequence.test.mjs`（4 项）、`services/match/tests/test_arena_stage_sequence.py`（5 项）；浏览器实测 Coup 终局 medium/high/ultra 的 `intro`+`winner` 序列与 SMAA 开关，零控制台/页面报错。

## 5. v2.13.0 采用记录（2026-12-30）
- **axe-core 4.14.1 → `engine/web_a11y.py` + `axe_rules.json`**：从参考仓 `lib/rules/*.json` 提取 105 条规则目录（id / impact / help / tags，MPL-2.0 元数据改编并登记 NOTICE），不复制其 JS 规则实现；用 BeautifulSoup 自写静态检查执行 60 条规则，其余 45 条按 axe 的「待人工复核」语义明确标记 `incomplete`。扣分权重对齐 Lighthouse（critical 10 / serious 7 / moderate 3 / minor 1 归一到 0–100；写入 0–10 可访问性维度时扣 critical 2.4 / serious 1.4 / moderate 0.7 / minor 0.3）。
- **真实 axe 浏览器模式**：vendor `axe.min.js` + `LICENSE` + `LICENSE-3RD-PARTY.txt`（MPL-2.0）；`MELEE_A11Y_BROWSER=1` 时经 Playwright 离线渲染并注入 vendored axe 运行全量规则，失败/缺运行时自动降级静态并标注 `browser-runtime-unavailable`。实测对照：脚本样例静态与真实 axe 都只报 `heading-order`；评测 SAMPLE_HTML 真实 axe 报 9 处 `color-contrast`（静态模式按待复核处理，评分保持 37/40 不因无法测布局而误扣）。
- **测试**：`services/match/tests/test_web_a11y.py`（8 项），覆盖 60/45 规则覆盖、37 条规则夹具、四级 impact 扣分、单调性、`evaluate_submission`/`WebCoding.apply`/验证器与真实浏览器对照。

## 6. v2.14.0 采用记录（2026-12-30）
- **Inspect AI → `evaluation/manifest.py` / `evallog.py`**：借鉴其 `EvalLog` 字段组织（version / status / eval spec / plan / results / stats / samples）与 `Dataset / Solver / Scorer / Sandbox` 任务契约，新增冻结清单与 EvalLog v2；不引 Python 依赖，不抄日志编辑器/UI。
- **Terminal-Bench → 冻结任务与验证器版本**：manifest 冻结完整题集定义哈希（2.18 起 35 题），`eval_results.verifier_version` 逐条记录验证器版本，`sandboxPolicy` 明示无网络、无宿主文件系统、只读 SQLite、HTML 静态评分；旧 `eval-*` schema 直接丢弃、不做旧格式兼容。
- **测试**：`services/match/tests/test_eval_manifest.py`（4 项）+ 既有评测测试迁移为 manifest 隔离；浏览器实测 `eval.html` manifest 标签/徽章与 EvalLog 下载。

## 7. v2.15.0 采用记录（2026-12-30）
- **Kaggle Game Arena GTE → `services/match/role_stats.py`**：借鉴分角色/分阵营的 credit assignment 思路，用 `actionScore * 60% + teamCredit * 40%` 生成 `roleScore`，队内 `creditShare` 归一；仅读事件日志，不进入赛季单挑 Elo。
- **Werewolf Arena（`4e8994e`，Apache-2.0）→ `services/match/speaking_auction.py` + `docs/zh-CN/WEREWOLF-AUCTION-REPORT.md`**：复刻其 `get_next_speaker` 的最高价竞价、提及双权重与排除上一发言者规则，做成确定性实验模块并给出 1200 seed 模拟报告；不接入默认 Secret Mafia，避免破坏 TextArena 轮次与既有事件契约。
- **AgentScope（`818e574`，Apache-2.0）**：对照其 MsgHub 多智能体消息分组/私聊/并发调度结构，用于确认角色归因应保持纯事件侧统计、不改动主循环消息通道。
- **测试**：`services/match/tests/test_role_stats.py`（7 项固定回放、聚合、archive 范围与竞价确定性）；浏览器实测首页分角色榜与战报分角色表现区。

## 8. v2.16.0 采用记录（2026-12-30）
- **CasparCG HTML 模板契约 → `apps/web/src/overlay.js`**：按 `update / play / stop` 生命周期补齐 `window.meleeOverlay`（同时保留同名全局别名），`stop()` 断流但保留最后一帧，`play()` 重连 SSE，`update` 接受 matchId / lang / preview / visible / view / event；无 C++ 服务依赖，文档见 `docs/zh-CN/OVERLAY-CASPARCG.md`。
- **Editly（`dc46674`，MIT）→ `services/match/highlight_spec.py` + `render_storyboard()`**：借鉴其 `clips[] / layers[] / transition / start-stop` 声明式剪辑单结构，用纯 Python 数据层描述镜头、逐事件时间线、标题/副标题/旁白图层与转场，生成带 `specHash` 的 `storyboard.json` 并可离线复现 1080×1920 多镜头 MP4；不引入 Node/Editly 运行时依赖。
- **rrweb（`437e348`，MIT；npm 构建 2.4.2）→ Web Coding 操作回放**：可行性验证通过——沙箱 iframe（`sandbox="allow-scripts"` + 严格 CSP）内联 UMD 录制器可以独立工作，经 `postMessage` 把增量事件送回父页；父页 vendor `rrweb.umd.min.js` + Replayer `style.min.css` 回放。只在 `?record=1` 时服务端内联 ~281KB 录制库，普通预览保持提交原文；事件上限 3000，来源 / matchId / player 三重校验。
- **Motion Canvas（`7b91435`，MIT）**：对照其时间轴/场景组织，继续用轻量 PIL 帧生成器实现淡入叠化与数据驱动图层，不引入 Canvas/Node 构建链。
- **测试**：`services/match/tests/test_highlight_spec.py`（9 项：故事板确定性/图层/旁白/校验/真实 1080×1920 渲染/路由）；`test_broadcast_surfaces.py` 叠加层生命周期契约；`test_web_coding_arena.py` 录制注入与 CSP 测试；浏览器实测叠加层生命周期、操作回放与战报故事板按钮。

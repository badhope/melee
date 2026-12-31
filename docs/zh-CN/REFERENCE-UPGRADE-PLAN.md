# melee 开源对标升级计划（已归档）

> 状态：v2.11.0–v2.16.0 各阶段均已发布，本文保留作历史对照记录。
> 2026-12-30 · 目标版本 v2.11.0 → v2.16.0
> 原则：先克隆读源码，再写对照笔记，最后按「小步可验收」落地；不整仓引入、不盲抄，运行时依赖必须过许可证 / 体积 / 全量门禁。

## 一、要解决的问题（来自上一轮真实测试与审计）

| # | 现有问题 | 对标参考 | 落到哪个版本 |
|---|---|---|---|
| 1 | 非棋类专用场景只有场景状态变化，Coup 暗杀、黑手党出局、海战棋击沉、吹牛骰开盅没有刚体碎屑 | cannon-es 已有能力 + Theatre.js 的「事件 → 编排序列」思路 | v2.11.0 |
| 2 | Web Coding 双笔记本偏小、德州扑克牌桌偏远，关键事件没有镜头冲击/闪光 | Theatre.js 镜头/灯光关键帧；pmndrs/postprocessing 效果链 | v2.11.0 / v2.12.0 |
| 3 | 3D 导播是手写补间集合，没有声明式「舞台序列」；后期只有 Bloom + 自写调色 | Theatre.js、pmndrs/postprocessing（含 SMAA/DoF/SSAO 等） | v2.12.0 |
| 4 | Web Coding 的「可访问性 10 分」是关键词打分，不是客观审计 | axe-core 规则引擎 + Lighthouse 审计口径 | v2.13.0 |
| 5 | eval-v2 任务、评分、沙箱耦合在代码里；缺少冻结清单与可比版本 | Inspect AI 的 Dataset/Solver/Scorer/Sandbox 抽象与 EvalLog；Terminal-Bench 的版本化任务 + 容器验证 | v2.14.0 |
| 6 | 多人/组队赛制（黑手党、Codenames、Coup）榜单只按胜场，无法区分角色贡献 | Kaggle Game Arena 的 GTE 分角色评分；Werewolf Arena 的竞价发言 | v2.15.0 |
| 7 | 高光短片、OBS 叠加层、Web Coding 预览回放仍偏手写 | Motion Canvas / Editly 的声明式出片；CasparCG 的模板契约；rrweb 的会话回放 | v2.16.0 |

## 二、参考仓库（逐个克隆到 `_references/`，只读对照，不进 melee 仓库）

克隆策略：`git clone --depth 1`；统一记录 `repo URL / commit / 日期 / LICENSE` 到 `docs/zh-CN/REFERENCE-NOTES.md`。已克隆的仓库见 `_references/`，clone 结果以实际日志为准。

| 优先级 | 仓库 | 主要学什么 | 许可证处理 |
|---|---|---|---|
| P0 | UKGovernmentBEIS/inspect_ai | Task 组成：Dataset / Solver / Scorer / Sandbox；EvalLog；Inspect View 的日志结构 | MIT，可借鉴实现 |
| P0 | harbor-framework/terminal-bench（回退 laude-institute/terminal-bench） | 版本化任务集、容器隔离验证器、可复现 manifest | 看仓库 LICENSE，只借鉴任务结构与验证思路 |
| P0 | theatre-js/theatre | 镜头/灯光/材质的关键帧序列、预览编辑、运行期只带 core | Studio 为 AGPL，只做开发期参考；不把 Studio 代码带进运行时 |
| P0 | pmndrs/postprocessing | EffectComposer + 多效果链：Bloom/SMAA/Vignette/Noise/DOF/SSAO 的组织方式 | zlib，验收后可作为依赖或借鉴实现（保留版权声明） |
| P0 | dequelabs/axe-core | WCAG 2.0–2.2 A/AA/AAA 规则、违规/通过/待人工复核三态 | MPL-2.0；若 vendor 进前端需带 LICENSE 并登记 NOTICE |
| P0 | LeonGuertler/TextArena | 环境接口、TrueSkill、 多语言与排行榜；对比现有适配层 | MIT |
| P1 | modelscope/agentscope | 多智能体消息分组（MsgHub）、主持人/私聊/并发调度、狼人杀示例 | Apache-2.0，借鉴架构思路 |
| P1 | google/werewolf_arena | 狼人杀评测、竞价式发话顺序、Arena 赛制 | Apache-2.0（以仓库实际为准） |
| P1 | google-deepmind/open_spiel | n 人/不完美信息/同时行动游戏 API 与 70+ 环境；适配器规范 | Apache-2.0，参考适配器写法 |
| P1 | rrweb-io/rrweb | 快照 + 增量事件 + 回放器；用于 Web Coding 预览会话回放 | MIT |
| P1 | motion-canvas/motion-canvas；mifi/editly | 代码生成说明动画 / 声明式 ffmpeg 出片 | MIT / MIT（以仓库实际为准） |
| P2 | balrog-ai/BALROG | 长程游戏 Agent benchmark 的细粒度指标 | MIT |
| P2 | a16z-infra/ai-town | 角色记忆、关系、社交模拟的展示方式 | MIT |
| P2 | colyseus/colyseus | 房间、匹配、状态 schema 增量同步 | MIT |
| P3 | CasparCG/server | HTML 模板 `update/play/stop` 契约、Preview/Take 播控流程 | 只读参考文档与接口，不引 C++ 服务 |

## 三、分阶段执行

### Phase 0 · 参考库与对照笔记（先做）
- 逐个浅克隆 P0→P3 仓库，记录 commit / 日期 / LICENSE。
- 每个仓库写一页对照笔记：**它怎么解决 → melee 对应文件 → 可搬的最小改动 → 不搬什么**。
- 产出 `docs/zh-CN/REFERENCE-NOTES.md`（双语文档后续同步）；不提交 `_references/`。
- 验收：clone 日志齐全；至少 P0 六个仓库有明确「采用/不采用」结论。

### v2.11.0 · 3D 非棋类物理与镜头修复（承接上一轮欠账）
**参考：** Theatre.js 序列化思路 + cannon-es 现有刚体层。
- 在 `arena3d.js` 建立特殊场景「关键事件检测 → 特效 cue」：不依赖具体场景内部实现，对前后 `view` 做差异识别，统一调用 `rigidEffects.burst()`：
  - Coup：暗杀/淘汰/揭露（红/金碎屑）
  - 秘密黑手党：夜晚击杀/白天投票出局（青/红碎屑）
  - 海战棋：命中/击沉（青/红）
  - 吹牛骰：开盅/质疑成功（金色骰点碎屑）
  - Codenames：翻出刺客/正确词（红/青）
- 扩展 `arena3d-rigid.js`：`burst(x, z, color, opts)` 支持 `count / scale / up / spread` 预设；新增 `impact`（短促镜头弹簧冲击 + 曝光闪白）并受 `reducedMotion` 与画质档限制。
- 镜头/尺度：Web Coding 场景拉近并放大双屏；德州扑克拉近；重新截 1280×720 与 390×844 验收图。
- 测试：新增 `test_arena_special_physics.py`；扩 `arena3d-quality.test.mjs`；Playwright 实测 6 个非棋类场景触发 `dataset.physics=burst` 且零报错。
- 验收：全量门禁 ALL GREEN；三端同步 + tag `v2.11.0`；部署 melee-hk 并公网验证；拍一段非棋类物理 demo。

### v2.12.0 · 3D 导播序列与后期升级
**参考：** Theatre.js（keyframe sequence / 镜头与灯光编排）、pmndrs/postprocessing（效果链）。
- 新增 `stage-sequence.js`：声明式舞台序列（`intro / capture / winner / round-win` 等 cue → 相机、灯光、爆炸/礼花、闪白、VFX 强度关键帧），替代散落的临时 tween；支持 `reducedMotion` 与低画质降级。
- 评估并接入 `postprocessing`：优先替换 Bloom/调色链或补 SMAA（作为 MSAA 不可用时的回退）/DOF 高档效果；先做体积与 SwiftShader 实测，超出 gzip 预算就只借设计不引库。
- 测试：新增舞台序列单测与截图验收；体积预算门禁保持 JS ≤ 500 KiB、总 ≤ 720 KiB。
- 验收：全量门禁 ALL GREEN；三端同步 + tag `v2.12.0`；浏览器实测 low/medium/high/ultra 零报错。

### v2.13.0 · Web Coding 客观评分（axe-core 化）
**参考：** axe-core（WCAG 规则）、Lighthouse 审计口径。
- 将 `engine/web_coding.py` 的四维评分拆为「确定性启发式 + 可选客观审计」：a11y 维度接入 axe-core（优先在浏览器 sandbox 内跑真实规则；服务端环境不允许时做明确降级的静态规则子集，并在成绩详情标注模式）。
- 违规按 impact 扣分（critical/serious/moderate/minor），保留「结构门禁不过则 0 分」的硬约束；详情返回违规规则 ID（如 `image-alt`、`label`、`color-contrast`）便于解释与复现。
- 测试：新增 axe-core 规则映射单测、分数单调性与回退模式测试；用真实合格/不合格 HTML 样本验证。
- 验收：全量门禁 ALL GREEN；三端同步 + tag `v2.13.0`；部署验证。

### v2.14.0 · 评测内核 Inspect AI / Terminal-Bench 化
**参考：** Inspect AI（Dataset/Solver/Scorer/Sandbox + EvalLog）、Terminal-Bench（冻结任务集 + 容器验证）。
- 新增 `evaluation/manifest.py`：把 eval-v2 的题集（2.18 起 35 题、9 赛道）、评分器版本与任务哈希冻结为 `suite-v2-<date>` manifest；`eval_runs` 记录 `manifest_hash`；榜单只比较同一 manifest（跨版本不混榜）。
- 对齐 Inspect 的概念：任务定义中显式声明 `dataset / solver / scorer / sandbox` 字段，新增 `/eval/manifest` 与 `/eval/runs/{id}/log`（EvalLog 风格的 samples + scores + token 使用 + sandbox 隔离声明）。
- 多轮交互环境与 Terminal-Bench 的验证方式对齐：每条任务声明验证器、超时、只读沙箱策略、禁止网络；在 runner 日志里落 `verifier_version`。
- 测试：manifest hash 稳定性、跨版本榜单隔离、旧 run 兼容处理、API 契约测试。
- 验收：全量门禁 ALL GREEN；三端同步 + tag `v2.14.0`；部署验证。

### v2.15.0 · 多人/组队分角色评分与社交赛制
**参考：** Kaggle Game Arena GTE 分角色评分、Werewolf Arena 竞价发言、AgentScope 消息分组。
- 针对 `secret-mafia / coup / codenames` 等多人赛制，新增「角色/阵营贡献」统计：从事件日志推导每个模型的角色、存活轮次、关键动作（投票/击杀/护盾/猜词），用团队胜负作 credit assignment，生成 roleStats 与分角色评分，不污染单挑 Elo。
- 榜单与对局洞察新增「分角色表现」区（狼人/村民/预言家/医生；Coup 角色；Codenames 队长/队员），并在 API 中暴露。
- 评估 Werewolf Arena 的「竞价发言」：以可选配置实现或先出实验报告（不改默认规则，避免破坏既有事件契约）。
- 测试：固定回放事件 → 角色贡献断言；榜单聚合一致；UI/双语文案与 a11y 巡检。
- 验收：全量门禁 ALL GREEN；三端同步 + tag `v2.15.0`；部署验证。

### v2.16.0 · 回放 / 高光 / 转播层（已完成）
**参考：** rrweb、Motion Canvas/Editly、CasparCG。
- OBS 叠加层：按 CasparCG HTML 模板契约补齐 `window.meleeOverlay.update / play / stop` 生命周期函数与文档，保持现有 DOM 结构兼容。
- 高光短片：借鉴 Editly 的声明式 JSON 剪辑（镜头/字幕/转场/旁白），把 `render.py` 的固定模板抽为数据驱动的 highlight spec；产出 1080×1920 短片与一份 `storyboard.json` 便于复现。
- Web Coding 预览回放：调研 rrweb 录制 iframe 交互的可行性，可行则加「操作回放」；不可行则记录原因。
- 测试：叠加层生命周期单测 + 渲染产物可重复；不引入超大依赖。
- 验收：全量门禁 ALL GREEN；三端同步 + tag `v2.16.0`；部署验证。

## 四、每版固定门禁与交付规则
1. 本地全量门禁 ALL GREEN（pytest / coverage / UI / 对比度 / i18n / a11y / gzip / 验收 / 韧性 / 前端单测 / 视觉回归 / ruff / bandit / licenses / contract / CVE / Docker / installer）。
2. 版本号语义化；`CHANGELOG`、`ROADMAP`、`PROJECT-BASELINE`、`STATUS`、`README` 双语文档同步。
3. 每版独立 commit + tag，推 GitHub / Gitee / GitCode 三端，部署 melee-hk 并公网验证；不重打 Windows 二进制（安装包保持未签名）。
4. 每版做一次真实浏览器验收并保留截图/视频到项目交付目录；不提交 `_references/` 到公开仓。
5. 任何第三方代码进仓库：先确认 LICENSE，再登记 NOTICE / 许可证审计，再进依赖或 vendor。

## 五、先看结论（本计划的核心取舍）
- 最值得「真接进来」的库：**axe-core、postprocessing、Theatre.js（只学序列/开发期思路）、Inspect AI 的任务抽象、Terminal-Bench 的冻结任务集、OpenSpiel 适配器的接口**。
- 只借设计不引运行时：**Theatre Studio、AgentScope 框架本体、CasparCG、Kaggle Game Arena 平台（无单一开源仓）**。
- 最直观的体验修复优先级：**非棋类物理碎屑 → 镜头拉近/冲击 → 导播序列 → axe-core 评分 → 评测 manifest → 分角色评分**。
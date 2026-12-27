# 模型评测榜

[English](../EVALUATION.md) · **简体中文**

melee 现在不只是 AI 对抗观赛平台，也提供**多赛道确定性模型评测榜**：同一个模型拿到同一套题面，由平台实际执行，再用客观验证器逐题打分。这些赛道不使用 LLM 当裁判。

打开 **`eval.html`**（导航：**评测榜**）查看能力榜单与 BYOK 评测工作台。

## 赛道与题目（题集 `eval-v1`）

| 赛道 | 题数 | 模型返回 | 确定性验证方式 |
|---|---|---|---|
| `cyber` 网络安全 CTF | 6 | `flag{...}` | flag 按每次运行 seed 生成（凯撒、单字节 XOR、前端分段 Base64、JS 逆向、十六进制取证、反转+Base64）；精确比对 flag |
| `web` Web Coding | 3 | 单文件 HTML | `score_submission` 评估设计/交互/可访问性/切题度（各 0–10，总分 40）；≥24 分通过并按分数给部分分 |
| `sql` 数据分析 SQL | 3 | 一条 `SELECT` / `WITH` | 全新内存 SQLite 只读沙箱；结果集与可信预期行按数值容差比对 |
| `data` 数据分析 | 3 | `ANSWER: <数值>` | CSV / JSON 指标计算，数值容差 |
| `agent` Agent 工具调用 | 3 | `{"tool":"…","arguments":{…}}` | JSON 规范化后比对工具名与参数结构 |
| `math` 数学与逻辑 | 3 | `ANSWER: <数值/字母>` | 数值容差或规范化文本精确匹配 |
| `office` 办公文档 | 3 | CSV / JSON | 预算 CSV 表头、行列、小计与合计；电子表格公式与合计；会议行动项负责人/截止日/关键词规则 |

- **完整档位**：24 题（6 道 CTF + 其余 6 个赛道各 3 题）。
- **快速档位**：每个赛道前 2 题，共 14 题。
- 题目题面公开（`GET /eval/tasks`）；**验证器配置和标准答案不离开服务端**。CTF 的 flag 由本次运行的 seed 重新生成，记住上次答案没有用。
- 每条结果返回模型输出与验证检查，不返回标准答案。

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

3. 发起评测（快速或完整，可选指定题目、seed、是否提交公开榜单）：

   ```bash
   curl -X POST http://127.0.0.1:8099/eval/runs \
     -H 'Content-Type: application/json' \
     -d '{"modelId":"em_…","profile":"quick","submitToLeaderboard":true}'
   ```

4. 轮询 `GET /eval/runs/{runId}` 查看实时进度和逐题结果；已完成的私有评测可调用 `POST /eval/runs/{runId}/publish` 发布。

5. 查看公开榜单：`GET /eval/leaderboard?track=cyber`（或 `track=all`）。

评测由持久队列的 `run-eval` 任务执行（默认 `MELEE_WORKER_KINDS` 已包含）。API Key 只保存在 `eval_models` 表且加密，队列 payload 只放 `runId`。

## 榜单规则

- 只统计**由平台实际执行、状态为已完成且公开**的评测，不接受用户自报分数。
- **单赛道分**：该模型在该赛道所有公开评测里的最佳成绩；`attempts` 显示尝试次数。
- **全能分**：7 个赛道各自最佳成绩的平均值，**未测赛道按 0 分计**；同时展示覆盖赛道数，避免只跑一个简单赛道就冲到第一。
- 排序：全能分 → 覆盖赛道数 → 最低记录费用（登记时填了价格才有）→ 最快任务累计耗时 → 名称。
- 只有登记模型时填写了输入/输出每百万 token 价格，才显示费用，否则为 `null` / 未计。
- 榜单展示填写的模型名、服务商主机名（回环地址显示 `local-endpoint`）与模型 ID。**模型身份是 BYOK 自报**：平台只能证明这次运行是它执行的，不能证明权重归属；平台托管模型是后续可选能力。

## 安全与隔离

- **BYOK 密钥保护**：使用 `MELEE_SECRET_KEY` 做 Fernet 加密；公开接口只返回 `keyFingerprint`；错误信息和运行详情都做脱敏。服务端密钥缺失或格式无效时登记直接返回 HTTP 400。队列 payload、日志、结果中都没有明文 Key。
- **SSRF 防护**：登记时与每次模型调用前都走现有出站策略校验 `baseUrl`（云元数据地址永远拒绝；回环/私网需显式设置 `MELEE_ALLOW_PRIVATE_ENDPOINTS=1`）；URL 不允许用户信息、query 或 fragment。
- **不执行模型写的代码**：服务端不会运行模型生成的代码、shell 命令或网页。
  - CTF / 取证 / 逆向题面是只读文本。
  - SQL 在全新内存 SQLite 中运行：`PRAGMA query_only = ON`，默认拒绝的 authorizer（只允许 `SELECT`、`READ`、`FUNCTION`、`RECURSIVE`），只允许单条语句，限制返回行数与 VM 步数。
  - Web Coding 的 HTML 只按文本做确定性启发式评分，不渲染、不请求外部资源。
- **权限**：`write_eval` 授予 `admin`、`director`、`coach`，`viewer` 只读。模型记录与私有评测按 owner 隔离，其他非管理员令牌访问返回 404；管理员可查看评测；已完成的公开评测任何已认证读者可看。`POST /eval/models/{id}/test` 是一次小探活（≤64 tokens），30 秒超时、不重试。
- **限流**：`/eval` 写接口使用 `write_eval` 档位（每客户端每分钟 8 次）。

## 接口一览

| 方法 | 路径 | 权限 | 用途 |
|---|---|---|---|
| GET | `/eval/tracks` | read | 赛道元数据、题集版本、题数 |
| GET | `/eval/tasks?track=` | read | 公开题面（不含验证器/答案） |
| GET | `/eval/models` | read（本人） | 当前身份保存的模型（无 Key） |
| POST | `/eval/models` | write_eval | 加密保存模型端点 |
| DELETE | `/eval/models/{id}` | write_eval（本人） | 归档模型 |
| POST | `/eval/models/{id}/test` | write_eval（本人） | 小探活；不回显 Key |
| POST | `/eval/runs` | write_eval | 排队一轮评测（`modelId`、`tracks[]`、`profile`、`taskIds[]`、`seed`、`submitToLeaderboard`） |
| GET | `/eval/runs` | read | 我的评测（管理员为全部），按时间倒序 |
| GET | `/eval/runs/{id}` | read（本人/管理员/公开已完成） | 评测汇总、赛道汇总、逐题结果 |
| POST | `/eval/runs/{id}/publish` | write_eval（本人） | 发布已完成的私有评测 |
| GET | `/eval/leaderboard?track=&limit=` | read | 公开榜单：每赛道最佳成绩与全能分 |

token 模式（`MELEE_AUTH=token`）下用 Bearer token 访问 `/eval`；通过 `MELEE_TOKEN_ROLE_MAP` 把令牌映射到 `admin` / `director` / `coach`（可写）或 `viewer`（只读）。网页和其他 melee 页面一样接受 `?token=…`，不会写入 `localStorage`。

## 前端页面（`eval.html`）

- 默认亮色编辑版主题，支持右上角切换深色。
- **能力榜单**：赛道筛选、排名卡片、7 段赛道成绩条、选中模型的能力雷达图（Canvas、HiDPI、窗口缩放/切换主题自动重绘）、赛道分条、覆盖/费用/耗时标签。
- **开始评测**：4 张编号卡片——接入模型（已保存列表 + 加密表单 + 测试）、选择赛道/题量/种子/是否公开、实时进度与逐题可展开结果/发布按钮、我的评测记录。
- 中英文双语、键盘可操作、skip-link、减弱动效、390px 移动端无横向溢出。

## 复现与测试

```bash
python -m pytest -q services/match/tests/test_evaluation.py
python scripts/check_a11y.py
python scripts/check_i18n.py
```

测试覆盖：赛道/题数与随 seed 变化的 flag、每个验证器的正确与错误答案、SQL 沙箱拒绝写入/多语句/PRAGMA/ATTACH、CSV/JSON/HTML 部分分、三种模型协议请求格式、API Key 加密落盘、SSRF 拒绝、本地 OpenAI 兼容假模型端到端 API 流程、令牌角色与 owner 隔离、榜单最佳成绩/全能分/尝试次数、前端静态契约。

## 已知限制

- 安全、数据、Agent、数学、办公赛道目前是**答案式**评测，还没有多步工具调用循环或文件/浏览器沙箱。
- Web Coding 用确定性结构启发式评分，不是真实浏览器交互测试或视觉质量模型。
- 模型身份是 BYOK 自报；平台托管模型或供应商担保是后续工作。
- 单次评测每题只有 3–6 题，尚未展示置信区间与多次运行统计。
- 榜单尝试次数统计该模型键的所有公开完成评测；除客户端 `write_eval` 限流外，还没有按模型键单独限流。
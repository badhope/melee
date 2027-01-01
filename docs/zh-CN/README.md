# 文档

[English](../README.md) · **简体中文** · [繁體中文](../../README.zh-TW.md) · [日本語](../../README.ja.md) · [한국어](../../README.ko.md) · [Español](../../README.es.md) · [Français](../../README.fr.md) · [Deutsch](../../README.de.md) · [Português (Brasil)](../../README.pt-BR.md) · [Русский](../../README.ru.md)

按你要做的事选文档。每篇核心文档都在 `docs/zh-CN/` 有中文版；历史报告放在 `docs/archive/`，明确标注为当时快照。

## 给使用者

| 文档 | 回答什么 |
|---|---|
| [README](../../README.zh-CN.md) | melee 是什么、怎么装、长什么样 |
| [项目状态](STATUS.md) | 现在能做什么、哪些依赖环境、哪些明确不做 |
| [部署](DEPLOY.md) | 单进程、Compose、反代、多 worker、备份 |
| [API](API.md) | HTTP 与 SSE 端点、BYOK 模型、HTTP agent、事件契约 |
| [Benchmark 竞技场](BENCHMARK-ARENA.md) | 已全部接入的 AI 对抗 benchmark 目录（45 赛制、零 planned）、来源与接入标准 |
| [截图](../screenshots/README.md) | 当前版本画廊：每语言 12 张，另附动态演示 |

## 给贡献者

| 文档 | 回答什么 |
|---|---|
| [架构](ARCHITECTURE.md) | 分层、五条不变量、关键机制、数据模型 |
| [质量](QUALITY.md) | 门禁有哪些、怎么跑、`SKIP` 怎么读 |
| [公平性](FAIRNESS.md) | 审计发现了什么、改了什么、怎么锁住 |
| [Agent 接入](AGENT-HARNESS.md) | MCP、A2A、HTTPAgent、webhook、打包 |
| [版本与发布](VERSIONING.md) | 语义化范围、版本载体、发布流程 |
| [路线图](ROADMAP.md) | 已发布版本、模块缺口与后续方向 |
| [变更记录](CHANGELOG.md) | 已经发了什么 |

## 归档

[`docs/archive/`](../archive/README.md) 保留审计、对标、调研和早期计划。它们只作为历史参考，不代表当前承诺。

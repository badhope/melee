# melee 项目基线（Project Baseline）

> 这是全团队唯一的信息锚点。基线版本以远程 `main` 已发布的提交为准；工作树里的未提交改动只能标为“进行中”，不能写成已交付。
>
> 远端基线：tag `v2.24.0`（Front Door: ten-language README, 24-second motion tour, rebuilt gallery from the current 3D studio, brand assets and repository cleanup; annotated tag object `8772536`, release commit `e621a3a`）
> 基线日期：2027-01-01
> 维护规则：每次发版同时更新本文件、`CHANGELOG.md` 与 `services/match/version.py`；三处版本必须一致。

## 1. 当前核心状态

| 项 | 当前值 | 说明 |
|---|---|---|
| 产品定位 | AI 原生可视化对抗观赛平台 | 不是模型排行榜，也不是通用评测集；核心是“一场对抗如何发生、为什么发生、教练能否改变它” |
| 已发布版本 | `2.24.0` | 三平台（GitHub / Gitee / GitCode）`main` 与 tag `v2.24.0`。门面发布——`README.md`/`README.zh-CN.md` 重写并新增 8 种语言 README（共 10 种）、24 秒真实浏览器动态演示（`docs/video/demo-{en,zh}.gif`/`.mp4`）、每语言 12 张用当前 3D 演播室重拍的新截图与品牌头图/社交卡，旧截图/旧视频/旧脚本/旧 v1.x GitHub Release 全部清理；全量门禁、三端同步、melee-hk 部署与公网核验；未重打 Windows 二进制，安装包未签名；外部阻塞不变（签名证书、平台托管模型） |
| 2.24.0 gate | 1858 passed / 1 skipped | Lines 93.05%, branches 85.67%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 324.6/720 KiB (html 30.0, css 40.9, js 253.7), acceptance 38/0 (45 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.24.0; ruff/bandit (0 medium)/licenses/contract/CVE (1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2240.log`) |
| 2.23.0 gate | 1851 passed / 1 skipped | Lines 93.04%, branches 85.64%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 324.6/720 KiB (html 30.0, css 40.9, js 253.7), acceptance 38/0 (45 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.23.0; ruff/bandit (0 medium)/licenses/contract/CVE (1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2230.log`) |
| 2.22.0 gate | 1837 passed / 1 skipped | Lines 93.25%, branches 86.09%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 302.5/720 KiB (html 28.3, css 37.5, js 236.7), acceptance 38/0 (45 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.22.0; ruff/bandit (0 medium)/licenses/contract/CVE (1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2220.log`) |
| 2.19.0 gate | 1808 passed / 1 skipped | Lines 93.19%, branches 86.08%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 300.8/720 KiB (html 28.3, css 37.5, js 235.0), acceptance 38/0 (45 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.19.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2190.log`) |
| 2.18.0 gate | 1795 passed / 1 skipped | Lines 93.17%, branches 86.01%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 296.4/720 KiB (html 27.8, css 37.0, js 231.6), acceptance 38/0 (45 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.18.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2180.log`) |
| 2.17.0 gate | 1781 passed / 1 skipped | Lines 93.1%, branches 85.88%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 296.4/720 KiB (html 27.8, css 37.0, js 231.6), acceptance 38/0 (45 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.17.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2170.log`) |
| 2.16.0 gate | 1678 passed / 1 skipped | Lines 91.2%, branches 85.87%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 296.0/720 KiB (html 27.8, css 37.0, js 231.2), acceptance 38/0 (35 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.16.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2160.log`) |
| 2.15.0 gate | 1665 passed / 1 skipped | Lines 93.0%, branches 85.67%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 291.7/720 KiB (html 27.5, css 36.8, js 227.4), acceptance 38/0 (35 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.15.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2150.log`) |
| 2.14.0 gate | 1658 passed / 1 skipped | Lines 93.06%, branches 85.87%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 289.9/720 KiB (html 27.1, css 36.8, js 226.0), acceptance 38/0 (35 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.14.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2140.log`) |
| 2.13.0 gate | 1654 passed / 1 skipped | Lines 93.0%, branches 85.81%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 289.5/720 KiB (html 27.0, css 36.8, js 225.7), acceptance 38/0 (35 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.13.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2130.log`) |
| 2.12.0 gate | 1646 passed / 1 skipped | Lines 93.24%, branches 86.13%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 289.2/720 KiB (html 27.0, css 36.8, js 225.4), acceptance 38/0 (35 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.12.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2120.log`) |
| 2.11.0 gate | 1641 passed / 1 skipped | Lines 93.24%, branches 86.13%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 286.4/720 KiB (html 27.0, css 36.8, js 222.6), acceptance 38/0 (35 games), resilience 15/0, frontend 74/74, visual regression 4 shots zero diff, installer template v2.11.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2110.log`) |
| 2.21.0 gate | 1810 passed / 1 skipped | Lines 93.22%, branches 86.12%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 302.3/720 KiB (html 28.3, css 37.5, js 236.5), acceptance 38/0 (45 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.21.0; ruff/bandit (0 medium)/licenses/contract/CVE (1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2210.log`) |
| 2.20.0 gate | 1809 passed / 1 skipped | Lines 93.2%, branches 86.13%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 301.9/720 KiB (html 28.3, css 37.5, js 236.1), acceptance 38/0 (45 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.20.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2200.log`) |
| Working tree | clean | v2.24.0 已发布（release commit `e621a3a`，tag 对象 `8772536`），三端同步、GitHub Release 与 melee-hk 均核验，发布记录随本文档提交 |
| 2.10.0 gate | 1635 passed / 1 skipped | Lines 93.24%, branches 86.16%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 282.1/720 KiB (html 27.0, css 36.8, js 218.3), acceptance 38/0 (35 games), resilience 15/0, frontend 67/67, visual regression 4 shots zero diff, installer template v2.10.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-2100.log`) |
| 2.9.0 gate | 1627 passed / 1 skipped | Lines 93.22%, branches 86.14%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 275.3/720 KiB (html 27.0, css 36.8, js 211.5), acceptance 38/0 (35 games), resilience 15/0, frontend 67/67, visual regression 4 shots zero diff, installer template v2.9.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-290.log`) |
| 2.8.0 gate | 1623 passed / 1 skipped | Lines 93.24%, branches 86.16%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 271.8/720 KiB (html 27.0, css 36.8, js 208.0), acceptance 38/0 (35 games), resilience 15/0, frontend 65/65, visual regression 4 shots zero diff (home baselines refreshed with the CC0 skyline), installer template v2.8.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-280.log`) |
| 2.7.0 gate | 1617 passed / 1 skipped | Lines 93.22%, branches 86.11%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 268.5/720 KiB (html 26.9, css 36.7, js 204.9), acceptance 38/0 (35 games), resilience 15/0, frontend 65/65, visual regression 4 shots zero diff (home baselines refreshed for the new mini stage), installer template v2.7.0; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-270.log`) |
| 2.6.3 gate | 1617 passed / 1 skipped | Lines 93.24%, branches 86.16%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 265.8/720 KiB (html 26.9, css 36.7, js 202.2), acceptance 38/0 (35 games), resilience 15/0, frontend 65/65, visual regression 4 shots zero diff, installer template v2.6.3; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-263.log`) |
| 2.6.2 gate | 1606 passed / 1 skipped | Lines 93.19%, branches 86.12%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 264.8/720 KiB (html 26.9, css 36.7, js 201.2), acceptance 38/0 (35 games), resilience 15/0, frontend 62/62, visual regression 4 shots zero diff, installer template v2.6.2; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-262.log`) |
| 2.6.1 gate | 1602 passed / 1 skipped | Lines 93.19%, branches 86.12%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 264.8/720 KiB (html 26.9, css 36.7, js 201.2), acceptance 38/0 (35 games), resilience 15/0, frontend 62/62, visual regression 4 shots zero diff, installer template v2.6.1; ruff/bandit/licenses/contract/CVE(1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-261.log`) |
| 2.6.0 gate | 1596 passed / 1 skipped | Lines 93.20%, branches 86.15%; UI audit Chromium 49/49 (Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 264.5/720 KiB (html 26.9, css 36.7, js 200.9), acceptance 38/0 (35 games), resilience 15/0, frontend 60/60, visual regression 4 shots zero diff, installer template v2.6.0; ruff/bandit/licenses/contract/Docker/installer passed; OSV passed on retry (initial 503; 1 moderate Pillow GHSA-rr9w-vmjp-9cg9); ALL GREEN (`/tmp/melee-verify-260.log` + `/tmp/melee-verify-260-rest.log`) |
| 运行时 | Python 3.12 / FastAPI / SQLite / SSE | 单进程可跑，Windows 安装包与 Linux 服务同一套代码 |
| 前端 | 零构建静态页 + REST/SSE | `apps/web/` 直接挂服务根路径，无 npm 运行时依赖 |
| 事件真相 | append-only event log | 直播、回放、战报、导播、OBS、嵌入页共用同一份事件流；引擎不决定画面 |
| 1.11.1 门禁 | 1128 passed / 1 skipped | 行覆盖 93.45%、分支 85.33%；审计 39/39（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 23/23；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.13.1 门禁 | 1220 passed / 1 skipped | 行覆盖 93.23%、分支 85.56%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 30/30；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.13.4 门禁 | 1223 passed / 1 skipped | 行覆盖 93.23%、分支 85.56%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 38/38；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.14.0 门禁 | 1316 passed / 1 skipped | 行覆盖 93.00%、分支 85.37%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 42/42；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.19.0 gate | 1498 passed / 1 skipped | Lines 92.66%, branches 85.41%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, acceptance 38/0 (34 games), resilience 15/0, frontend 54/54; ruff/bandit/licenses/contract/CVE/Docker passed |
| 1.19.1 gate | 1504 passed / 1 skipped | Lines 92.64%, branches 85.39%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, acceptance 38/0 (34 games), resilience 15/0, frontend 54/54; ruff/bandit/licenses/contract/CVE/Docker passed |
| 1.19.2 gate | 1509 passed / 1 skipped | Lines 92.64%, branches 85.39%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, acceptance 38/0 (34 games), resilience 15/0, frontend 54/54; ruff/bandit/licenses/contract/CVE/Docker passed |
| 1.19.3 gate | 1509 passed / 1 skipped | Lines 92.64%, branches 85.39%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, acceptance 38/0 (34 games), resilience 15/0, frontend 54/54; ruff/bandit/licenses/contract/CVE/Docker passed |
| 2.5.0 gate | 1589 passed / 1 skipped | Lines 92.85%, branches 86.03%; UI audit Chromium 49/49, Firefox 41/41 (WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip budget 264.5/720 KiB (html 26.9, css 36.7, js 200.9), acceptance 38/0 (35 games), resilience 15/0, frontend 60/60, visual regression 4 shots zero diff, installer template v2.5.0; ruff/bandit/licenses/contract/CVE(1 moderate)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-250.log`) |
| 2.4.0 gate | 1579 passed / 1 skipped | Lines 92.82%, branches 86.05%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, accessibility 0 problems across 9 pages, web gzip budget 257.0/720 KiB (html 25.4, css 35.4, js 196.2), acceptance 38/0 (35 games), resilience 15/0, frontend 60/60, visual regression 4 shots zero diff, installer template v2.4.0; ruff/bandit/licenses/contract/CVE(1 moderate)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-240.log`) |
| 2.3.0 gate | 1578 passed / 1 skipped | Lines 92.82%, branches 86.04%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, accessibility 0 problems across 9 pages, web gzip budget 254.6/720 KiB (html 25.2, css 35.3, js 194.1), acceptance 38/0 (35 games), resilience 15/0, frontend 60/60, visual regression 4 shots zero diff, installer template v2.3.0; ruff/bandit/licenses/contract/CVE(1 moderate)/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-230.log`) |
| 2.2.1 gate | 1575 passed / 1 skipped | Lines 92.78%, branches 85.95%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, accessibility 0 problems across 9 pages, web gzip budget 242.5/720 KiB (html 24.6, css 34.1, js 183.8), acceptance 38/0 (35 games), resilience 15/0, frontend 54/54, visual regression 4 shots zero diff, installer template v2.2.1; ruff/bandit/licenses/contract/CVE/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-221.log`) |
| 2.2.0 gate | 1574 passed / 1 skipped | Lines 92.81%, branches 86.00%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, accessibility 0 problems across 9 pages, web gzip budget 241.0/720 KiB, acceptance 38/0 (35 games), resilience 15/0, frontend 54/54, visual regression zero diff, installer template v2.2.0; ruff/bandit/licenses/contract/CVE/Docker/installer passed; ALL GREEN (`/tmp/melee-verify-220.log`) |
| 2.1.0 gate | 1571 passed / 1 skipped | Lines 93.35%, branches 86.28%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, accessibility 0 problems across 9 pages, web gzip budget 240.9/720 KiB, acceptance 38/0 (35 games), resilience 15/0, frontend 54/54, visual regression zero diff; ruff/bandit/licenses/contract/CVE/Docker/installer passed; ALL GREEN |
| 2.0.0 gate | 1555 passed / 1 skipped | Lines 92.91%, branches 85.73%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, accessibility 0 problems across 8 pages, web gzip budget 221.8/720 KiB, acceptance 38/0 (35 games), resilience 15/0, frontend 54/54, visual regression zero diff; ruff/bandit/licenses/contract/CVE/Docker/installer passed; ALL GREEN |
| 1.19.4 gate | 1510 passed / 1 skipped | Lines 92.64%, branches 85.39%; UI audit 49/49 (Chromium; Firefox/WebKit not installed locally, recorded as SKIP), contrast 26/26, i18n 20/0, acceptance 38/0 (34 games), resilience 15/0, frontend 54/54; ruff/bandit/licenses/contract/CVE/Docker passed |
| 1.18.0 门禁 | 1463 passed / 1 skipped | 行覆盖 92.48%、分支 85.19%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0（33 个赛制）、韧性 15/0、前端 53/53；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.17.0 门禁 | 1423 passed / 1 skipped | 行覆盖 92.67%、分支 85.29%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0（30 个赛制）、韧性 15/0、前端 53/53；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.16.0 门禁 | 1377 passed / 1 skipped | 行覆盖 92.85%、分支 85.22%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 巡检通过、验收 38/0（27 个赛制）、韧性 15/0、前端 50/50；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.15.0 门禁 | 1375 passed / 1 skipped | 行覆盖 92.88%、分支 85.24%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0（27 个赛制）、韧性 15/0、前端 46/46；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.13.3 门禁 | 1223 passed / 1 skipped | 行覆盖 93.20%、分支 85.52%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 38/38；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.13.2 门禁 | 1221 passed / 1 skipped | 行覆盖 93.23%、分支 85.56%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 31/31；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.13.0 门禁 | 1219 passed / 1 skipped | 行覆盖 93.23%、分支 85.56%；审计 47/47（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 30/30；新增 Jaeger 实测（单 trace 22 span）与 8 项移动端手势 CDP 检查；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.12.0 门禁 | 1205 passed / 1 skipped | 行覆盖 93.45%、分支 85.52%；审计 39/39（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 23/23；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.11.0 门禁 | 1109 passed / 1 skipped | 行覆盖 93.31%、分支 85.21%；审计 39/39、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 21/21；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.10.3 门禁 | 1108 passed / 2 skipped | 行覆盖 93.31%、分支 85.21%；审计 39/39、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 21/21；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.10.2 门禁 | 1108 passed / 1 skipped | 行覆盖 93.31%、分支 85.2%；审计 39/39、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 21/21；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.10.1 门禁 | 1106 passed / 2 skipped | 行覆盖 93.31%、分支 85.2%；审计 39/39、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 17/17；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.10.0 门禁 | 1106 passed / 2 skipped | 行覆盖 93.31%、分支 85.2%；审计 39/39、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 15/15；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.9.10 门禁 | 1092 passed / 1 skipped | 行覆盖 93.35%、分支 85.15%；审计 39/39、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 13/13 |
| 已知边界 | TextArena、Redis、ffmpeg、Docker、浏览器引擎按环境可选 | 缺失时对应能力降级，不阻断核心观赛链路 |

**当前风险**

- 3D 页依赖 WebGL；无 GPU/禁用 WebGL 的环境会进入明确的降级提示，不能把它当成“所有浏览器都能开 3D”。
- `arena3d.html` 的 import map 使用 CSP `sha256` 白名单；改 import map 必须同步改 `services/match/api.py` 的 hash，否则整页脚本被 CSP 拦截。
- 教练席只在真实直播、非导入场次开放；导入回放不允许“改写历史”。
- 1.13.4 门禁的 1 个 skip 是环境条件：fakeredis 不支持 limits 的 Lua 脚本；UI 审计的 firefox / webkit 两个内核本机未安装，明确记为 SKIP（chromium 49/49）。
- OSV 扫描（`--fail-on high`）放行但留有 1 条 moderate：Pillow 13.0.0 · GHSA-rr9w-vmjp-9cg9（ImageMath 整除/取模触发硬件异常，CVSS 4.0 本地低危）。上游暂无修复版本；项目只用 `Image`/`ImageDraw`/`ImageFont`，不调用 `ImageMath`。
- 1.10.3、1.11.0、1.11.1、1.12.0、1.13.0、1.13.1、1.13.2、1.13.3、1.13.4 与 1.14.0 已发布；新增提交必须先跑门禁，再移动/追加 tag 并三平台同步。原 `X33834`、`Morningstar202604` 两个 GitHub fork 已 404，不再计入同步面（README 徽章与发布链接已改指 `badhope/melee`）。

## 2. 已交付功能清单

以远程 `v2.6.3` 为准。

### 2.0.10 Deep-audit pass: language weights, idempotency race, login redirects, stream lifecycle (2.6.3)

- Language: `parse_accept_language` parses `q` weights, ignores `q=0`/malformed/out-of-range weights and keeps header order for ties (`test_deep_audit_263.py` matrix).
- Idempotency: `begin` now uses `BEGIN IMMEDIATE` around cleanup/lookup/placeholder insert, so concurrent same-key requests return 409 `IdempotencyInFlight` instead of a SQLite integrity error; in-flight/conflict/replay/abort/concurrency tests added.
- Frontend security/lifecycle: `safeNext` validates with URL against a fixed origin (backslash/protocol-relative/control/non-http(s) rejected; `auth.test.mjs`); SSE reconnect timers guarded; watch/webcoding close late streams after quick match switches; overlay seq-dedupes; `pageUrl` carries api/token/lang; eval refresh keeps selected sort; touch swipe resets on ignored targets.
- Cleanup: removed unused `cursor` in `roster.py` and redundant local `sqlite3` imports in `rehydrate.py`/`control.py`.

### 2.0.9 Deep-audit follow-up: atomic media, safe GC, JSON extraction (2.6.2)

- Media writes: `storage.atomic_write_bytes` uses a unique `tempfile.mkstemp` sibling + `os.replace`; `card.py` (BytesIO → atomic write), `render.py` (unique temp output with original extension → atomic replace, cleanup on failure) and `LocalStorage.write_bytes` use it; concurrent readers no longer see partial PNG/MP4 files.
- GC: `gc_media` replaces `"tmp" in path.name` with `_is_temp_file` (`.tmp-` prefix/`.tmp` suffix only); clips for a match ID containing `tmp` are kept.
- Evaluation: `verifiers._scan_json` decodes all candidates and returns the most substantial JSON value, so a prose `[1]` marker is not mistaken for the answer.
- Tests: new `test_deep_audit_262.py` (4 tests).

### 2.0.8 Deep-audit follow-up (2.6.1)

- Preview security: Web Coding preview CSP adds `sandbox allow-scripts` in `routes/platform.py`; `wcOpen` adds `noopener noreferrer`; scripted demo pages escape `player`, truncate the raw brief before escaping, remove the dead `palette[0] if False` branch and guard `localStorage` with try/catch.
- Frontend robustness: new `apps/web/src/storage.js` (`readStored` / `writeStored`) is used by watch, 3D, overlay and Web Coding pages so privacy modes and sandboxed frames fail soft.
- Outbound security: `outbound.open_no_redirect` rejects 3xx responses; `webhooks.py`, `cli.py`, `mcp_server.py` and `doctor.py` use it to block SSRF redirects to metadata / bearer-token leaks; MCP/CLI percent-encode IDs and query values; CLI default export filenames are sanitized.
- Dedup/dead code: `db.open_schema` reused in lineups/stages/venues; duplicate idempotency imports consolidated in `routes/matches.py`; removed `_b64e`/`_Ask`/`ASPECTS`/`WORDS`/`SHOT_WIDE`.
- Tests: `test_deep_audit_261.py` (5 tests) and `apps/web/test/storage.test.mjs` (2 tests); `test_web_coding_arena.py` asserts the preview sandbox CSP.

### 2.0.7 Repository-wide quality audit (2.6.0)

- **Dependencies (`requirements.txt`, `NOTICE`)**: pinned `tenacity==9.1.4`, `httpx-sse==0.4.3`, `beautifulsoup4==4.15.0`, `soupsieve==4.1.6`, `wcwidth==0.9.6`, `argon2-cffi==25.1.0`; license normalizer accepts Apache 2.0 metadata; Docker import audit no longer treats boto3 as an optional runtime dependency.
- **Ecosystem replacements**: `agents/retry.py` and `evaluation/client.py` use `tenacity.Retrying` while preserving budget/error semantics; `agents/llm.py` streams through `httpx-sse`; `engine/web_coding.py` extracts titles and counts DOM features with BeautifulSoup; `textfit.py` folds by `wcwidth`; `accounts.py` hashes with Argon2id and verifies/upgrades legacy v2.5.0 `scrypt$...` hashes once on successful login.
- **Shared modules / deduplication**: new `model_wire.py` is the single OpenAI/Anthropic/Gemini request/response layer (fixes Gemini `thought` parts leaking into final text) and is shared by live agents and eval client; new `engine/seat_game.py` centralizes seat lookup/forfeit/terminal helpers for Clobber, Five in a Row, Dots and Boxes, Nine Men's Morris, Tak and Coup; new `evaluation/models.py` breaks the `catalog ↔ tasks_v2` import cycle; `_FlagEnv` shares crypto challenge evaluation; `archive.find_by_source` is the single `(source, source_id)` lookup used by `live_episode` and `portable`; `GET /me` moved to `routes/auth_routes.py`; removed dead helpers and `S3Storage`/`storage_for`/`media_relative`/`copy_tree` (storage is documented local/shared-volume atomic media only).
- **Frontend/tooling**: `apps/web/package.json` `check` recursively syntax-checks every `.js` under `src/`; `login.js` comment and all version references synced to 2.6.0.
- **Tests & docs**: new `test_audit_v260.py` (7 tests) covers legacy hash upgrade, all three wire protocols, DOM title parsing/entities, `wcwidth` combining marks, `find_by_source` delegation and shared forfeit purity. ARCHITECTURE EN/ZH refreshed (35 games, accounts, eval subsystem, storage truth, data tables). No Windows binary rebuilt.

### 2.0.6 Local accounts: register / sign in, guests read-only (2.5.0)

- Backend (`accounts.py`, `routes/auth_routes.py`, `auth.py`, `routes/common.py`, `api.py`): new `MELEE_AUTH=account` mode stores `users` and `sessions` in SQLite. Passwords use per-user salted `scrypt` hashes; session tokens are 256-bit random values whose SHA-256 digests are stored and delivered in an `HttpOnly`, `SameSite=Lax` cookie (`MELEE_COOKIE_SECURE=on`, 30-day default lifetime, `MELEE_ACCOUNT_SESSION_DAYS`). `POST /auth/register` (201 + auto sign-in; no email verification code, format + uniqueness only; username 3–24 letters/digits/`_`/`-`/Chinese, password ≥6), `POST /auth/login` (username or email, case-insensitive), `POST /auth/logout`; login/register 12/min rate limit; account-mode write requests reject cross-origin `Origin`. `GET /me` adds `auth`, `authenticated`, `email`. Roles add `anonymous` (read only) and `user` (full in-site permissions); guest writes/operator endpoints return `401 请先登录`; `ticket_principal` lets guests watch/stream; jobs/scheduler/webhooks/director reads/diagnostics/ops move to `read_ops`.
- Frontend (`login.html` / `login.css` / `src/login.js` / `src/auth.js` / role/API/nav updates): bilingual responsive login/register page with tabs, client validation, localized backend errors and safe `next` redirect; topbar account menu (Sign in, or username + Sign out); guest `data-perm` controls disabled with `登录后使用` tooltip and links/quick-start redirect to login; `api.js` uses same-origin credentials and redirects 401 to `login.html?next=…`; operator pages redirect guests to sign in; token/off modes keep old UI. `login.html` joins accessibility and i18n page lists.
- Tests & docs: `test_accounts.py` (7 tests) covers password hashing, duplicate/validation guards, session lifecycle/revocation/expiry, guest read vs write denial, registration/login/logout cookie flow, CSRF origin and static token compatibility, frontend contract. Docs updated: `.env.example`, DEPLOY/PLATFORM/API/STATUS/ROADMAP/CHANGELOG/README (EN+ZH); version 2.5.0. No Windows binary rebuilt.

### 2.0.5 Repeat-run statistics, uncertainty bands & mean-score ranking (2.4.0)

- Backend (`evaluation/store.py` / `routes/eval.py`): `leaderboard` now aggregates all public completed `eval-v2` attempts per model/track. Track entries add `attempts`, `bestScore` (headline `score`), `meanScore`, sample `stddev` (null for n=1), two-sided 95% Student-t interval `ci95Low`/`ci95High` (t critical table df 1–30, normal 1.96 above, clipped 0–100) and task-level `passRate`; entries add `meanOverallScore`, `avgTrackStddev`, `repeatedTracks`, `totalAttempts`, and `runs` counts all distinct public completed runs. New `LEADERBOARD_SORTS` member `mean` ranks by per-track mean (or track-filtered context); invalid sorts still return 400.
- Frontend (`eval.html` / `eval.js` / `eval.css` / `i18n.js`): studio repeat selector (1 / 2 / 3 runs) with consecutive seeds, explicit-seed overflow guard (`≤ 2147483647 − (n−1)`), random base seed when unset, sequential queueing and batch status/toast; plan hint `tasks × runs`; board sort option "Mean score (repeat-aware)"; repeat badge + mean line per entry; capability bars draw CI band + mean marker with full best/mean/σ/CI/pass/attempts tooltip; stability summary and mean-overall tag; comparison table grows to 16 metric rows adding mean overall, repeated tracks and volatility (σ, lower is better); bilingual keys and 320/390 px mobile no-overflow.
- Contracts & durable audit: evaluation tests 20 (new repeat-statistics/CI/private-run/count/ranking-flip test); static frontend contract updated; fake-provider Playwright flow queued two runs (seeds 777/778), verified seed-overflow guard, both runs completing, repeat badges/mean markers, and `sort=mean`; all 35 arena3d scenes re-audited at medium quality (35/35 rendered, zero console/page errors); watch coach/share/theater and eval BYOK studio flows rechecked.

### 2.0.4 Eval board investigation tools, 3D sky/PBR materials & table physics (2.3.0)

- Eval board (`eval.html` / `eval.js` / `eval.css` / i18n): third **Tracks & tasks** tab with 8 track guide cards and the 31 public prompts (filtered by track); leaderboard search (name/provider/model ID), server-side `sort` (`overall` / `coverage` / `cost` / `latency` / `name`, unknown → 400), copy-link deep links (`track`, `sort`, `model`), comparison rail for up to 3 models with multi-series Canvas radar, legend and 13-row metric table (overall, coverage, lowest cost, fastest task, track wins + 8 tracks, best cell highlighted, mobile swipe hint); keyboard tabs and preserved focus; EN/ZH keys.
- 3D arena (`arena3d.js` / `arena3d-models.js` / `arena3d-textures.js` / `mini-stage.js` + `assets/arena/`): 10 new generated maps (2:1 2048×1024 equirectangular sky panorama; 1024² colour/normal/roughness sets for emerald felt, walnut wood and ivory marble; 22 maps total ~2.68 MB). Medium/high apply the sky panorama as a drifting blurred background + PMREM `scene.environment`; low and `?textures=off` keep procedural fallback. Materials cover platform tables, chess boards, Codenames grids, Coup table ring and pod cushions, plus the home/watch mini-stage.
- Physics (`arena3d-physics.js`, Node tests): spring progress for piece moves and camera presets, drop-bounce on new pieces/tokens, landing shockwaves (cyan on moves, gold for dedicated-table updates), ≤33 ms sub-stepping for low-FPS real-time settle, `window.__arena3dDebug.physics`.
- Interaction fixes: Web Coding focus layout always resolves a valid focused player (never blank with existing submissions or when toggling a focused card) and toggling a focused card returns to grid; director API exposes `status: live | ended`, director UI disables cut pushes on ended matches with a localized read-only notice; Embed SDK queues controls until `ready` and replays without double-shift, watch player exposes non-toggle `play()` / `pausePlayback()` and `setLang` updates `<html lang>`.
- Contracts & tests: `test_halo_textures.py` expects 22 maps under a 3.2 MB budget and locks sky/PMREM/felt/wood/marble/physics wiring; evaluation tests 19 (new sort ordering + invalid-sort API test); `arena3d-physics.test.mjs` 4 tests, `player.test.mjs` 2 tests; Playwright eval desktop/mobile (320/390 px), 3D high/low physics and full-site interaction audit (director ended lock, Web Coding focus/modal, venues, home empty state, embed demo) passed.

### 2.0.3 eval-v2 leaderboard & studio polish (2.2.1)

- UI: `eval.js` `TRACK_ORDER` includes `code`; score strips use `grid-auto-flow: column` (no fixed 7 columns); 8 capability bars; radar and EN/ZH labels complete; `eval.radarAria` updated to eight tracks.
- Interaction: boot awaits `selectRun(activeRunId)` for detail; unchanged `runSignature` skips DOM rebuild (keeps open panels and focus); model radio/run selection avoid list rebuilds and restore selection on failure; `loadRuns` failure via toast; seed cap 2147483647; failed pending rows show skipped; startup error retry; radar redraw on tab return; tablist structure cleaned and ARIA labels localized.
- Permissions: API run responses include `owned`; publish button only for owners; `eval.roleWriterHint` for director/coach writers; `applyWriteAccess` disables viewer model form/tracks/seed/submit checkbox on desktop and mobile; mobile viewer hint visible.
- Safety & scoring: `store.publish_run` rejects non-current `suite_version`; config incident rejects extra fields; WebChain root no longer hints X-Debug/X-User chain; `web_html_spec` gate failure score=0 and 9 forbidden patterns; `json_close` counts extra keys/nested leaves via `_leaf_count`; runner catches unexpected per-task and env-evaluate exceptions.
- Tests & verification: evaluation tests expanded to 18; local seeded DB + Playwright checks desktop/mobile, EN/ZH, viewer/admin; a local fake OpenAI provider verified BYOK registration → quick-8 run → auto-publish on the board with zero console errors and no mobile horizontal overflow.

### 2.0.2 高难题集 eval-v2 + 多轮工具环境（2.2.0）

- 8 个确定性赛道 / 31 题（`eval-v2`；快速 8 题 = 每赛道 1 题）：`cyber` 5（RSA 共享素数、Web 鉴权链、OTP 复用 3 个多轮环境 + 栈 VM 逆向 + 多时区取证时间线）、`code` 4（新赛道：CPython 3.12 语义、Node 20 事件循环、缺陷 LIS、lru_cache 类型键）、`web` 3（四维评分 + 结构 regex 门禁 + 外部资源禁用 + 32/34 分阈值）、`sql` 4（次月留存退款口径、FIFO 缺货率、整单退款中位数、区域净营收 Top 2）、`data` 4（脏漏斗、多币种营收退款、工单 SLA、A/B 污染与提升）、`agent` 3（90 分钟会议排期+邮件、生产配置事故修复、只读 SQL 审计写入报告）、`math` 4（吸收马尔可夫链、受限三进制计数 DP、gcd 平方和、最优停时）、`office` 4（多币种预算共享池、银行对账、中文合同抽取、销售透视）。
- 多轮运行时：`EvaluationTask.mode="interactive"`、`max_turns` 8–16、`env_spec` 服务端快照；runner 循环解析每轮 JSON 工具调用，确定性环境 `environments.py` 返回观察，`final` 结束并按最终环境状态评分；多轮 token/耗时/费用累加；不执行模型代码、不联网、不触碰真实文件系统。
- 新验证器：`text_exact`、`integer`、`fraction`、`json_close`（部分分 + 容差）、`web_html_spec`；`sandbox.run_readonly_sql_table` 返回列名与行供 SQL 审计工具使用。
- 榜单隔离：`store.leaderboard` 按 `suite_version` 过滤（默认当前 `eval-v2`）并返回 `suiteVersion`；全能分 = 8 赛道均值，未测按 0；旧 `eval-v1` 记录仍可按题集显式查询但不进新榜。
- 前端：`eval.js` 快速档改为每赛道 1 题（共 8 题）、默认 8 赛道；中英文 `eval.profileQuick` 与 `eval.boardNote` 同步；`routes/eval.py` 返回 `quickTasks=8`、`quickCount=1`。
- 测试与文档：`test_evaluation.py` / `test_evaluation_edges.py` 共 17 项覆盖新题集、全部验证器、6 个交互环境、多轮 runner 恢复与边界、端到端 API 与榜单隔离；`docs/EVALUATION.md` / 中文版同步；本文件 2.2.0 门禁行记录最终结果。

### 2.0.1 模型评测榜（2.1.0）

- 7 个确定性赛道 / 24 题（`eval-v1`；快速 14 题 = 每赛道 2 题）：`cyber`（6 题离线只读 CTF，flag 按 seed 生成）、`web`（3 题单文件 HTML，`score_submission` 四维 0–40 分，≥24 通过、按比例给分）、`sql`（3 题单语句，只读内存 SQLite + authorizer + VM 步数/行数限制）、`data`（3 题 CSV/JSON 数值）、`agent`（3 题工具名+参数 JSON）、`math`（3 题数值/文本）、`office`（3 题预算 CSV/公式/行动项）。题面公开、验证器与标准答案只在服务端运行快照中。
- BYOK：`/eval/models` 加密保存（Fernet `MELEE_SECRET_KEY`）、指纹展示、测试探活；登记与调用前 SSRF 校验；owner 隔离、`write_eval` 授予 admin/director/coach、viewer 只读；队列 payload 只含 `runId`。
- 平台执行：`run-eval` 持久队列（默认 `MELEE_WORKER_KINDS` 含 `run-eval`），逐题更新进度/结果（重试幂等），记录 token/费用/耗时与最多 30k 字符输出。
- 公开榜单：`GET /eval/leaderboard` 只统计平台执行且公开的完成评测；每赛道取最佳（attempts 计数）；全能分 = 7 赛道均值，未测按 0；展示覆盖/费用/耗时，不泄露 owner/base URL。
- 前端：`eval.html` / `eval.css` / `src/eval.js`，亮色编辑版，榜单 + 评测工作台 + 能力雷达，双语，移动端无溢出；共享/静态导航加入评测榜入口；无障碍审计 9 页。
- 文档：`docs/EVALUATION.md` / `docs/zh-CN/EVALUATION.md`；测试：`services/match/tests/test_evaluation.py`（9 项覆盖内核、API、角色隔离与前端契约）。

### 2.0 品牌与仓库门面（1.11.0）

- 唯一标记：两道上升笔画组成的 M，中心金色事件节点、青色轨道；配套字标、深色徽标、favicon 与 Windows 安装图标。
- 品牌规范：`docs/BRAND.md` / `docs/zh-CN/BRAND.md`，含色板、留白、使用场景和资产地图。
- README 中英文：1600×720 头图、系统图（intent → referee → event log → views）、3D 赛场、转播台、Windows/源码入口与 Star CTA。
- 程序内标识：全局导航、观赛页顶栏、3D 页头、浏览器标签和 Windows 构建共用同一套标记。

### 2.1 对抗与事件

- 内置 Twenty Questions、Codenames；安装 TextArena 后注册 25 个赛制，共 27 个（棋类、牌类、社交推理、算术、策略等；1.15.0 新增海战棋、圣托里尼、量子井字棋、重复囚徒困境；1.14.0 新增国际象棋、德州扑克、吹牛骰、终极井字棋、行动连线、秘密黑手党、上校博弈；1.12 新增西洋跳棋、突破棋、手指棋、阿尔克棋）。
- append-only 事件日志、状态快照、断线续传 SSE、逐选手回放、赛后揭示。
- 脚本选手、真实模型选手、HTTPAgent；BYOK OpenAI 兼容 / Anthropic / Gemini，流式思考、采样参数、记忆、token 预算、`{env:VAR}` 引用、真实回合墙钟。
- 导入型对局：Kaggle Game Arena / TextArena 完成回放导入、直播快照推送、幂等 `(source, episodeId)`、来源/许可证展示。
- 标准 PGN 导出；`kagglehub` 数据集解析；导入型首页。

### 2.2 观赛与转播

- 首页直播条、赛事库、赛制入口、14 天活动、胜者榜；真实直播海报。
- 观战页：棋盘/题目舞台、选手卡、时间轴、回放、剧场模式、高光导出。
- 自动导播与人工导播台；规则或可选 LLM 解说；事实核查战报；高光剪辑；分享卡与 OG 页。
- 赛季积分、赛程、宿敌、轮转赛；直播在线人数。
- 紧凑 `/scene` 快照、无外壳 `/embed/{id}`、OBS 透明 `/overlay.html`、跨站嵌入白名单。
- 1.10.2 已交付：3D 时序改为 20 条有界增量缓存；长思考可「展开全文」完整阅读；结构化动作统一格式化。
- 1.10.1 已交付：3D 思考流深挖——`lastThoughts` 按回合累计 delta，3D 左侧「AI 思考流 + 对话与动作」双轨，SSE 与事件读取显式带语言；长思考不再只剩最后一片。
- 1.10.0 已交付：3D 观赛页 `arena3d.html`（Three.js 棋盘、选手 pod、五种镜头、SSE 增量、棋子移动/吃子动画、无棋盘赛制的全息舞台）、教练席（2D 与 3D 双入口）。

### 2.3 安全与运维

- SSRF 防护、Fernet 封存队列载荷、Bearer 认证、配额、限流、安全响应头、审计脚本。
- Windows 安装器/便携包；Docker；反向代理部署说明；CI/CD 与三平台同步流程。
- Windows 签名钩子：`scripts/sign_windows.py`（signtool 签名 + 验签，日志隐藏密码）已接入 `build_exe.py` 与 `build_installer.py`，用 `MELEE_SIGN_CERT` / `MELEE_SIGN_PASSWORD` 启用；尚无证书，安装包仍未签名。
- 演示包、成绩单、SHA256 校验、原始门禁日志。

### 2.4 正确性修补（1.11.1）

- 回合超时不再被写成「选手异常」：`TurnTimeout` 分支排在兜底 `except Exception` 之前。
- 流式请求真正走重试与预算契约：429/5xx 与断流按 `retry_for` 退避重试、半截正文清空、`LLMBudgetExceeded` 不再被吞。
- 英文战报终局高光存语言无关的 `team.blue` 引用键；胜者榜排除 `red/blue/teamN/neutral/assassin` 全部队伍标识。
- 赛季：已打赛程写回 `fixtures.match_id` 并按轮次（而非字典序）回放；锁占用 409 与未来场次未跑部分退回配额（`auth.refund`）。
- 四子棋默认策略按执子方（O 不再为 X 算棋）；观战页「新对局」恢复 secure 种子默认；`reveal=1` 分页读已结束比赛不再误 403。
- 人工切镜只广播一次；`{env:VAR}` 缺凭据弃权也走 `_after_match`（赛季记分 + webhook）；webhook UA 跟随 `APP_VERSION`。
- `/metrics/business` 真正保留最近 50 场并把掉出 label 从 Gauge 删除；Redis 订阅先清唤醒标志再查缓冲。
- UI 审计：导播段独立新开直播场、错误监听按区段替换，不再与 18 秒就结束的直播场赛跑。
- README 徽章、Release 徽章与 Windows 下载链接改指主仓 `badhope/melee`（原 `Morningstar202604` fork 已 404）；`VERSIONING.md` 直接写明 GitHub / Gitee / GitCode 三平台镜像。

### 2.5 赛制扩到 16（1.12.0）

- 新增西洋跳棋（Checkers）、突破棋（Breakthrough）、手指棋（Chopsticks）、阿尔克棋（Alquerque），全部为双人确定性赛制，由 TextArena 0.7.4 提供环境、`textarena_legal.py` 提供精确合法动作枚举。
- 四个赛制都接入解说词条、导播规则、战报校验、高光剪辑、提示词协议与脚本策略；前端补 13–16 号色调、图标、中英标签与亮/暗主题令牌。
- 适配器补上上游两处终局漏判：Checkers 走子后查错对象并调用不存在的 `set_winners(player_id=…)`；Breakthrough 完全没查无子可走。统一按“轮到走的一方无子可走即负”结算，并补完被中断的回合收尾（轮转、回合上限、棋盘观察）。
- 回归测试：`test_textarena_legal.py`（37 条：枚举合法性、归一化写法、无子可走结算、回合收尾、本地化标签）；跨赛制契约测试与公平性测试自动覆盖 16 个赛制。
- 演示数据脚本覆盖 16 个赛制，`scripts/acceptance.py` 期望 16 个已注册赛制；并发压测 16/16 场跑完、0 卡死（`docs/benchmarks/stress-arena-16-1.12.json`）。

### 2.6 分布式追踪与移动端手势（1.13.0）

- 分布式追踪：`services/match/tracing.py` 默认关闭；`MELEE_TRACING=otlp` 时初始化 OTel SDK + OTLP HTTP exporter，FastAPI 与 httpx 插桩。`jobs.trace_parent`（迁移 6）保存 W3C `traceparent`，独立 worker 在 `Worker.__init__` 初始化自己的 provider 并恢复父上下文；span 覆盖 `POST /matches` → `melee.queue.publish` → `melee.job.process` → `melee.match.play` → `melee.match.turn` → `melee.agent.act`。响应头 `X-Trace-Id` 与 `/jobs/{id}.traceId` 一致；真实 Jaeger 实测 22 个 span 同属一条 trace，内嵌与独立 worker 进程均通过。
- 移动端手势：`apps/web/src/watch/gestures.js` 纯函数（缩放、焦点平移、平移夹取、横滑判定、相邻场次选择）与 `touch.js` DOM 接线。双指围绕中点 1×–2.5× 缩放，放大后单指拖动、倍率按钮/双击复位，页面横滑切换相邻已结束比赛并回绕，输入框/时间轴/教练席/高光面板/结束卡不触发。用 `transform` + 夹取平移替代 CSS `zoom`，棋盘放大后仍被面板裁切且可拖动。
- 浏览器审计新增 `check_mobile_gestures`：在 390×844 的 has_touch Chromium 上下文用 CDP 真实触摸事件验证 8 项（捏合、倍率按钮、无整页缩放、touch-action、拖动、复位、左滑、右滑）。

### 2.7 本地实测修补（1.13.1）

- 首页 14 天活动：`services/match/archive.py` 的站内活动改用 `created_at` 兜底（原生比赛 `played_at` 为 NULL），导入活动仍要求 `played_at`；补 `test_overview_activity_counts_native_matches_without_played_at` 与 `audit_ui.py` 活动柱断言。
- 观战结束卡：`apps/web/src/main.js` 的 1.2 秒计时器改为读取最新 `shownState()` 并等终局 `finalState`；`audit_ui.py` 增已结束场结束卡胜者断言。
- 直播教练席布局：`watch.css` 桌面端把教练席压成双栏、教练在场时隐藏重复标题并略收 8×8 棋格，保证棋盘完整显示。
- 棋子着色：2D 增 `.piece-a/.piece-b` 主题色；3D `pieceLook()` 按赛制解析棋子明暗/红黑，仅国际象棋显示子力差。
- 截图脚本 `capture_audit_shots.py` 改用 `launch_browser`，兼容仅安装系统 Chromium 的环境。

### 2.8 逐赛制巡检修补（1.13.2）

- 无棋盘赛制：`watch/render.js` 新增 `renderHands`（手指棋）、`renderKuhn`（库恩扑克）、`renderGops`（纯策略博弈），不再落到「等待棋盘状态…」；`watch.css` 增加桌面表格样式，i18n 中英新增对应键。
- 席位表：`textarena_adapter.Game.public_state()` 增加 `seats`；`view.js` 在 `state.changed` 与 `match.ended` 保留 `seats`，手牌和筹码按席位标注选手。
- 3D 兼容：`arena3d.js` 的 `currentBoard()` 只接受二维字符棋盘，代号等对象棋盘回落抽象竞技台；`boardKey()` 同步防御。
- 平局：`main.js` 结束卡遇到 `winner=null` 且 `endReason` 含 draw/平局时显示「平局」/“Draw”。
- 回归：`test_fairness.py` 增席位表测试、`apps/web/test/view.test.mjs` 增 `seats` 保留测试；全部 16 个赛制 2D/3D 本地全检通过。

### 2.9 全赛制 3D 化（1.13.3）

- 新增 `apps/web/src/arena3d-scenes.js`：把 `view` 转成六个非网格赛制的场景模型（纯函数，可在 Node 单测）；修正库恩终局轮次、纯策略博弈 13 轮上限、代号隐藏牌不泄露颜色、二十问取最近 6 条公开记录。
- 新增 `apps/web/src/arena3d-models.js`：用 Three.js 搭建代号 5×5 词卡桌（卡桌朝向广播机位，词卡可读）、手指棋手台、取石石子盘、库恩牌桌（只画牌背）、纯策略博弈拍卖台、二十问全息问答墙；`arena3d.css` 增加 `--a3-felt`、`--a3-card-back`、`--a3-cn-*`、`--a3-chip-*`、`--a3-stone` 等道具令牌。
- `arena3d.js`：在网格棋盘与专用场景间切换，`#arenaStage` 写入 `data-scene` / `data-scene-items` 供巡检；直播更新只重建道具，不重置用户镜头；座位凳最小缩放抬到 0.45，使 3×3/4×4 小棋盘上的选手名可读；赛制类型优先取 `/scene` 的 `game`，防止长回放尾部快照缺 `match.created` 时套错皮肤。
- 回归：`apps/web/test/arena3d-scenes.test.mjs` 新增 7 个单测；`test_broadcast_surfaces.py` 检查新模块接线与场景令牌；全部 16 个赛制 3D 页逐个加载，预期 `data-scene` 与零控制台报错均通过，六个新场景补测英文界面与三个镜头预设。

### 2.10 3D 镜头与交互打磨（1.13.4）

- `arena3d.js`：导出并复用 `CAMERA_YAW`；按场景类型应用镜头约束——二十问方位角限制在广播朝向 ±0.92 rad、俯仰 0.65–1.54 rad，其余棋盘/桌台极角上限 1.16 rad（约 24° 俯角）；按赛制重写 `broadcast` / `top` / `side` 机位（代号俯视沿卡桌朝向并后撤 12%、侧视右前 3/4；取石子侧视保持三盘分开；库恩/纯策略博弈左前侧视；棋盘侧视抬高）。
- 镜头动画：`AUTO_ORBIT_SPEED` 提到 0.8；`cameraTweenToken` 让拖拽、滚轮、新预设与自动按钮取消旧补间；`onResize` 重新套用当前预设；`cameraFitScale = clamp(1, 1.55/aspect, 2.3)` 在窄屏/竖屏后撤机位。
- `arena3d-models.js`：导出 `CAMERA_YAW`；库恩姓名 y=1.76、筹码 y=0.66；纯策略博弈姓名 y=1.76、得分 y=0.68，两行分开避免叠字。
- `arena3d.css`：`color-scheme: dark` 与主题化细滚动条；`@media (max-width:700px)` 收起侧栏、镜头按钮横排可滑、底栏与顶栏收窄。
- 回归：`test_broadcast_surfaces.py` 补充镜头适配/预设/限位/自动环绕/窄屏/滚动条断言；1440×900 kiosk Chromium 实录 16 赛制 3D 巡览与 5 段镜头交互素材，零控制台/页面报错。

## 3. 待开发任务池

完整拆分、依赖、执行阶段与验收标准只维护在 [ROADMAP](ROADMAP.md)；这里只留当前优先队列。

| 优先级 | 任务 | 状态 | 验收口径 |
|---|---|---|---|
| P0 | 1.20 Windows CI 产物与发布手册 | 下一步，未开始 | `windows-latest` 按 tag 构建便携包与安装器、启动探测、产出 `SHA256SUMS.txt`；发布手册在 1.20 演练通过 |
| P0 | 1.20 安装包签名 | 阻塞：签名钩子、验签与 6 条测试已就绪，缺 SignPath/OV 证书 | 受信任证书签名 `melee-setup.exe`，`signtool verify /pa` 通过；无证书前明确标注未签名，不算完成 |
| P0 | 1.21 赛场性能与移动端 3D | 待开始 | 画质档位 `auto/low/medium/high`、LOD/对象池/后台暂停、600 事件堆有界、390×844 触控检查与 30 分钟真机检查表 |
| P1 | 1.22 回放传播 | 待开始 | `?event=` 深链、1080×1920 9:16 字幕短片、版本化 `embed-sdk.js` 与浏览器端到端测试 |
| P1 | 1.23 选手自检与比赛洞察 | 待开始 | `melee doctor`、`/insights` 与观战面板、脱敏诊断包，覆盖缺变量/被拦截端点/密钥不泄漏 |
| P1 | 1.24 赛事编排 | 待开始 | 淘汰赛与瑞士轮、8 人淘汰赛 7 场自动晋级、并发上限 1–8 压测、命名阵容与不可变快照 |
| P1 | 1.25 可靠性与规模 | 待开始 | 共享媒体/可选 S3、恢复演练脚本、告警规则与 Grafana 看板、8 场 + 32 观众的压测报告 |
| P2 | 1.26 跨内核与无障碍 | 待开始 | CI 三内核审计、视觉回归、纯键盘全流程、读屏语义与前端 gzip 预算门禁 |
| P2 | 2.0 赛事平台 | 规划中 | `admin/director/coach/viewer` 角色矩阵、多场地/桌位与 JSON 舞台包、嵌入 SDK v1 与可校验报告包 |
| 维护 | 全量门禁与三平台同步 | 每次发版必跑 | `scripts/verify_all.sh` 全绿；版本、双语 CHANGELOG、ROADMAP、基线、验收包同一批同步 |

## 4. 迭代规划路线图

### 2.0.0 — 路线图 1.20–2.0 收口 + Web Coding Arena（2026-12-27）

- **Web Coding Arena**：新增原生 `web-coding` 引擎（2–4 人，同题题库三选一，四维确定性评分 /40、S/A/B/C），`WebCodingAgent` 三种视觉方向演示页；`/matches/{id}/preview/{player}` 沙箱预览（独立 CSP 禁外网、`sandbox="allow-scripts"`、服务端不执行 HTML）；2D 并排预览、3D 演播台 `webcoding`、独立亮色编辑版 `webcoding.html`（评分条、单项奖、冠军彩带、放大弹窗、新开一轮、3D 入口）；事件流可完整重放（`action.value` 保留完整 HTML，`submit` 纳入契约枚举）；注册赛制 35 个（含 TextArena）、benchmark 目录标 live。
- **1.20 发布可信**：`.github/workflows/windows-release.yml`、`scripts/release_checksums.py`、中英文 `docs/RELEASE.md`（构建 → 签名 → 校验和 → 上传 → 下载复核 → 回滚演练）；签名仍未完成并如实标注。
- **1.21 赛场性能与移动端 3D**：`arena3d.js` 触控映射（单指环绕/双指 DOLLY_PAN）、`touch-action:none`、44px 命中区、`pagehide`/`beforeunload` 释放渲染循环/控制器/场景/缓存/渲染器、舞台包 `stage-pack.js` 应用颜色变量与机位过滤；`clearSpriteCache`。
- **1.22 回放传播**：`watch.html?match=…&event=N` 深链与复制此刻链接；`render.py` 新增 `vertical` 1080×1920 模板；`embed-sdk.js` v1 + `embed-bridge.js` 版本化 postMessage（来源白名单、ready/event/ended、play/pause/seek/setLang）+ `embed-demo.html` + `docs/EMBED-SDK.md`。
- **1.23 自检与洞察**：`insights.py`（回合/p50/p95/token/费用或 n/a/弃权）、`diagnostics.py`（脱敏 JSON/zip）、`doctor.py`（环境变量/SSRF/JSON/探活）、`reports.py`（SHA256 清单 + HTML/JSON + 校验）、CLI `doctor/diagnose/report/verify-report/media-gc`。
- **1.24 赛事编排**：`season.py` 支持 `knockout`/`swiss`（8 人 7 场、轮空、瑞士轮 3 轮不重复）、`concurrent_limit` 1–8 并发池、优先级队列与 `/scheduler` 队列状态、`lineups.py` 版本化阵容与比赛不可变快照。
- **1.25 可靠性与规模**：`storage.py` 共享媒体根/原子写/可选 S3/`gc_media`、`restore_drill.py`、`deploy/observability/` 告警规则与 Grafana 看板、`load_baseline.py`、`docs/OBSERVABILITY.md`。
- **1.26 跨内核与无障碍**：CI 安装 Chromium/Firefox/WebKit + `MELEE_REQUIRE_ALL_BROWSERS=1`；`visual_regression.py`（固定种子中英亮暗基线、--update 双拍零差异）；`check_a11y.py`（skip-link、地标、可读按钮、aria-live、reduced-motion）；`check_web_budget.py`（gzip 预算）。
- **2.0 赛事平台**：`auth.py` 四角色权限矩阵、`/me`、403 JSON、前端 `role.js` + `data-perm` 守卫；`stages.py` 校验/回退、`/stages`；`venues.py` 与 `/venues/overview` + `venues.html`；`/matches/{id}/report` JSON/HTML 与 `/reports/verify`。
- 测试：`test_web_coding_arena.py` 与 `test_v2_platform.py` 覆盖上述退出标准；全量门禁见 2.0.0 行。

### 1.19.4 — Coup 对局桌补齐牌具（2026-12-27）

- 针对“桌子上什么也没有”的反馈补齐 Coup 3D 桌面：`arena3d-models.js` 新增 `coupCardBackTexture` / `coupRoleCardTexture` / `coupHoloCardTexture`（全部由令牌生成）；身份牌放大到 0.70×0.98、向桌心收近到 towardX×2.42，暗牌只用牌背、翻开牌用角色纹样牌面并放大标签；5 层牌库（0.74×1.02）+ 金色牌库环 + 张数标签；3 张弃牌堆；金币半径 0.125、每人最多两摞共 5 枚。
- 新增 9 张半透明全息牌环（单次 InstancedMesh + 金色轨道环，0.62×0.86，半透明青蓝底 + 白色线稿）；`arena3d.js` 新增 `specialSpinners` 收集 `userData.spin` 并在主渲染循环里以 0.24 rad/s 旋转、±0.05 浮动，不新增 rAF。
- 实跑 4 人 Coup 直播（seed 33：33 步、211 事件、丙获胜），抓取直播中/质疑交锋/俯视/终局/高画质胜者近景，俯视截图能看到牌背、翻开牌、金币、牌库与全息牌；桌面端零页面报错；统计 high 155 calls / 43,070 三角面 / 42 纹理，medium 155 / 43,070 / 37，low 153 / 42,782 / 29（高清贴图 0 张）；`test_halo_arena.py` 新增 1 条契约（共 6 条）；全量门禁见 1.19.4 行。

### 1.19.3 — 环穹擂台观感打磨（2026-12-27）

- 直播复盘后重烘焙 12 张贴图至 1.62 MB：黑曜石地面/环台降饱和压暗、降低矿脉对比与法线强度、粗糙度 0.40–0.52、降低金属度；玻璃围栏改为 24 片与 24 根立柱对齐的清透分格（上下细框线 + 稀疏霜纹，叠加透明度 0.24→0.17）；`glassEtch` 24× 重复。
- 选手舱底座/上层/坐垫改深色黑曜石材质并降低队伍色自发光，当前/响应/胜者光环变细（半径 1.03→0.98、管径 0.042→0.024），身份石碑玻璃变暗、蚀刻底纹透明度 0.26→0.14、金币/状态文字改为白/金色；对局台底盘/桌沿与胜者金环脉冲收柔。
- 实跑 4 人 Coup（seed 33：33 步、211 事件、丙获胜）并抓取直播中/质疑交锋/终局/高画质胜者近景，桌面端零页面报错；性能结构不变（148/146 calls、41,658/41,370 三角面、34/29/21 纹理）；`test_halo_textures.py` 更新 24× 断言；全量门禁见 1.19.3 行。

### 1.19.2 — 环穹擂台高清质感贴图包（2026-12-27）

- 新增 `apps/web/src/arena3d-textures.js` 与 `apps/web/assets/arena/`：12 张生成式高清材质图（2.07 MB），拉丝黄铜（色彩/法线/粗糙度）、黑曜石地面与环台（色彩/法线/粗糙度/静态 AO）、蚀刻玻璃围栏（蚀刻/法线/粗糙度，16× 圆周重复）、全息石碑面板（蚀刻/法线）。
- 静态 AO 按永久几何烘焙（中央桌台、内环切缝、台阶、24 根围栏立柱、外缘）；high 应用 12 张、medium 7 张（跳过法线）、low 0 张保持程序化；`userData.shared` 保护共享贴图；高画质身份石碑动态 Canvas 512×768 并把按队伍色染色的面板蚀刻合进同图，去掉额外透明平面。
- 实测（Chromium/SwiftShader 1440×900，Coup 终局 A/B 中位数）：draw calls 146→148、三角面 41,370→41,658、GPU 纹理对象 23→34（high）/29（medium）/21（low）、贴图加载 101–208 ms；软件渲染 FPS high 0.47→0.33、medium 1.61→0.94、low 同管线噪声 2.08 对 1.73；移动端与多赛制零页面报错、零横向溢出。
- 新增 `services/match/tests/test_halo_textures.py` 4 条契约；`test_halo_arena.py` 更新外壳签名；`?textures=off` 与 `window.__arena3dDebug.textures` 支持性能对比；全量门禁见 1.19.2 行。

### 1.19.1 — 环穹擂台：3D 赛场按概念图重建（2026-12-26）

- 新增 `apps/web/src/arena3d-arena.js`：悬浮台阶玻璃环形擂台（半径 12.4）、16 段实例化黄铜转播环与发光底条、玻璃围栏立柱与 96 段遥测灯、星尘/微尘、体积光柱、思考核心、当前座位高亮弧/追光柱、胜者金环、二次贝塞尔思考光束与 Coup 交锋护盾。
- 新增 `createArenaPod` 雕塑感选手舱（全息身份石碑、黄铜环、心智球），Coup 与通用棋盘共用；Coup 座位外移到半径 5.95 并新增桌面嵌线/金币堆，座位颜色按 HUD 名单顺序映射；点击 3D 选手舱或名单反打近景（渲染循环内补间、拖拽取消），顶视机位抬到转播环上方。
- `test_halo_arena.py` 5 条契约测试；Chromium 实测直播/交锋/近景/顶视/侧视与移动端；未重打 Windows 二进制。
- 全量门禁见 1.19.1 行。

### 1.19.0 — 非棋类专场：政变 Coup + Matchday Editorial 界面（2026-12-26）

- 新增 Coup 政变（3–6 人、15 张身份牌、每人 2 金币 + 2 暗牌；质疑/阻挡/失牌/换牌/强制政变/最后存活者胜，400 手兜底）：原生确定性引擎 `coup.py`，未翻开手牌在公开状态中掩为 None、仅终局摊牌，`observe()` 只给本人手牌与私有思考。
- 默认 `CoupAgent`、提示词协议、中英文案、主题色 `--game-34` 与图标 `♛`、演示 seeding 同步；基准目录 Classic tabletop 转 live，live 赛制 33 → 34；`test_coup.py` 14 条，前端 Coup 场景模型测试 1 条（54 条）。
- 新增专属 3D 圆桌（牌库叠牌、金币、身份牌着色与终局摊牌、当前行动/响应者光环）与二维政变桌；修复 Runner 原始思考未触发导播 cue 导致直播与离线镜头不一致；未重打 Windows 二进制。
- Matchday Editorial 界面改版：默认亮色日场暖纸 + 深色午夜转播台；首页 hero 3D 舞台、观战页 3D 视窗（`mini-stage.js`，拖拽/滚轮/键盘/复位，DPR 封顶、离屏暂停、减弱动效、WebGL 降级与统计指标）、3D 赛场玻璃 HUD/可点击座位/快捷键 `1–5 h p f Esc`，赛季/战报/导播/后台同步换装；`test_editorial_ui.py` 5 条契约测试。
- 全量门禁见 1.19.0 行；未重打 Windows 二进制。

### 1.18.0 — Benchmark 竞技场第四批：Clobber、五子连珠、开局国际象棋（2026-12-26）

- 新增 Clobber（5 列 × 6 行全盘交错开局、49 种开局吃法、只能吃相邻敌子、无子可吃判负）与五子连珠（10 行 × 9 列 / 90 格、五连或以上即胜、满盘判和）两个内置确定性引擎。
- 新增开局国际象棋 Chess Openings：复用 TextArena Chess-v0，按 seed 选定 20 组热门两 ply 开局之一，开局名称/着法写入公开状态，随后白方落子。
- 默认选手启发式（Clobber 机动性权衡、五子连珠胜/堵/子形评分）、提示词、双语标签、主题色 `--game-31..33`、基准目录与演示 seeding 同步；通用 2D 棋盘按行列自适应缩放，10×9 棋盘不溢出。
- 目录 live 赛制 30 → 33；`test_benchmark_games_batch4.py` 14 条；解说/导播/战报/渲染一致性测试自动覆盖新赛制。
- 全量门禁见 1.18.0 行；未重打 Windows 二进制。

### 1.17.0 — Benchmark 竞技场第三批：点格棋、直棋、Tak（2026-12-26）

- 新增三个内置确定性引擎（不依赖 TextArena）：点格棋（4×4 格、补格连走、双格 +2）、直棋（24 点、成三吃子、飞子、60 回合和棋）、Tak（4×4 / 15 平石 + 1 顶石，堆高/搬运 ≤4、墙阻路、顶石压墙、道路判胜；绕过上游 `set_winner` 与移动校验缺陷）。
- 三个专属 3D 赛场（点阵桌、立体直棋、叠石 Tak 桌）与二维观战桌面（SVG/堆叠格子）；席位颜色跟随真实选手顺序；主题色 `--game-28..30` 与中英文案；默认选手启发式策略。
- 注册表与基准目录 live 赛制 27 → 30；`test_benchmark_games_batch3.py` 22 条、前端场景模型 +3（53 条）；解说/导播/战报/渲染一致性测试自动覆盖新赛制。
- 全量门禁见 1.17.0 行；未重打 Windows 二进制。

### 1.16.0 — 高分辨率 3D、性能与可视化完整度（2026-12-26）

- 新增 `arena3d-quality.js` 四档画质（auto/low/medium/high）：高画质 1x 屏 2x 超采样、Retina 2.5x（上限 3x）、2048 阴影贴图、2x 文字纹理；低画质像素比 ≤1.25 并关闭阴影；3D HUD 新增画质选择并记忆。
- 性能：阴影贴图按需刷新、标签页隐藏时暂停 RAF、海战棋 10×10 格砖/命中圈 InstancedMesh（21 calls）、棋盘格砖实例化（国际象棋 184 → 56 calls）、3D 文字精灵纹理缓存。
- 可视化完整度：补德州扑克/吹牛骰/秘密黑手党/上校博弈的二维桌面，27 个赛制全部 2D+3D；竖屏专属桌台镜头更近、手机顶栏整理。
- 修复长对局 3D 只取最早 320 条事件导致状态停在的中盘：`/events?tail=1&limit=N` 返回尾部升序事件，海战棋终局揭盘与剩余舰船正确。
- 全量门禁见 1.16.0 行；未重打 Windows 二进制。

### 1.15.0 — Benchmark 竞技场第二批（2026-12-26）

- 新增海战棋、圣托里尼、量子井字棋、重复囚徒困境四个确定性 benchmark 赛制，总赛制数 23 → 27；`/benchmarks` 四项转 live，Tak/Go 等缺口保持 planned 并注明上游问题。
- 海战棋布舰按 seed 播种，公开状态只露弹着点与沉浮统计、终局摊牌；量子井字棋无合法双格判和；囚徒困境待定选择在对手观察、历史、事件、解说与思考层全面隐藏，结算由 `lastRound` 揭晓（新增 Runner `public_move_value`、`secret_action` 解说与私有思考）。
- 新增四个专属 3D 场景（海图/阶梯岛/纠缠盘/收益桌）与共用同一模型的二维桌面；修复 3D 文字精灵长标题裁切。
- 全量门禁见 1.15.0 行；未重打 Windows 二进制。

### 1.13.0 — 追踪与手势（2026-12-25）

- 新增可选 OpenTelemetry 分布式追踪与移动端回放捏合/拖动/横滑手势；Chromium 390×844 实测通过。
- 新增 Windows Authenticode 签名钩子与单元测试；证书未就绪，安装包签名继续留在 Next (1.15)。
- 全量门禁 1219 passed / 1 skipped，行覆盖 93.23%、分支 85.56%，Chromium UI 审计 47/47，前端 30/30。

### 1.12.0 — 赛制扩到 16（2026-12-25）

- 新增 4 个确定性赛制（西洋跳棋、突破棋、手指棋、阿尔克棋），各带解说、导播切镜、可核验战报与高光，纳入跨赛制契约测试与公平性门禁。
- 精确合法动作枚举 `textarena_legal.py`；适配器补上 Checkers 与 Breakthrough 上游无子可走终局漏判。
- 新增 `test_textarena_legal.py` 37 条测试；全量门禁 1205 passed / 1 skipped，行覆盖 93.45%、分支 85.52%。

### 1.11.1 — 正确性修补（2026-12-25）

- 逐模块审计后修复 17 项：超时判定、流式重试/预算、英文战报、胜者榜、赛季排期与配额、四子棋执子、secure 种子、reveal 分页、导播重复广播、缺凭据收尾、webhook UA、业务指标、Redis 丢唤醒、UI 审计竞态、文档漂移、README 失效链接与镜像清单。
- 新增 20+ 回归测试；全量门禁 1128 passed / 1 skipped，行覆盖 93.45%、分支 85.33%。

### 1.10.3 — 导入局教练边界（2026-11-24）

- 导入的直播快照也是只读事实；`POST /coach` 在 API 层统一返回 409，不再依赖前端隐藏表单。

### 1.10.2 — 思考流完整阅读与增量时序（2026-11-24）

- 3D 时序改为 20 条有界增量缓存，思考更新不重建 play-by-play。
- 长思考增加「展开全文」，展开后取消两行截断并可滚动阅读。
- 结构化动作统一格式化，不再出现 `[object Object]`。

### 1.10.1 — 思考流深挖（2026-11-24）

- 思考流：`thought.delta` 按选手/回合累计，2D 选手卡与 3D 追踪面板显示完整思考。
- 3D 追踪：新增 AI 思考流与对话/动作时序双轨，教练送达、回合、落子按 seq 排列。
- 直播本地化：`/events` 与 `/stream` 显式携带 `lang`，SSE 后续事件不会回退英文。

### 1.10.0 — 观赛与教练

- 提示词协议层：按赛制注入目标、约束、输出 JSON 契约；未知赛制安全回退。
- 教练席：直播中 `POST /matches/{id}/coach`，队列、去重、一次性投递、`coach.message` 事件、2D/3D UI。
- 3D 赛场：Three.js + OrbitControls，事件流驱动，镜头预设/自由镜头/自动环绕，无棋盘赛制全息舞台，WebGL 失败降级。
- 压力脚本：12 赛制并发、超时与卡死统计，报告落盘。
- 文档：本基线 + 行业调研 + API/部署/状态/README 更新。

### 1.20.0 — 2.0.0 后续安排

后续版本把剩余模块收成可验证的发布批次：1.20 发布可信 → 1.21 完整 LOD/对象池与移动端 3D 触控 → 1.22 回放传播 → 1.23 选手自检与比赛洞察 → 1.24 赛事编排 → 1.25 可靠性与规模 → 1.26 跨内核与无障碍 → 2.0 赛事平台。

逐项原因、验收标准、依赖、执行阶段与风险只维护一份，见 [ROADMAP](ROADMAP.md)；基线不再平行保存第二套计划。

## 5. 开源溯源与复用边界

| 来源 | 版本/许可证 | 在本项目中的位置 | 复用范围 | 不做什么 |
|---|---|---|---|---|
| FastAPI / uvicorn / Pydantic | 见 `NOTICE`，MIT/BSD | `services/match/` | HTTP、校验、ASGI | 不把业务规则交给框架 |
| sse-starlette / jsonschema / fastjsonschema | 见 `NOTICE` | SSE、事件契约 | 传输与校验 | 不另造事件协议 |
| lit-html | 3.3.3，BSD-3-Clause | `apps/web/vendor/lit-html.js` | 零构建模板渲染 | 不引入前端框架/打包器 |
| three.js | 0.187.0，MIT | `apps/web/vendor/three/` | 3D 场景图、材质、相机、WebGL 渲染 | 不引入游戏引擎；不改第三方源码 |
| OrbitControls | 0.187.0，MIT | `apps/web/vendor/three/addons/controls/OrbitControls.js` | 镜头拖拽/缩放/平移 | 不替代自有镜头预设逻辑 |
| GLTFLoader / BufferGeometryUtils / SkeletonUtils | 0.187.0, MIT | `apps/web/vendor/three/addons/{loaders,utils}/` | 加载真实 glTF 模型（MIT，vendored） | 与 three r187 同版本；不改上游源码 |
| cannon-es | 0.20.0, MIT | `apps/web/vendor/cannon-es/` + `NOTICE` | 刚体物理引擎：终局礼花与吃子碎屑（仅 medium+ 动态加载） | low 跳过加载；不改上游源码 |
| Kenney City Kit Commercial / Nature Kit | 2.1 / CC0 1.0 | `apps/web/assets/arena/models/` + `NOTICE` | Melee Studio 远景微缩城市（9 个 GLB + colormap）；复用自有开源项目《现代富翁 · 环游四十格》 | 无需署名；保留 License.txt 原证 |
| Three.js postprocessing | 0.187.0, MIT | `apps/web/vendor/three/addons/{postprocessing,shaders}/` | EffectComposer / RenderPass / UnrealBloomPass / OutputPass / ShaderPass / SMAAPass 与配套 shader（MIT，vendored） | medium/high+ 启用 Bloom/调色，medium 无 MSAA 时启用 SMAA；low 直出；不改上游源码 |
| axe-core | 4.14.1，MPL-2.0 | `services/match/engine/vendor/axe-core/`、`services/match/engine/axe_rules.json` | 可选浏览器模式全量 axe 审计；静态模式复用规则 ID/impact/help 目录；附 LICENSE 与 LICENSE-3RD-PARTY.txt，不改上游语义 |
| TextArena | 0.7.4，MIT，可选 | `services/match/engine/` 适配层 | 确定性赛制环境 | 不作为运行时强依赖；不改上游规则 |
| python-chess | GPL-3.0，仅测试 | `services/match/tests/` | 读回 PGN 验证 | 不进运行时/镜像 |
| Kaggle Game Arena 数据 | CC BY 4.0 | 导入示例/演示库 | 真实对局样本与来源标注 | 不把数据集当自有内容转售 |
| HELM / OpenCompass / Artificial Analysis / PettingZoo / Werewolf Arena / Three.js 文档 | 仅调研引用 | `docs/RESEARCH-2026-11-24.md` | 方法论、竞品对标、技术可行性 | 不复制其代码或界面 |

**原则**：第三方只提供底层能力，必须通过适配层接入；核心事件流、观赛 reducer、教练队列、赛制协议由本项目自己维护。新增运行时依赖必须在同一提交更新 `NOTICE`，并跑许可证门禁。

## 6. 变更纪律

1. 先改事件契约，再改 reducer/UI/测试；契约不通过不合并。
2. 任何“已交付”必须有远程提交、tag、门禁日志和演示包四件套。
3. 导入回放与真实直播共用渲染链路，但教练写操作只对真实直播开放。
4. 3D 是表现层，不是第二套真相；所有棋盘/选手/解说必须能从事件流重算。
5. 发布前跑 `bash scripts/verify_all.sh`，并保存原始日志到演示包 `validation.txt`。

# melee 项目基线

> 这是全团队唯一的信息锚点。基线版本以远程 `main` 已发布的提交为准；工作树里的未提交改动只能标为“进行中”，不能写成已交付。
>
> 远端基线：tag `v2.24.0`（门面发布：十种语言 README、24 秒动态演示、用当前 3D 演播室重拍的新画廊与品牌图、仓库清理；注释标签对象 `8772536`，发布提交 `e621a3a`）
> 基线日期：2027-01-01
> 维护规则：每次发版同时更新本文件、`CHANGELOG.md` 与 `services/match/version.py`；三处版本必须一致。

## 一、当前核心状态

| 项 | 当前值 | 说明 |
|---|---|---|
| 产品定位 | AI 原生可视化对抗观赛平台 | 不做“谁更强”的排行榜，核心是“这一局发生了什么、为什么、教练能否改变” |
| 已发布版本 | `2.24.0` | 三平台（GitHub / Gitee / GitCode）`main` 与 tag `v2.24.0`。门面发布——重写 `README.md`/`README.zh-CN.md` 并新增 8 种语言 README（共 10 种）、24 秒真实浏览器动态演示（`docs/video/demo-{en,zh}.gif`/`.mp4`）、每语言 12 张用当前 3D 演播室重拍的新截图与品牌头图/社交卡，旧截图/旧视频/旧脚本/旧 v1.x GitHub Release 全部清理；全量门禁、三端同步、melee-hk 部署与公网核验；未重打 Windows 二进制，安装包未签名；外部阻塞不变（签名证书、平台托管模型） |
| 2.24.0 门禁 | 1858 passed / 1 skipped | 行覆盖率 93.05%、分支覆盖率 85.67%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 324.6/720 KiB（html 30.0、css 40.9、js 253.7）、外部验收 38/0（45 个赛制）、韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.24.0；ruff/bandit（0 medium）/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（`/tmp/melee-verify-2240.log`） |
| 2.23.0 门禁 | 1851 passed / 1 skipped | 行覆盖率 93.04%、分支覆盖率 85.64%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 324.6/720 KiB（html 30.0、css 40.9、js 253.7）、外部验收 38/0（45 个赛制）、韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.23.0；ruff/bandit（0 medium）/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（`/tmp/melee-verify-2230.log`） |
| 2.22.0 门禁 | 1837 passed / 1 skipped | 行覆盖率 93.25%、分支覆盖率 86.09%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 302.5/720 KiB（html 28.3、css 37.5、js 236.7）、外部验收 38/0（45 个赛制）、韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.22.0；ruff/bandit（0 medium）/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（`/tmp/melee-verify-2220.log`） |
| 2.19.0 门禁 | 1808 passed / 1 skipped | 行覆盖率 93.19%、分支覆盖率 86.08%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 300.8/720 KiB（html 28.3、css 37.5、js 235.0）、外部验收 38/0（45 个赛制）、复杂场景韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.19.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2190.log`） |
| 2.18.0 门禁 | 1795 passed / 1 skipped | 行覆盖率 93.17%、分支覆盖率 86.01%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 296.4/720 KiB（html 27.8、css 37.0、js 231.6）、外部验收 38/0（45 个赛制）、复杂场景韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.18.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2180.log`） |
| 2.17.0 门禁 | 1781 passed / 1 skipped | 行覆盖率 93.1%、分支覆盖率 85.88%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 296.4/720 KiB（html 27.8、css 37.0、js 231.6）、外部验收 38/0（45 个赛制）、复杂场景韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.17.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2170.log`） |
| 2.16.0 门禁 | 1678 passed / 1 skipped | 行覆盖率 91.2%、分支覆盖率 85.87%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 296.0/720 KiB（html 27.8、css 37.0、js 231.2）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.16.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2160.log`） |
| 2.15.0 门禁 | 1665 passed / 1 skipped | 行覆盖率 93.0%、分支覆盖率 85.67%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 291.7/720 KiB（html 27.5、css 36.8、js 227.4）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.15.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2150.log`） |
| 2.14.0 门禁 | 1658 passed / 1 skipped | 行覆盖率 93.06%、分支覆盖率 85.87%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 289.9/720 KiB（html 27.1、css 36.8、js 226.0）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.14.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2140.log`） |
| 2.13.0 门禁 | 1654 passed / 1 skipped | 行覆盖率 93.0%、分支覆盖率 85.81%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 289.5/720 KiB（html 27.0、css 36.8、js 225.7）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.13.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2130.log`） |
| 2.12.0 门禁 | 1646 passed / 1 skipped | 行覆盖率 93.24%、分支覆盖率 86.13%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 289.2/720 KiB（html 27.0、css 36.8、js 225.4）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.12.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2120.log`） |
| 2.11.0 门禁 | 1641 passed / 1 skipped | 行覆盖率 93.24%、分支覆盖率 86.13%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 286.4/720 KiB（html 27.0、css 36.8、js 222.6）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 74/74、视觉回归 4 图零差异、安装器模板 v2.11.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2110.log`） |
| 2.21.0 门禁 | 1810 passed / 1 skipped | 行覆盖率 93.22%、分支覆盖率 86.12%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 302.3/720 KiB（html 28.3、css 37.5、js 236.5）、外部验收 38/0（45 个赛制）、韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.21.0；ruff/bandit（0 medium）/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（`/tmp/melee-verify-2210.log`） |
| 2.20.0 门禁 | 1809 passed / 1 skipped | 行覆盖率 93.2%、分支覆盖率 86.13%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 301.9/720 KiB（html 28.3、css 37.5、js 236.1）、外部验收 38/0（45 个赛制）、复杂场景韧性 15/0、前端单测 78/78、视觉回归 4 图零差异、安装器模板 v2.20.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2200.log`） |
| 工作树状态 | clean | v2.24.0 已发布（release commit `e621a3a`，tag 对象 `8772536`），三端同步、GitHub Release 与 melee-hk 均核验，发布记录随本文档提交 |
| 2.10.0 门禁 | 1635 passed / 1 skipped | 行覆盖率 93.24%、分支覆盖率 86.16%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 282.1/720 KiB（html 27.0、css 36.8、js 218.3）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 67/67、视觉回归 4 图零差异、安装器模板 v2.10.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-2100.log`） |
| 2.9.0 门禁 | 1627 passed / 1 skipped | 行覆盖率 93.22%、分支覆盖率 86.14%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 275.3/720 KiB（html 27.0、css 36.8、js 211.5）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 67/67、视觉回归 4 图零差异、安装器模板 v2.9.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-290.log`） |
| 2.8.0 门禁 | 1623 passed / 1 skipped | 行覆盖率 93.24%、分支覆盖率 86.16%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 271.8/720 KiB（html 27.0、css 36.8、js 208.0）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 65/65、视觉回归 4 图零差异（首页基线已更新为含 CC0 天际线版本）、安装器模板 v2.8.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-280.log`） |
| 2.7.0 门禁 | 1617 passed / 1 skipped | 行覆盖率 93.22%、分支覆盖率 86.11%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 268.5/720 KiB（html 26.9、css 36.7、js 204.9）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 65/65、视觉回归 4 图零差异（首页新迷你舞台基线已更新）、安装器模板 v2.7.0；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-270.log`） |
| 2.6.3 门禁 | 1617 passed / 1 skipped | 行覆盖率 93.24%、分支覆盖率 86.16%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 265.8/720 KiB（html 26.9、css 36.7、js 202.2）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 65/65、视觉回归 4 图零差异、安装器模板 v2.6.3；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-263.log`） |
| 2.6.2 门禁 | 1606 passed / 1 skipped | 行覆盖率 93.19%、分支覆盖率 86.12%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 264.8/720 KiB（html 26.9、css 36.7、js 201.2）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 62/62、视觉回归 4 图零差异、安装器模板 v2.6.2；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-262.log`） |
| 2.6.1 门禁 | 1602 passed / 1 skipped | 行覆盖率 93.19%、分支覆盖率 86.12%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 264.8/720 KiB（html 26.9、css 36.7、js 201.2）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 62/62、视觉回归 4 图零差异、安装器模板 v2.6.1；ruff/bandit/licenses/contract/CVE（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-261.log`） |
| 2.6.0 门禁 | 1596 passed / 1 skipped | 行覆盖率 93.20%、分支覆盖率 86.15%；UI 审计 Chromium 49/49（本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 264.5/720 KiB（html 26.9、css 36.7、js 200.9）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 60/60、视觉回归 4 图零差异、安装器模板 v2.6.0；ruff/bandit/licenses/contract/Docker/installer 通过；OSV 首次 503、重试通过（1 条 moderate：Pillow GHSA-rr9w-vmjp-9cg9）；ALL GREEN（`/tmp/melee-verify-260.log` + `/tmp/melee-verify-260-rest.log`） |
| 运行时 | Python 3.12 / FastAPI / SQLite / SSE | 单进程可跑；Windows 安装包与 Linux 服务共用一套代码 |
| 前端 | 零构建静态页 + REST/SSE | `apps/web/` 直接挂服务根路径，无 npm 运行时依赖 |
| 事件真相 | append-only 事件日志 | 直播、回放、战报、导播、OBS、嵌入页共用同一份事件流 |
| 1.11.1 门禁 | 1128 passed / 1 skipped | 行覆盖 93.45%、分支 85.33%；审计 39/39（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 23/23；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.13.1 门禁 | 1220 passed / 1 skipped | 行覆盖 93.23%、分支 85.56%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 30/30；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.13.4 门禁 | 1223 passed / 1 skipped | 行覆盖 93.23%、分支 85.56%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 38/38；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.14.0 门禁 | 1316 passed / 1 skipped | 行覆盖 93.00%、分支 85.37%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 42/42；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.19.0 门禁 | 1498 passed / 1 skipped | 行覆盖 92.66%、分支 85.41%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0（34 个赛制）、韧性 15/0、前端 54/54；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.19.1 门禁 | 1504 passed / 1 skipped | 行覆盖 92.64%、分支 85.39%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0（34 个赛制）、韧性 15/0、前端 54/54；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.19.2 门禁 | 1509 passed / 1 skipped | 行覆盖 92.64%、分支 85.39%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0（34 个赛制）、韧性 15/0、前端 54/54；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.19.3 门禁 | 1509 passed / 1 skipped | 行覆盖 92.64%、分支 85.39%；审计 49/49（chromium；firefox/webkit 本机未装，记为 SKIP）、对比度 26/26、i18n 20/0、验收 38/0（34 个赛制）、韧性 15/0、前端 54/54；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 2.5.0 门禁 | 1589 passed / 1 skipped | 行覆盖率 92.85%、分支覆盖率 86.03%；UI 审计 Chromium 49/49、Firefox 41/41（本机未装 WebKit，记为 SKIP）、对比度 26/26、i18n 23/0、无障碍 10 页 0 问题、前端 gzip 体积 264.5/720 KiB（html 26.9、css 36.7、js 200.9）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 60/60、视觉回归 4 图零差异、安装器模板 v2.5.0；ruff/bandit/licenses/contract/CVE（1 条 moderate）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-250.log`） |
| 2.4.0 门禁 | 1579 passed / 1 skipped | 行覆盖率 92.82%、分支覆盖率 86.05%；UI 审计 49/49（Chromium；本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 20/0、无障碍 9 页 0 问题、前端 gzip 体积 257.0/720 KiB（html 25.4、css 35.4、js 196.2）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 60/60、视觉回归 4 图零差异、安装器模板 v2.4.0；ruff/bandit/licenses/contract/CVE（1 条 moderate）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-240.log`） |
| 2.3.0 门禁 | 1578 passed / 1 skipped | 行覆盖率 92.82%、分支覆盖率 86.04%；UI 审计 49/49（Chromium；本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 20/0、无障碍 9 页 0 问题、前端 gzip 体积 254.6/720 KiB（html 25.2、css 35.3、js 194.1）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 60/60、视觉回归 4 图零差异、安装器模板 v2.3.0；ruff/bandit/licenses/contract/CVE（1 条 moderate）/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-230.log`） |
| 2.2.1 门禁 | 1575 passed / 1 skipped | 行覆盖率 92.78%、分支覆盖率 85.95%；UI 审计 49/49（Chromium；本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 20/0、无障碍 9 页 0 问题、前端 gzip 体积 242.5/720 KiB（html 24.6、css 34.1、js 183.8）、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 54/54、视觉回归 4 图零差异、安装器模板 v2.2.1；ruff/bandit/licenses/contract/CVE/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-221.log`） |
| 2.2.0 门禁 | 1574 passed / 1 skipped | 行覆盖率 92.81%、分支覆盖率 86.00%；UI 审计 49/49（Chromium；本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 20/0、无障碍 9 页 0 问题、前端 gzip 体积 241.0/720 KiB、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 54/54、视觉回归零差异、安装器模板 v2.2.0；ruff/bandit/licenses/contract/CVE/Docker/installer 全过；ALL GREEN（日志 `/tmp/melee-verify-220.log`） |
| 2.1.0 门禁 | 1571 passed / 1 skipped | 行覆盖率 93.35%、分支覆盖率 86.28%；UI 审计 49/49（Chromium；本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 20/0、无障碍 9 页 0 问题、前端 gzip 体积 240.9/720 KiB、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 54/54、视觉回归零差异；ruff/bandit/licenses/contract/CVE/Docker/installer 全过；ALL GREEN |
| 2.0.0 门禁 | 1555 passed / 1 skipped | 行覆盖率 92.91%、分支覆盖率 85.73%；UI 审计 49/49（Chromium；本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 20/0、无障碍 8 页 0 问题、前端 gzip 体积 221.8/720 KiB、外部验收 38/0（35 个赛制）、复杂场景韧性 15/0、前端单测 54/54、视觉回归零差异；ruff/bandit/licenses/contract/CVE/Docker/installer 全过；ALL GREEN |
| 1.19.4 门禁 | 1510 passed / 1 skipped | 行覆盖率 92.64%、分支覆盖率 85.39%；UI 审计 49/49（Chromium；本机未装 Firefox/WebKit，记为 SKIP）、对比度 26/26、i18n 20/0、外部验收 38/0（34 个游戏）、复杂场景韧性 15/0、前端单测 54/54；ruff/bandit/licenses/contract/CVE/Docker 全过 |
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
| 1.10.0 门禁 | 1106 passed / 2 skipped | 行 93.31%、分支 85.2%；审计 39/39、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 15/15；ruff/bandit/许可证/契约/CVE/Docker 通过 |
| 1.9.10 门禁 | 1092 passed / 1 skipped | 行 93.35%、分支 85.15%；审计 39/39、对比度 26/26、i18n 20/0、验收 38/0、韧性 15/0、前端 13/13 |
| 已知边界 | TextArena/Redis/ffmpeg/Docker/浏览器引擎按环境可选 | 缺失时降级，不阻断核心观赛链路 |

**当前风险**

- 3D 依赖 WebGL；无 GPU、禁用 WebGL 的环境只能进入明确的降级提示，不能宣称“所有浏览器都能开 3D”。
- `arena3d.html` 的 import map 使用 CSP `sha256` 白名单；改 import map 必须同步改 `services/match/api.py` 的 hash，否则脚本会被 CSP 拦截。
- 教练席只在真实直播、非导入场次开放；导入回放不允许改写历史。
- 1.13.4 门禁的 1 个 skip 是环境条件：fakeredis 不支持 limits 的 Lua 脚本；UI 审计的 firefox / webkit 两个内核本机未安装，明确记为 SKIP（chromium 49/49）。
- OSV 扫描（`--fail-on high`）放行但留有 1 条 moderate：Pillow 13.0.0 · GHSA-rr9w-vmjp-9cg9（ImageMath 整除/取模触发硬件异常，CVSS 4.0 本地低危）。上游暂无修复版本；项目只用 `Image`/`ImageDraw`/`ImageFont`，不调用 `ImageMath`。
- 1.10.3、1.11.0、1.11.1、1.12.0、1.13.0、1.13.1、1.13.2、1.13.3、1.13.4 与 1.14.0 已发布；新增提交必须先跑门禁，再移动/追加 tag 并三平台同步。原 `X33834`、`Morningstar202604` 两个 GitHub fork 已 404，不再计入同步面（README 徽章与发布链接已改指 `badhope/melee`）。

## 二、已交付功能清单

以远程 `v2.6.3` 为准。

### 2.0.10 深挖审计：语言权重、幂等竞态、登录跳转与事件流生命周期（2.6.3）

- 语言：`parse_accept_language` 解析 `q` 权重，忽略 `q=0`/非法/越界权重，同权重保持请求头顺序（`test_deep_audit_263.py` 矩阵）。
- 幂等：`begin` 用 `BEGIN IMMEDIATE` 包住清理/查询/占位插入，同 key 并发请求返回 409 `IdempotencyInFlight` 而非 SQLite 主键错误；新增执行中/冲突/重放/abort/并发测试。
- 前端安全与生命周期：`safeNext` 用固定 origin 的 URL 校验（拒绝反斜杠/协议相对/控制字符/非 http(s)；`auth.test.mjs`）；SSE 重连定时器防重；watch/webcoding 快速切台关闭晚到事件流；overlay 按 seq 去重；`pageUrl` 携带 api/token/lang；评测刷新保留当前排序；触控横滑在忽略目标上重置。
- 清理：移除 `roster.py` 未使用的 `cursor` 与 `rehydrate.py`/`control.py` 重复的局部 `sqlite3` 导入。

### 2.0.9 深挖审计续：媒体原子写、安全 GC 与 JSON 提取（2.6.2）

- 媒体写：`storage.atomic_write_bytes` 使用 `tempfile.mkstemp` 唯一同目录临时文件 + `os.replace`；`card.py`（BytesIO → 原子写）、`render.py`（唯一带原扩展名临时输出 → 原子替换，失败清理）与 `LocalStorage.write_bytes` 接入；并发读者不再见到半截 PNG/MP4。
- GC：`gc_media` 的 `"tmp" in path.name` 改为 `_is_temp_file`（仅 `.tmp-` 前缀/`.tmp` 后缀）；match ID 含 `tmp` 的剪辑不再被误删。
- 评测：`verifiers._scan_json` 解码所有候选取内容最充分 JSON，避免正文 `[1]` 抢先被当答案。
- 测试：新增 `test_deep_audit_262.py`（4 项）。

### 2.0.8 深挖审计修复（2.6.1）

- 预览安全：`routes/platform.py` 的 Web Coding 预览 CSP 加 `sandbox allow-scripts`；`webcoding.js` 的 `wcOpen` 加 `noopener noreferrer`；`scripted.py` 演示页转义 `player`、先截断原始 brief 再转义、移除 `palette[0] if False` 死分支、`localStorage` 包裹 try/catch（沙箱预览不再抛错）。
- 前端健壮性：新增 `apps/web/src/storage.js`（`readStored`/`writeStored`），观战/3D/叠加层/Web Coding 接入；隐私模式与沙箱不再因 storage 抛错白屏。
- 出站安全：`outbound.open_no_redirect` 拒绝 3xx；`webhooks.py`、`cli.py`、`mcp_server.py`、`doctor.py` 接入，封堵 SSRF 重定向到元数据/Token 外泄；MCP/CLI 对 ID 与参数编码，CLI 默认导出文件名净化路径。
- 去重/死代码：`db.open_schema` 用于 lineups/stages/venues；合并 `routes/matches.py` 重复 idempotency 导入；删除 `_b64e`/`_Ask`/`ASPECTS`/`WORDS`/`SHOT_WIDE`。
- 测试：`test_deep_audit_261.py`（5 项）与 `apps/web/test/storage.test.mjs`（2 项），并在 `test_web_coding_arena.py` 断言预览 CSP sandbox。

### 2.0.7 全仓质量审计（2.6.0）

- **依赖（`requirements.txt`、`NOTICE`）**：固定 `tenacity==9.1.4`、`httpx-sse==0.4.3`、`beautifulsoup4==4.15.0`、`soupsieve==4.1.6`、`wcwidth==0.9.6`、`argon2-cffi==25.1.0`；许可证归一化兼容 Apache 2.0 元数据；Docker import 审计不再把 boto3 当作可选运行依赖。
- **生态替换**：`agents/retry.py` 与 `evaluation/client.py` 改用 `tenacity.Retrying` 并保留预算/错误语义；`agents/llm.py` 经 `httpx-sse` 读取流；`engine/web_coding.py` 用 BeautifulSoup 提取标题与统计 DOM 特征；`textfit.py` 用 `wcwidth` 折行；`accounts.py` 改用 Argon2id，并兼容校验 v2.5.0 遗留 `scrypt$...` 哈希、成功登录后自动升级。
- **共享模块/去重**：新增 `model_wire.py` 统一 OpenAI/Anthropic/Gemini 请求与响应（修复 Gemini `thought` 分片混入正文），由实时选手与评测客户端共用；新增 `engine/seat_game.py` 收拢 Clobber、五子棋、点格棋、直棋、Tak、Coup 的座位/弃权/终局逻辑；新增 `evaluation/models.py` 消除 `catalog ↔ tasks_v2` 导入环；`_FlagEnv` 复用密码学挑战标记判定；`archive.find_by_source` 成为 `live_episode` 与 `portable` 共用的 `(source, source_id)` 查询；`GET /me` 移到 `routes/auth_routes.py`；删除死代码与 `S3Storage`/`storage_for`/`media_relative`/`copy_tree`（存储如实文档化为本地/共享卷原子写）。
- **前端/工具链**：`apps/web/package.json` 的 `check` 递归检查 `src/` 下全部 `.js`；`login.js` 注释与全部版本文案同步到 2.6.0。
- **测试与文档**：新增 `test_audit_v260.py`（7 项）覆盖旧哈希升级、三种模型协议、DOM 标题/实体解析、`wcwidth` 组合字符、`find_by_source` 委托与共享弃权纯度；中英架构文档刷新（35 赛制、账号、评测子系统、存储实话、数据表）。未重打 Windows 二进制。

### 2.0.6 本地账号：注册/登录，访客只读（2.5.0）

- 后端（`accounts.py`、`routes/auth_routes.py`、`auth.py`、`routes/common.py`、`api.py`）：新增 `MELEE_AUTH=account` 模式，在 SQLite 中保存 `users` 与 `sessions`。密码使用每用户独立盐值的 `scrypt` 哈希；会话是 256 位随机 token，数据库只保存其 SHA-256 摘要，通过 `HttpOnly`、`SameSite=Lax` cookie 下发（`MELEE_COOKIE_SECURE=on`，默认 30 天有效，可用 `MELEE_ACCOUNT_SESSION_DAYS` 调整）。`POST /auth/register`（201 并自动登录；本版不发送邮箱验证码，只校验格式与唯一性；用户名 3–24 位字母/数字/`_`/`-`/中文，密码至少 6 位）、`POST /auth/login`（用户名或邮箱，大小写不敏感）、`POST /auth/logout`；登录/注册限流 12 次/分；account 模式写请求校验同源 `Origin`。`GET /me` 新增 `auth`、`authenticated`、`email`。角色新增 `anonymous`（只读）与 `user`（站内完整权限）；访客写操作/运维接口返回 `401 请先登录`；`ticket_principal` 允许访客观看直播与媒体；任务/调度/webhook/导播只读/诊断/ops 改用 `read_ops`。
- 前端（`login.html` / `login.css` / `src/login.js` / `src/auth.js` 及 role/API/nav 更新）：双语响应式登录/注册页（双标签、前端校验、后端错误本地化、安全 `next` 跳转）；顶栏账号菜单（登录，或用户名 + 退出登录）；访客的 `data-perm` 控件禁用并提示「登录后使用」，链接与快速开赛跳转登录；`api.js` 使用同源凭据并在 401 时跳转 `login.html?next=…`；导播/后台等运维页对访客自动引导登录；token/off 模式保持原有界面。`login.html` 已加入无障碍与双语巡检页面。
- 测试与文档：`test_accounts.py`（7 项）覆盖密码哈希、重复/格式校验、会话生命周期/撤销/过期、访客只读与写拒绝、注册/登录/登出 cookie 流程、CSRF 同源与静态 token 兼容、前端契约。同步更新 `.env.example`、DEPLOY/PLATFORM/API/STATUS/ROADMAP/CHANGELOG/README（中英）；版本 2.5.0。未重打 Windows 二进制。

### 2.0.5 评测榜重复运行统计、波动区间与均值分排序（2.4.0）

- 后端（`evaluation/store.py` / `routes/eval.py`）：`leaderboard` 按模型/赛道聚合全部公开已完成 `eval-v2` 尝试。赛道条目新增 `attempts`、`bestScore`（仍为榜单主分 `score`）、`meanScore`、样本 `stddev`（n=1 为 null）、双侧 95% Student-t 置信区间 `ci95Low`/`ci95High`（自由度 1–30 查 t 临界值表，30 以上用正态 1.96，截断 0–100）与任务级 `passRate`；入口新增 `meanOverallScore`、`avgTrackStddev`、`repeatedTracks`、`totalAttempts`，`runs` 改为全部公开已完成评测数。`LEADERBOARD_SORTS` 新增 `mean`（按赛道均值，筛选赛道时取该赛道均值）；非法排序仍返回 400。
- 前端（`eval.html` / `eval.js` / `eval.css` / `i18n.js`）：工作台新增重复次数 1/2/3 轮，使用连续种子（显式种子越界校验 `≤ 2147483647 − (n−1)`，未填时随机基种子），顺序排队并提示批次状态；计划提示显示「题数 × 轮数」；榜单排序新增「均值分（重复运行）」；入口显示重复标签与均值行；能力条绘制 95% 置信区间带与均值刻度（悬停含最佳/均值/σ/CI/通过率/轮数）；附稳定性摘要与平均全能分标签；对比表扩展到 16 行，新增平均全能分、重复赛道与成绩波动（σ，越低越好）；双语文案与 320/390px 移动端无溢出一并验证。
- 契约与持续巡检：评测测试 20 个（新增重复统计/CI/私有评测排除/全量轮数/排序反转测试）；前端静态契约更新；假模型 Playwright 流程排队两轮（种子 777/778），验证种子越界拦截、两轮完成、重复标签/均值刻度与 `sort=mean`；全部 35 个 arena3d 场景以中画质复检（35/35 正常渲染、零页面/控制台错误）；观战教练/分享/剧场模式与评测 BYOK 工作台流程同步复测。

### 2.0.4 评测榜探索工具、3D 天空/PBR 材质与桌面物理（2.3.0）

- 评测榜（`eval.html` / `eval.js` / `eval.css` / i18n）：新增第三个「赛道题库」标签，含 8 张赛道指南卡片与 31 道公开题干（可按赛道筛选）；榜单增加模型/提供方/模型 ID 搜索、服务端 `sort` 排序（`overall` / `coverage` / `cost` / `latency` / `name`，非法值 400）、可复制深链（`track`、`sort`、`model`）、最多 3 模型对比托架（多序列 Canvas 雷达、图例、13 行指标表：全能分/覆盖/最低成本/最快单题/赛道胜出 + 8 赛道，最优格高亮、移动端滑动提示）；标签支持方向键、切换保持焦点；补齐中英文键。
- 3D 赛场（`arena3d.js` / `arena3d-models.js` / `arena3d-textures.js` / `mini-stage.js` + `assets/arena/`）：新增 10 张生成式贴图（2:1 2048×1024 等距柱状天空全景；毛毡、胡桃木、象牙大理石的 1024² 颜色/法线/粗糙度套图；共 22 张约 2.68 MB）。中/高画质把天空作为虚化旋转背景并生成 PMREM `scene.environment`；低画质与 `?textures=off` 保持程序化回退。材质覆盖通用桌台、国际象棋棋盘、代号网格、Coup 桌面木环与选手舱软垫，以及首页/观战迷你舞台。
- 物理（`arena3d-physics.js` 与 Node 测试）：棋子移动与镜头预设使用弹簧进度，新棋子/筹码落桌回弹，落位触发冲击波纹（移动青蓝，专属桌台更新金色），按 ≤33 ms 子步进保证低帧率下实时落稳；`window.__arena3dDebug.physics` 暴露计数。
- 交互修复：Web Coding 聚焦布局始终解析出有效选手（已有提交或再次点击聚焦卡不再空白），聚焦态再点返回网格；导播 API 返回 `status: live | ended`，导播页对已结束比赛禁用切镜并显示本地化只读提示；Embed SDK 在 `ready` 前排队并在就绪后逐条重放（修复双重 shift），观战 player 增加非切换语义 `play()` / `pausePlayback()`，`setLang` 同步 `<html lang>`。
- 契约与测试：`test_halo_textures.py` 期望 22 张贴图、预算 3.2 MB，并锁定天空/PMREM/毛毡/木纹/大理石/物理接线；评测测试 19 个（新增排序顺序与非法排序 API 测试）；`arena3d-physics.test.mjs` 4 项、`player.test.mjs` 2 项；Playwright 实测评测榜桌面/移动端（320/390px）、3D 高低画质物理与全站交互巡检（导播结束锁定、Web Coding 聚焦/弹窗、场馆、首页空态、嵌入演示）通过。

### 2.0.3 eval-v2 榜单与工作台细节打磨（2.2.1）

- 界面：`eval.js` 的 `TRACK_ORDER` 补齐 `code`，成绩条改为 `grid-auto-flow: column`（不再固定 7 列），能力画像 8 条，雷达与中英文短标签齐全；`eval.radarAria` 改为八赛道。
- 交互：启动时 `await selectRun(activeRunId)` 拉取详情；`runSignature` 相同不重建 DOM（保留展开面板与键盘焦点）；模型单选/运行记录切换不重建列表或失败恢复旧选中；`loadRuns` 失败用 toast；seed 上限 2147483647；失败任务的 pending 行显示 skipped；启动失败页加重试；切回榜单重绘雷达；tablist 结构整理并本地化 ARIA 标签。
- 权限：API run 响应带 `owned`；前端仅 owner 显示发布按钮；`eval.roleWriterHint` 给 director/coach 可写提示；`applyWriteAccess` 禁用 viewer 的模型表单/赛道/seed/提交复选框，移动端显示只读提示。
- 保护与评分：`store.publish_run` 拒绝旧 `suite_version`；`write` 额外字段报错；WebChain 根页面不再提示 X-Debug/X-User 链路；`web_html_spec` 门禁失败 score=0 并扩展 9 条禁止模式；`json_close` 以 `_leaf_count` 统计多余键/嵌套叶节点；runner 捕获单题与环境验证意外异常。
- 测试与验证：评测测试扩展到 18 项；本地演示库 + Playwright 实测桌面/移动端、中英文、viewer/admin；另起本地假 OpenAI 服务实测 BYOK 注册 → 快速 8 题评测 → 自动发布到榜单全流程（零控制台错误、移动端无横向溢出）。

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

## 三、待开发任务池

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

## 四、迭代规划路线图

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

### 1.14.0 — Benchmark 竞技场（2026-12-26）

- 新增七个旗舰 benchmark 赛制：国际象棋、德州扑克、秘密黑手党（狼人杀代理）、吹牛骰、终极井字棋、行动连线、上校博弈；总赛制数 16 → 23。
- 新增 `GET /benchmarks` 目录、`/games` 的 `benchmark`/`family` 字段、首页来源展示与 `docs/BENCHMARK-ARENA.md`；四个新专属 3D 场景 + 三个网格棋类 3D 场景。
- 修复国际象棋过期合法动作、扑克/吹牛骰/黑手党/上校博弈隐藏信息泄露与公开状态 JSON 序列化；全量门禁见 1.14.0 行。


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

## 五、开源溯源与复用边界

| 来源 | 版本/许可证 | 在本项目中的位置 | 复用范围 | 不做什么 |
|---|---|---|---|---|
| FastAPI / uvicorn / Pydantic | 见 `NOTICE`，MIT/BSD | `services/match/` | HTTP、校验、ASGI | 不把业务规则交给框架 |
| sse-starlette / jsonschema / fastjsonschema | 见 `NOTICE` | SSE、事件契约 | 传输与校验 | 不另造事件协议 |
| lit-html | 3.3.3，BSD-3-Clause | `apps/web/vendor/lit-html.js` | 零构建模板渲染 | 不引入前端框架/打包器 |
| three.js | 0.187.0，MIT | `apps/web/vendor/three/` | 3D 场景图、材质、相机、WebGL 渲染 | 不引入游戏引擎；不改第三方源码 |
| OrbitControls | 0.187.0，MIT | `apps/web/vendor/three/addons/controls/OrbitControls.js` | 镜头拖拽/缩放/平移 | 不替代自有镜头预设逻辑 |
| GLTFLoader / BufferGeometryUtils / SkeletonUtils | 0.187.0，MIT | `apps/web/vendor/three/addons/{loaders,utils}/` | 加载真实 glTF 模型（MIT，vendored） | 与 three r187 同版本；不改上游源码 |
| cannon-es | 0.20.0，MIT | `apps/web/vendor/cannon-es/` + `NOTICE` | 刚体物理引擎：终局礼花与吃子碎屑（仅 medium+ 动态加载） | low 跳过加载；不改上游源码 |
| Kenney City Kit Commercial / Nature Kit | 2.1 / CC0 1.0 | `apps/web/assets/arena/models/` + `NOTICE` | Melee Studio 远景微缩城市（9 个 GLB + colormap）；复用自有开源项目《现代富翁 · 环游四十格》 | 无需署名；保留 License.txt 原证 |
| Three.js 后期处理 | 0.187.0，MIT | `apps/web/vendor/three/addons/{postprocessing,shaders}/` | EffectComposer / RenderPass / UnrealBloomPass / OutputPass / ShaderPass / SMAAPass 与配套 shader（MIT，vendored） | medium/high+ 启用 Bloom/调色，medium 无 MSAA 时启用 SMAA；low 直出；不改上游源码 |
| axe-core | 4.14.1，MPL-2.0 | `services/match/engine/vendor/axe-core/`、`services/match/engine/axe_rules.json` | 可选浏览器模式全量 axe 审计；静态模式复用规则 ID/impact/help 目录；附 LICENSE 与 LICENSE-3RD-PARTY.txt，不改上游语义 |
| TextArena | 0.7.4，MIT，可选 | `services/match/engine/` 适配层 | 确定性赛制环境 | 不作为运行时强依赖；不改上游规则 |
| python-chess | GPL-3.0，仅测试 | `services/match/tests/` | 读回 PGN 验证 | 不进运行时/镜像 |
| Kaggle Game Arena 数据 | CC BY 4.0 | 导入示例/演示库 | 真实对局样本与来源标注 | 不把数据集当自有内容转售 |
| HELM / OpenCompass / Artificial Analysis / PettingZoo / Werewolf Arena / Three.js 文档 | 仅调研引用 | `docs/RESEARCH-2026-11-24.md` | 方法论、竞品对标、技术可行性 | 不复制其代码或界面 |

**原则**：第三方只提供底层能力，必须通过适配层接入；核心事件流、观赛 reducer、教练队列、赛制协议由本项目自己维护。新增运行时依赖必须在同一提交更新 `NOTICE`，并跑许可证门禁。

## 六、变更纪律

1. 先改事件契约，再改 reducer/UI/测试；契约不通过不合并。
2. 任何“已交付”必须有远程提交、tag、门禁日志和演示包四件套。
3. 导入回放与真实直播共用渲染链路，但教练写操作只对真实直播开放。
4. 3D 是表现层，不是第二套真相；所有棋盘/选手/解说必须能从事件流重算。
5. 发布前跑 `bash scripts/verify_all.sh`，并保存原始日志到演示包 `validation.txt`。

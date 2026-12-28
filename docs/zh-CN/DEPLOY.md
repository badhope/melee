# 部署（反代 / 多副本 / 备份）

[English](../DEPLOY.md) · **简体中文**

四种形态，按规模选。

## A. 单机单进程（默认）

```bash
python scripts/serve.py --host 0.0.0.0 --port 8099
```

前端与 API 同端口；SQLite WAL；内嵌 worker（默认 4 线程）跑比赛与渲染。

适用：个人 / 内网演示 / 单机 10–50 人同时观看。

## A2. Docker Compose（前端 + API 同源）

```bash
docker compose up --build
# 打开 http://127.0.0.1:8088/
```

`deploy/Caddyfile` 把页面交 `file_server`，其余路径（`/matches`、`/archive`、
`/stats`、`/share`、SSE）全部反代到 `match:8099`，SSE 单独关掉缓冲。

**为什么必须这样配**：前端按同源请求 API。旧 compose 里 Caddy 只做静态文件、
API 另开 8099 端口，页面上的赛事库、统计、观赛全部 404。要么同源反代（本配置），
要么用 `?api=http://127.0.0.1:8099` 并配 `MELEE_CORS_ORIGINS`。

## B. 反向代理 + 单副本

必须显式声明代理层数，否则 `X-Forwarded-For` 不被信任，限流会把所有请求当成同一个 IP：

```bash
MELEE_TRUSTED_PROXY_HOPS=1 \
MELEE_FORWARDED_ALLOW_IPS=127.0.0.1 \
MELEE_CORS_ORIGINS=https://melee.example.com \
python scripts/serve.py --host 127.0.0.1 --port 8099
```

要把 `/embed/{id}` 嵌到别的站点，加 `MELEE_EMBED_ORIGINS=https://partner.example.com`（逗号分隔）。不加时只允许同源嵌入，`X-Frame-Options` 保持 `SAMEORIGIN`。

`scripts/serve.py` 会校验：`MELEE_TRUSTED_PROXY_HOPS>0` 但没给 `MELEE_FORWARDED_ALLOW_IPS` 时直接退出（避免"以为开了鉴权其实没开"）。

Caddy 示例：

```caddyfile
melee.example.com {
    reverse_proxy 127.0.0.1:8099 {
        header_up X-Forwarded-For {remote_host}
    }
}
```

**注意**：`header_up X-Forwarded-For {remote_host}` 会覆写客户端伪造的值，这是必须的。
若用 nginx，用 `proxy_set_header X-Forwarded-For $remote_addr;` 而不是 `$proxy_add_x_forwarded_for`。


### 账号模式（注册 / 登录）

让访客未登录只读浏览、注册后可以开赛/跑评测/导播：

```bash
MELEE_AUTH=account \
MELEE_COOKIE_SECURE=on \
MELEE_TRUSTED_PROXY_HOPS=1 \
MELEE_FORWARDED_ALLOW_IPS=127.0.0.1 \
python scripts/serve.py --host 127.0.0.1 --port 8099
```

注册填写用户名、邮箱、密码即可；**v2.6.0 暂不发送邮箱验证码**，邮箱格式正确且未被占用就算注册成功。访客只拥有只读权限，可浏览公开页面与只读接口；所有写/运维接口返回 `401 请先登录`。会话 cookie 为 `HttpOnly` + `SameSite=Lax`（`MELEE_COOKIE_SECURE=on` 时仅 HTTPS 发送），反代需保留 `Host` 并设置 `X-Forwarded-Proto $scheme`（Caddy 默认已处理）。登录/注册按 IP 限流 12 次/分钟；跨站写请求会被 `Origin` 校验拒绝。

## C. API + 独立 worker + Redis

```bash
# 副本 1、2（只服务 HTTP，不跑任务）
MELEE_INLINE_WORKER=off MELEE_WORKER=off \
MELEE_BROADCAST=redis MELEE_REDIS_URL=redis://redis:6379/0 \
MELEE_RATELIMIT=redis \
MELEE_SECRET_KEY=... MELEE_TICKET_SECRET=... \
python scripts/serve.py --host 0.0.0.0 --port 8099

# worker（可多开，每台跑一个）
MELEE_WORKER=on MELEE_WORKERS=4 \
MELEE_BROADCAST=redis MELEE_REDIS_URL=redis://redis:6379/0 \
python -m services.match.worker --db /data/match.db
```

关键点：

| 事项 | 说明 |
|---|---|
| 数据库 | 所有副本共用一个 SQLite 文件（NFS 不推荐）；再往上换 Postgres 需改 `eventlog.py` / `workqueue.py` |
| 广播 | `MELEE_BROADCAST=redis`，否则 A 副本的观众看不到 B 副本的比赛 |
| 限流 | `MELEE_RATELIMIT=redis`，否则每副本各算一份 |
| 票据 | **无状态签名**，任何副本都能验签；`MELEE_TICKET_SECRET` 必须各副本一致 |
| 配额 | `quotas` 表共享，单语句条件更新，多副本不会超发 |
| 凭据 | `MELEE_SECRET_KEY` 必须各副本一致，否则队列里的密文在别的副本解不开 |

## D. 分享与对外展示

分享卡与分享页依赖 `request.base_url` 生成绝对 URL。反代后面部署时：

```bash
MELEE_CORS_ORIGINS=https://melee.example.com python scripts/serve.py --host 127.0.0.1 --port 8099
```

并确保反代不覆盖 `Host`（Caddy 默认透传，nginx 需要 `proxy_set_header Host $host;`）。
否则 `og:image` 会指向内网地址，社交平台的预览图会裂。

验证：

```bash
curl -s https://melee.example.com/share/<matchId> | grep 'og:image'
# 期望：og:image 是 https://melee.example.com/matches/<matchId>/card.png
```

## 备份与恢复

SQLite 在线备份（不锁库）：

```bash
sqlite3 /data/match.db ".backup '/backup/match-$(date +%F).db'"
```

恢复：停服务 → 用备份替换 `match.db`，删除同目录 `match.db-wal` / `match.db-shm` → 启动。
验证：`curl /health` 返回 `{"status":"ok"}` 且 `/matches` 能列出历史场次。

建议 cron 每日一次，保留 7 天。

## 健康检查、指标与追踪

| 端点 | 用途 | 典型用法 |
|---|---|---|
| `GET /health` | 数据库 + 队列可读 | K8s liveness/readiness、负载均衡健康检查 |
| `GET /metrics` | Prometheus 文本（HTTP 请求数/延迟/状态码 + 业务 Gauge） | Prometheus 抓取 |
| `GET /metrics/business` | 业务指标 JSON（每场事件数、队列状态） | 人工排查 |

告警建议（都是用户可见症状）：

| 告警 | 条件 | 处置 |
|---|---|---|
| 服务不可用 | `/health` 连续 3 次非 200 | 看容器日志、检查磁盘 |
| 请求错误率高 | `http_requests_total{status=~"5.."}` 5 分钟 > 1% | 看 traceback |
| 任务积压 | `melee_jobs_total{status="pending"} > 20` 持续 10 分钟 | 加 worker 或查卡住的任务 |
| 任务失败 | `melee_jobs_total{status="failed"} > 0` | `GET /jobs?status=failed` 看 `lastError` |
| 延迟劣化 | p95 `http_request_duration_highr_seconds` > 2s | 看慢查询 / 磁盘 |

分布式追踪默认关闭；配置 OTLP HTTP 端点即可开启：

```bash
MELEE_TRACING=otlp \
MELEE_TRACING_ENDPOINT=http://127.0.0.1:4318/v1/traces \
python scripts/serve.py --host 0.0.0.0 --port 8099
```

开启后每个 `POST /matches` 响应带 `X-Trace-Id`，`GET /jobs/{jobId}` 返回同一个 `traceId`。W3C `traceparent` 存在 `jobs.trace_parent`，独立进程的 worker 会据此恢复父上下文、继续同一条 trace，因此独立 worker 也要配相同的 `MELEE_TRACING` / `MELEE_TRACING_ENDPOINT`。一场比赛会依次出现 `POST /matches` → `melee.queue.publish` → `melee.job.process` → `melee.match.play` → `melee.match.turn` → `melee.agent.act`；失败置 ERROR 并记录异常。API 与 worker 想在 Jaeger 里分开显示时，用 `MELEE_TRACING_SERVICE_NAME` 区分。

Compose 里可用可选 profile 启动 Jaeger（UI 端口 16686，OTLP HTTP 端口 4318）：

```bash
MELEE_TRACING=otlp docker compose --profile tracing up --build
# 打开 http://127.0.0.1:16686，按 trace id 搜索
```

`/metrics`、`/metrics/business`、`/health`、`/ops/health` 默认不建 server span（可用 `MELEE_TRACING_EXCLUDED_URLS` 调整）。collector 挂掉时只记警告，不阻断比赛。

## 回滚

镜像按 commit 打 tag；回滚就是 `docker run` 上一个 tag。
数据库 schema 只有加表/加列（`CREATE TABLE IF NOT EXISTS`），没有破坏性迁移，旧版本能读新库的既有表。
唯一注意：`jobs` / `events` 的历史数据新旧版本都兼容。

## 已知限制

1. **SQLite 单写**：并发写靠 WAL + busy_timeout + 序号重试，实测 6 线程 × 30 条无丢失；再高的写入量应换 Postgres。
2. **媒体票据无状态**，但**媒体文件在本地磁盘**：多副本必须共享同一 `clips/` 目录（或改用对象存储）。
3. **配额按 UTC 日**滚动，跨时区用户会看到"半夜重置"。
4. **限流按 IP**，NAT 后的多个用户共享额度。
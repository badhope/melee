# Observability Pack (1.25)

- Prometheus alerts: `deploy/observability/alerts.yml` (queue backlog > 20, failed jobs, HTTP 5xx rate, `/ops/health` problems, stuck matches > 1h).
- Grafana dashboard: `deploy/observability/grafana-dashboard.json` (request rate, queue depth, ops problems, live/stuck matches, events per match).
- Metrics: `/metrics` (HTTP + `melee_events_total`, `melee_jobs_total`) and `/ops/metrics` (ops snapshot: queue pending/running/failed/oldest, match counts, problems).
- Trace correlation: responses carry `X-Trace-Id`; JSON logs from the service include the same id; queue jobs store `trace_parent` and expose `traceId` on `/jobs/{id}`.
- Structured log convention: `ts`, `level`, `logger`, `msg`, `traceId` (when active).

## Runbooks
- **Queue backlog**: check `/jobs?status=pending`, worker count `MELEE_WORKERS`, DB lock contention; scale workers or drain failed work.
- **Dead letters**: inspect `/jobs?status=failed`, `/webhooks/deliveries`, then redispatch or fix payload.
- **HTTP 5xx**: filter logs by `X-Trace-Id`, check `/ops/health` and DB availability.
- **Ops checks**: `GET /ops/health` lists each failed check (`backlog`, `oldestPending`, `failureRate`, `stuckMatches`).
- **Stuck matches**: look for live matches older than 1h; check worker last error and run `python -m services.match.cli diagnose <matchId>`.

## Load baseline
`docs/benchmarks/load-1.25.json` records a 5-minute run: 8 concurrent matches + 32 SSE viewers on 4 vCPU Linux; thresholds: SSE first-byte p95 ≤ 2000ms, health p95 ≤ 500ms, zero errors; RSS recorded, CPU sampled by `scripts/load_baseline.py`.

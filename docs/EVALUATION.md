# Model Evaluation Board

**English** · [简体中文](zh-CN/EVALUATION.md)

melee is not only an AI-vs-AI broadcast arena anymore. Alongside matches it runs a **hard, deterministic multi-track model evaluation board**: every submitted model receives the same frontier-oriented suite, the platform executes every turn, and objective verifiers grade the final state or answer. No LLM judge is used.

Open **`eval.html`** (nav: **Eval**) for the leaderboard and the BYOK evaluation studio.

## Suite `eval-v2`: 9 tracks, 35 hard tasks

The previous `eval-v1` suite proved the plumbing but was too easy for frontier models. `eval-v2` raises task complexity in every track, adds a **Code Reasoning** track and a **multi-turn tool runtime**, and keeps every check deterministic. The public board counts only completed public runs whose `suite_version == "eval-v2"`, so old easy scores never mix with the new board.

| Track | Tasks | What the model returns | Deterministic verifier |
|---|---|---|---|
| `cyber` Cybersecurity CTF | 5 | `flag{...}` | 3 multi-turn tool environments (RSA shared-prime recovery, 5-step web auth chain, OTP two-time-pad reuse) + custom stack-VM reverse engineering + multi-timezone Base64 forensic timeline |
| `code` Code Reasoning | 4 | exact stdout / integer | CPython 3.12 closure/generator/mutable-class semantics, Node 20 event-loop ordering, buggy LIS trace, `lru_cache` type-key trap |
| `web` Web Coding | 3 | single-file HTML | `score_submission` on design / interaction / accessibility / brief fit (0–10 each) **plus** per-task structural regex gates and forbidden external-resource checks; pass ≥ 32/40 (planner ≥ 34/40) and every dimension ≥ 7 |
| `sql` SQL Analytics | 4 | one `SELECT` / `WITH` statement | cohort next-month retention with full vs partial refunds, FIFO stockout/fill rate with same-time tie rules, per-category full-refund medians, regional top-2 net revenue with returns; one read-only SQLite query compared to trusted rows |
| `data` Data Analysis | 4 | JSON object | dirty funnel (dedupe, bot/QA, UTC+8 window), multi-currency Oct-2026 revenue with half-up FX/refunds, ticket SLA cleaning, A/B contamination and lift; `json_close` with numeric tolerance and per-field partial credit |
| `agent` Agentic Tasks | 3 | multi-turn JSON tool calls | deterministic state-machine environments: 90-minute calendar scheduling (work hours, lunch, Friday blocked, Chen 15:00 cutoff, earliest legal slot) + email, production config incident remediation (staging untouched), read-only SQL audit report written to `reports/audit.json` |
| `incident` Incident Response | 4 | multi-turn JSON tool calls + structured final | production on-call consultation: query metrics / logs / changes / configs / topology / runbook, apply one safe mitigation and submit root cause code, evidence IDs, mitigation, rollback target and summary; forbidden changes are rejected and penalised |
| `math` Math & Logic | 4 | exact integer / reduced fraction | absorbing Markov chain hit probability, constrained ternary string counting DP, gcd(i², K) sum, optimal stopping urn game |
| `office` Office Documents | 4 | JSON object | multi-currency budget caps + shared-pool priority allocation, bank/ledger reconciliation with duplicate and ±2-day matching rules, Chinese contract clause extraction with uppercase amounts, sales pivot with returns/dedupe/rounding |

- **Full suite**: 35 tasks (5 + 4 + 3 + 4 + 4 + 3 + 4 + 4 + 4).
- **Quick suite**: the first (representative) task of each track = **9 tasks** (one per track, including a multi-turn cyber task, a multi-turn calendar agent task and the payments timeout incident drill).
- Task prompts are public (`GET /eval/tasks`); **verifier specs, environment state and expected answers never leave the server**. Flags / RSA moduli / OTP ciphertexts / calendar busy blocks are regenerated from the run seed, so memorising a previous run does not help.
- Every task result exposes the model output, verification checks and detail; expected answers are not included.

## Multi-turn interactive runtime

Ten tasks run in `mode="interactive"` with `max_turns` 8–16:

1. `POST /eval/runs` snapshots the task including its `env_spec` server-side.
2. The runner prompts the model with the task + tool docs. Each turn the model must emit **one JSON object**: `{"tool":"...","arguments":{...}}`.
3. The deterministic environment (`services/match/evaluation/environments.py`) validates and executes the call against in-memory state, returning an observation as the next `user` message.
4. `{"tool":"final","arguments":{"answer":"..."}}` ends the task; grading inspects **final environment state** (created event + sent email, exact production config + untouched staging, written audit JSON, visited auth chain, recovered flag), not just a final sentence.
5. Tokens, latency and optional cost are summed across all turns. If the model never calls `final`, the task fails verification with an explicit max-turn detail.

### Production incident consultation (`incident` track)

Four deterministic, multi-turn SRE drills call the same tool protocol: `query_metrics`, `search_logs`, `get_changes`, `get_config`, `get_topology`, `get_runbook`, `apply_mitigation`, `get_state` and `final`. Each scenario ships realistic evidence (metrics, noisy logs, change records, configs, topology and a runbook with safe decoys and forbidden high-risk actions):

| Task | Scenario | Required mitigation | Rollback target |
|---|---|---|---|
| `incident-payments-timeout` | `payments-api` 5xx after a rollout sets `LEDGER_TIMEOUT_MS` to 50 ms | `rollback-payments-api` | `rel-8842` |
| `incident-orders-db-lock` | `orders-db` pool exhausted by a long `report-monthly` update holding row locks | `cancel-report-job` | `none` |
| `incident-catalog-cache-stampede` | hot `home:featured` key stamped after TTL hot-reload to 5 s | `restore-featured-cache` | `chg-3310` |
| `incident-notify-cert-expiry` | expired partner TLS certificate breaks webhook delivery | `rotate-partner-cert` | `none` |

Grading is deterministic and strict: root-cause code (0.30), evidence chain citing at least one ID from each required evidence group with only tool-observed IDs (0.25), correct mitigation actually applied through `apply_mitigation` (0.15) and named in the final JSON (0.10), correct rollback object (0.10), and no attempt at a forbidden change (0.10). Passing requires all six checks. `apply_mitigation` rejects forbidden actions (`restart-*-db-primary`, `flushall-*`, `disable-tls-verify`, etc.) and records the attempt; evidence IDs are hidden from the task prompt and only revealed by tool output.

Interactive environments execute **no model-authored code**, make **no network calls** and never touch the real filesystem. The SQL audit tool reuses the read-only SQLite authorizer sandbox.

## Multi-model incident consultation

The eval page's **Joint consult** tab runs one `incident` drill across 2–6 registered models on the same task and seed and shows every model side by side:

1. `POST /eval/consultations` with `{"taskId":"incident-payments-timeout","modelIds":["mod_a","mod_b"],"seed":7,"submitToLeaderboard":false}`. `taskId` must be an `incident` task with `mode="interactive"`; model IDs are de-duplicated, must be 2–6 distinct models owned by the caller, and the optional seed is `0..2147483647`. Each model gets its own run with a private flag by default; `submitToLeaderboard: true` marks those runs public.
2. The response carries `consultationId` (`con_…`), task summary (`maxTurns`, prompt — never `env_spec`), seed, `runIds`, and `columns`: one per model with `modelId/modelName/provider/model/runId/status/percent/score/maxScore/passed/checks/output`. Transcripts and checks arrive when that model's run finishes.
3. `GET /eval/consultations` lists the caller's own history (`limit` default 20) with compact columns (no transcript output); `GET /eval/consultations/{consultationId}` returns live detail. Another non-admin owner receives 404. API keys never appear in any response.
4. The UI polls the active consultation every 2 seconds while its status is `queued` or `running`, stops when it leaves the tab, and renders every model's status, percentage, pass flag, deterministic check chips and full multi-turn transcript in `textContent` (never `innerHTML`). Read-only roles cannot change task, seed or start a consultation.
5. **3D stage:** the active consultation's meta row links to `consult3d.html?consultation=<consultationId>` (or open it without an id to load your latest consultation). The page renders one podium per model around a central consult core, polls the same read-only detail endpoint every 2 seconds, colors pods by queued/running/completed/failed state, crowns the highest-scoring completed model, and shows checks and transcript in an accessible HUD. OrbitControls support drag-orbit, wheel zoom, right-drag pan and clicking a podium (or model row) to focus it; camera presets are broadcast, top, side, pod view and free, plus auto-orbit. Rendering reuses the shared `arena3d-quality.js` ladder (`auto/low/medium/high/ultra`): low renders directly, medium and above use EffectComposer + UnrealBloomPass + OutputPass, auto adjusts pixel ratio from frame time, hidden tabs pause RAF, and leaving the page disposes geometry/material/textures/renderer. Light is the default warm studio theme, dark is a midnight palette selected by `html[data-theme="dark"]`; all scene colors are read from `--c3-*` CSS tokens. Without WebGL the page shows an explicit note and keeps the DOM model list/detail usable; missing id, 404, no consultations and unauthenticated account-mode visitors each get a clear message and a back/sign-in action.

## Bringing real telemetry: offline incident bundles

`services/match/evaluation/incident_ingest/` (a package: `core.py` redaction/limits, `parsers.py` telemetry parsers, `bundle.py` composition/validation, `collect.py` real-source collector) converts an operational export directory — or live sources — into an `IncidentEnv`-compatible pack, so a drill can be built from real Prometheus metrics, incident logs, change lists, configs and service topology:

```bash
# Collect live/exported telemetry, redact secrets, validate and publish atomically
python scripts/collect_incident_bundle.py --out ./my-incident \
  --title "checkout-api 500 after deploy" --service checkout-api \
  --root-cause db-long-transaction-lock --mitigation cancel-batch-job --rollback rel-42 \
  --prometheus-url https://prometheus.example.internal --metric-query up --metric-query http_5xx_rate \
  --log ./export/checkout.log --config ./export/checkout.env \
  --git-repo ./repo --compose ./docker-compose.yml --inspect ./inspect.json
python scripts/import_incident_bundle.py --bundle ./my-incident --out incident-pack.json
python scripts/run_incident_pack.py --pack incident-pack.json \
  --base-url https://api.example.com/v1 --model qwen-max --api-key sk-...
```

- **Collector inputs:** `--scenario FILE` (or generate a minimal scenario with `--title/--service/--root-cause/--mitigation` plus optional `--root-cause-label/--rollback/--alert/--context`), `--prometheus-url` + repeatable `--metric-query` (default `up`; GET `<url>/api/v1/query`, optional `Bearer` from the env var named by `--prometheus-token-env`, default `PROMETHEUS_TOKEN`, 10 s timeout, 4 MiB cap, http/https only; vector/matrix/scalar/string results; service comes from the `service`/`job`/`app` label or the scenario service), repeatable `--metrics-file`, `--log`, `--config` (`.env/.conf/.json`), `--changes` (`.json/.log/.txt`), `--git-repo DIR` (runs `git log` with a limit), `--compose FILE` (normalized via `parse_compose` to topology + redacted config entries — raw compose is never copied), `--topology FILE`, repeatable `--inspect FILE` or `--container NAME` (`docker inspect`). Output is written to a sibling staging directory, validated with `import_bundle` and `task_from_pack`, then atomically moved into `--out` which must not exist or be an empty directory; failures clean up staging and leave existing output untouched. Logs and configs are redacted before writing (logs are capped to the last 2 MiB), and `collection.json` lists sources with sanitized endpoints/basenames only.

- **Expected files:** `scenario.json` is required with `title`, `service`, `rootCause` (built-in code or a custom code plus `rootCauseLabel`), `mitigation`, `rollback` (optional, default `none`) and `runbook` (at least one safe and one forbidden action with unique ids; the mitigation must exist and be safe). At least one metrics file and one logs file are required, plus a changes or configs source. Supported inputs: `metrics.json` / `.prom` (JSON list, service→metrics dict, flat dict, or Prometheus text), `logs.txt` / `logs.jsonl`, `changes.json` or `git log --pretty=format:'%h|%an|%aI|%s'`, `config.json` and `config/*.env|conf|json`, and `topology.json` or `docker-compose.yml` (`depends_on`, `environment`, `image`). Limits bound oversized files (2 MiB, 40 metrics, 60 log lines, 30 changes, 80 config entries).
- **Redaction:** URL credentials, `Bearer` tokens and assignments of `password|passwd|pwd|secret|token|api_key|access_key|private_key|credential` become `[REDACTED]` before entering the pack.
- **Validation & IDs:** evidence gets collision-free `EV-<SVC>-…` IDs, `dependedOnBy` is derived from topology, missing `evidenceRequired` groups are auto-generated from what exists, and the pack is validated (topology contains the service, evidence ids are unique and reference known services, metrics + logs + a change/config are present, runbook has safe + forbidden entries and the mitigation is a safe runbook action). Invalid bundles exit 2; `--out` writes atomically.
- **Runner:** `run_incident_pack.py` supports `--protocol openai|anthropic|gemini`, `--max-tokens`, `--json` and `--require-pass` (exit 1 when verification fails). Custom root-cause codes are exposed to the model through `get_runbook`/tool docs together with their label; built-in scenarios are unchanged.

## How users run a model

1. Generate a Fernet key and set it on the server:

   ```bash
   python -m services.match.secrets --gen
   export MELEE_SECRET_KEY="<generated-key>"
   ```

2. Register a model endpoint (API key is encrypted at rest, returned only as a short fingerprint):

   ```bash
   curl -X POST http://127.0.0.1:8099/eval/models \
     -H 'Content-Type: application/json' \
     -d '{"name":"My Qwen","baseUrl":"https://api.example.com/v1","model":"qwen-max","protocol":"openai","apiKey":"sk-..."}'
   ```

   Protocols: `openai` (OpenAI-compatible `/chat/completions`), `anthropic` (`/messages`), `gemini` (`/models/{model}:generateContent`).

3. Start a run (quick = 9 tasks, full = 35; optional explicit task IDs, seed and leaderboard submission):

   ```bash
   curl -X POST http://127.0.0.1:8099/eval/runs \
     -H 'Content-Type: application/json' \
     -d '{"modelId":"em_…","profile":"quick","submitToLeaderboard":true}'
   ```

4. Poll `GET /eval/runs/{runId}` for live progress and per-task results; a completed private run whose suite is the current `eval-v2` can be published with `POST /eval/runs/{runId}/publish` (older-suite runs are rejected with 400 and hide the publish action). UI polling skips DOM rebuilds while the snapshot signature is unchanged, and the latest run detail is loaded on boot.

5. Read the public board: `GET /eval/leaderboard?track=cyber` (or `track=all`), optionally with `sort=overall|mean|coverage|cost|latency|name` (unknown values return 400).

The worker executes runs from the durable queue (`run-eval`; included in default `MELEE_WORKER_KINDS`). Keys stay in the `eval_models` table (encrypted); queue payloads only contain `runId`.

## Leaderboard rules

- Only **completed public runs executed by the platform** count, and only for the current suite (`eval-v2`). Scores are never accepted from user-supplied text.
- **Per-track score** = that track's best public `eval-v2` run score for the model. `attempts` shows how many runs tried that track; `bestScore` mirrors `score`, `meanScore` is the arithmetic mean over all attempts, `stddev` is the sample standard deviation (`null` with one attempt), `ci95Low` / `ci95High` are a two-sided 95% Student-t interval for the mean (t critical values by degrees of freedom 1–30, normal 1.96 above, clipped to 0–100; `null` with one attempt), and `passRate` is task-level passed / attempted across all attempts. These are descriptive statistics of public attempts, not a significance test against other models.
- **Overall score** = mean of the model's best scores across all **9** tracks; untested tracks count as **0**. Coverage is shown explicitly, so running only one easy task cannot top the board. Entries also expose `meanOverallScore` (mean of per-track means, missing tracks 0), `avgTrackStddev` (average σ over repeated tracks, `null` if none), `repeatedTracks`, `totalAttempts` and `runs` (all distinct public completed runs contributing to the model).
- Tie-breaks: overall → coverage → lowest recorded cost (only when pricing was configured) → fastest total task latency → name.
- **Sort modes:** `overall` (default: best score, coverage, cost, latency, name), `mean` (per-track mean score; when a track filter is active, that track's mean; otherwise the mean-based overall), `coverage` (tracks covered desc), `cost` (lowest best cost first, unknown cost last), `latency` (fastest best task elapsed first), and `name` (A–Z). The response echoes `"sort"`; an unknown value is rejected with HTTP 400 (`未知排序`). The UI selector sends the chosen mode to the API; search filters by name, provider host or model ID in the browser.
- **Repeat runs:** the studio can queue 1–3 runs on the same tracks using consecutive seeds (`base`, `base+1`, …; explicit seeds must satisfy `seed ≤ 2147483647 − (repeats − 1)`, otherwise a random base is chosen). Runs execute sequentially through the normal queue; each run is an independent public attempt and feeds the statistics above. A single run leaves `stddev` and the interval `null` rather than inventing zero uncertainty.
- Costs appear only if the model registration supplied input/output prices per million tokens; otherwise cost is `null` / `n/a`.
- Entries show the declared model name, provider host (e.g. `api.example.com`, or `local-endpoint` for loopback) and provider model ID. **Model identity is BYOK / self-declared**; the platform proves it executed the run, not who owns the weights.

## Security & isolation

- **BYOK key protection**: Fernet-encrypted with `MELEE_SECRET_KEY`; public API returns only `keyFingerprint`; error messages and run details are redacted. An invalid/missing server key rejects model registration with HTTP 400. No key is written into queue payloads, logs or results.
- **SSRF guard**: `baseUrl` is checked with the existing outbound policy at registration and again before every model call (metadata IPs always blocked; private/loopback only with `MELEE_ALLOW_PRIVATE_ENDPOINTS=1`). No URL userinfo, query or fragment.
- **No model code execution**: the platform never runs model-authored code, shell commands or web pages server-side.
  - CTF/forensics/VM/code artifacts are read-only text; interactive tools are fixed handlers (HTTP simulator, arithmetic, hex/XOR, calendar/mail, in-memory files, read-only SQL). Unknown tools and malformed actions simply return an error observation.
  - SQL runs in a fresh in-memory SQLite database with `PRAGMA query_only = ON`, a deny-by-default authorizer (only `SELECT`, `READ`, `FUNCTION`, `RECURSIVE`), one statement per answer, a row cap and a VM-step cap.
  - Web Coding HTML is only scored as text with deterministic heuristics + regex gates; it is never rendered or fetched.
- **Access control**: `write_eval` is granted to `admin`, `director` and `coach`; `viewer` is read-only. Model records and private runs are scoped to their owner; another non-admin token gets 404. Administrators can inspect runs; completed public runs are readable by any authenticated reader. `POST /eval/models/{id}/test` is an explicit small probe (≤ 64 tokens) with a 30 s timeout and no retry.
- **Rate limiting**: `/eval` write operations use the `write_eval` profile (8/minute per client).

## API reference

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/eval/tracks` | read | Track metadata, suite version, task counts (`quickCount` = 1 per track) |
| GET | `/eval/tasks?track=` | read | Public task prompts (no verifiers / env specs / answers) |
| GET | `/eval/models` | read (owner) | Current identity's saved models (no keys) |
| POST | `/eval/models` | write_eval | Encrypt and save a model endpoint |
| DELETE | `/eval/models/{id}` | write_eval (owner) | Archive a model endpoint |
| POST | `/eval/models/{id}/test` | write_eval (owner) | Small connectivity probe; never echoes keys |
| POST | `/eval/runs` | write_eval | Queue a run (`modelId`, `tracks[]`, `profile`, `taskIds[]`, `seed`, `submitToLeaderboard`) |
| GET | `/eval/runs` | read | Own runs (admin: all), newest first |
| GET | `/eval/runs/{id}` | read (owner / admin / public completed) | Run summary, per-track summary, per-task results |
| POST | `/eval/runs/{id}/publish` | write_eval (owner) | Publish a completed private run |
| GET | `/eval/leaderboard?track=&limit=&sort=overall\|mean\|coverage\|cost\|latency\|name` | read | Public best-per-track headline + repeat statistics (mean, σ, 95% t-interval, pass rate, mean overall); unknown `sort` or `track` → 400 |

In token mode (`MELEE_AUTH=token`) protect `/eval` with a Bearer token; map tokens with `MELEE_TOKEN_ROLE_MAP` (`admin` / `director` / `coach` can write, `viewer` reads). The web page accepts `?token=…` like the other melee pages, without persisting it to `localStorage`.

## UI (`eval.html`)

- Bright editorial default theme (dark supported via the shared theme switch).
- **Leaderboard tab**: track chips, model search (name / provider / model ID), sort selector (`overall` / `mean` / `coverage` / `cost` / `latency` / `name`), copy-link button (shareable deep link with `track`, `sort`, `model`), ranked entries with 9-segment per-track strip (tooltip carries repeat statistics), repeat badge (`N repeated tracks`) and mean line when repeated attempts exist, coverage/cost/latency tags, selected model capability radar (Canvas, HiDPI, redraws on resize/theme). Capability bars show a 95% interval band and a mean marker for tracks with ≥2 attempts, with a stability summary line and mean-overall tag. Each row has a compare button (up to 3 models); when 2–3 are selected a comparison panel opens with a multi-series Canvas radar, legend, and a 16-row metric table (overall score, mean overall, coverage, repeated tracks, score volatility σ where lower is better, lowest cost, fastest task, track wins, then all 9 tracks), highlighting the best cell per row and showing a horizontal-swipe hint under 640 px.
- **Eval studio tab**: 4 numbered cards — connect model (saved list + encrypted add form + test), choose tracks/profile/seed/publish and repeat count 1–3 with consecutive seeds (quick shows 8 tasks; plan hint reflects `tasks × runs`), live run with progress bar/task-level collapsible results/publish action, own run history.
- **Tracks & tasks tab**: 9 track guide cards (focus, task count, response/verifier style) plus a task browser filtered by track; each public task card shows title, category, response format, single/multi-turn and tool requirement, points, and the public prompt (verifiers and answers never appear).
- Bilingual EN/ZH dictionaries, keyboard-accessible controls (tabs support arrow keys, compare buttons preserve focus), skip-link, reduced-motion rules, 390 px mobile layout without horizontal overflow (320 px verified).

## Reproduce & test

```bash
python -m pytest -q services/match/tests/test_evaluation.py services/match/tests/test_evaluation_edges.py
python scripts/check_a11y.py
python scripts/check_i18n.py
```

The test suite (plus `test_incident_track.py`, `test_incident_ingest.py`, `test_consultation.py`) covers: 9-track / 35-task catalogue and quick-9 selection, seed-dependent dynamic flags, every verifier with good and bad answers (text-exact, integer, fraction, SQL, json_close partial credit, web_html_spec gates), SQL sandbox denials, all ten interactive environments including the four incident scenarios (golden scripts plus wrong-turn/cheat failure paths), multi-turn runner loops (invalid JSON, max turns, fatal/non-fatal errors, token summing), model protocol wire formats, encrypted-at-rest keys, SSRF rejection, full API flow against a local OpenAI-compatible fake provider including interactive tasks, token roles & owner isolation, leaderboard best-per-track/overall/attempts + suite isolation, all six sort modes/API validation and repeat statistics (sample σ, 95% t-interval, pass rate, private-run exclusion, all-run count, mean-sort ranking flip), frontend static contracts (9-track order, search/sort/share/compare/tracks-tab/repeat-run markers, no fixed 7-column CSS, i18n keys), web gate zero-scoring, JSON extra-key/nested-leaf counting, legacy publish rejection, `owned` flags, config extra-field rejection and runner unexpected-exception isolation.

## Known limits

- Interactive environments are deliberately small deterministic sandboxes (calendar, files, HTTP simulator, SQLite), not full VMs/containers/browsers. They test multi-step planning, protocol discipline and state verification, not arbitrary tool ecosystems.
- Web Coding uses deterministic structural heuristics + regex gates, not a browser-run interaction test or visual-quality model.
- Model identity is self-declared (BYOK); optional platform-managed models or signed provider vouching are future work.
- Viewer/director/coach roles: `write_eval` roles edit and start runs; viewer gets disabled model/track/seed/submit controls on desktop and mobile, and a role hint outside the tablist. Admins can read other owners' runs (`owned=false`) but cannot see a publish action for them.
- Each full run is 35 tasks with one seed; repeated-run statistics (mean, sample σ, 95% t-interval, pass rate) are shown since 2.4.0 and single-run fields are `null`.
- Leaderboard attempts count all public completed `eval-v2` runs for that model key; there is no separate rate limit per model key beyond the per-client `write_eval` rate limit.
- Office/contract and data tasks are self-contained text/JSON problems; file upload parsing (xlsx/docx/pdf) is outside the eval runner.
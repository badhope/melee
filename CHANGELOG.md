# Changelog

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [SemVer](https://semver.org/).

The full history, including the early 0.x builds, lives in the [Chinese archive](docs/zh-CN/CHANGELOG.md). This file keeps the releases a reader is most likely to care about.

## [2.24.0] — 2027-01-01

### Changed — Front Door: ten-language README, 24-second motion tour, rebuilt gallery from the 3D studio and repository cleanup

- **README front door:** `README.md` and `README.zh-CN.md` were rewritten around what a newcomer should see first — hero art (`docs/assets/readme-hero-en.png`, `readme-hero-zh.png`), badges, an 18-second animated tour (`docs/video/demo-en.gif`, `demo-zh.gif`), a live-demo button (https://melee.83.229.127.54.nip.io), highlights (45 games, five-tier GPU-aware 3D stage, 3D joint consultation, 9-track / 35-task evaluation board, Web Coding Arena, director/broadcast, self-hosting), a screenshot table, a 60-second quick start, BYOK boundary, architecture diagram and Star CTA. All stale image references are gone.
- **Ten languages:** added `README.zh-TW.md` (traditional Chinese), `README.ja.md`, `README.ko.md`, `README.es.md`, `README.fr.md`, `README.de.md`, `README.pt-BR.md` and `README.ru.md`; every file keeps the same language switcher, hero, motion tour, screenshot grid, demo CTA and license/brand footer. English is the canonical source; `docs/BRAND.md` + `docs/zh-CN/BRAND.md` document the language, asset and translation policy, and `docs/README.md` / `docs/zh-CN/README.md` link all ten languages.
- **Rebuilt gallery and motion assets:** deleted all 40 pre-3D screenshots and the old video/social assets; recaptured 12 screenshots per language (`01-home` … `12-mobile-watch`) from real isolated local instances, including the 3D chess and poker arenas, the light 3D joint-consultation stage, the evaluation leaderboard, Web Coding Arena, recap, season, director, and mobile home/watch; `scripts/make_brand_assets.py` renders the 1600×720 hero images and 1280×640 social cards from real gallery shots with the brand SVG; `scripts/record_walkthrough.py` records a ~24-second Chromium session (home scroll → chess watch with scrub → 3D chess quality toggle → 3D consultation quality toggle → evaluation board → Web Coding) and encodes H.264 MP4 plus 10 fps palette-optimized GIF.
- **Reproducible media pipeline:** `scripts/capture_gallery.py` rewritten for the 12-shot gallery (real live twenty-questions, real web-coding match, live 3D debug hooks, JPEG 3D shots, reduced-motion mobile contexts, zero-console-error enforcement); new `scripts/seed_eval_demo.py` starts a local fake OpenAI provider and creates four models, a quick 9-task evaluation with a published leaderboard, and a two-model incident consultation through the real API; `scripts/_harness.py` reads `MELEE_COOKIE` and sends `Origin` for account-mode writes; obsolete `scripts/capture_screenshots.py` and `scripts/make_social_card.py` deleted; `docs/screenshots/README.md` documents the 12-shot list and exact reproduction steps.
- **Repository, release and deployment hygiene:** removed outdated v1.x GitHub Releases (tags and CHANGELOG history retained), deleted stale dependabot branches, updated repository description/homepage/topics, published the `v2.24.0` GitHub Release with the demo GIFs, social cards, brand kit and `SHA256SUMS.txt`, synced GitHub/Gitee/GitCode `main` + tag, and deployed melee-hk with public verification. External blockers stay honest: no trusted Windows code-signing certificate (installer unsigned, no Windows binary rebuilt) and BYOK-only (no vendor-hosted models).
- **Tests and release:** new `test_brand_v224.py` checks README language switchers/relative links, the ten-language set, screenshot references against files on disk, animated GIFs (multi-frame, reasonable size), brand assets, version consistency at 2.24.0, deleted legacy assets/scripts/releases, and docs index links. Full `scripts/verify_all.sh` gate ALL GREEN (`/tmp/melee-verify-2240.log`; 1858 passed / 1 skipped, lines 93.05%, branches 85.67%, Chromium UI 49/49, contrast 26/26, i18n 23/0, a11y 0 across 10 pages, web gzip 324.6/720 KiB, acceptance 38/0, resilience 15/0, frontend 78/78, visual regression zero diff, installer template v2.24.0; one moderate Pillow advisory unchanged); deployed melee-hk and verified the public instance.

## [2.23.0] — 2026-12-31

### Added / Fixed — Remaining-work closure: failure-path quota rollback, 3D joint consultation stage, real telemetry collector

- **Failure-path quota and half-created matches:** `routes/season_routes.py` now refunds the pre-charged season quota on any `run_season` exception (not only `SeasonBusyError`) before re-raising. `routes/matches.py` reorders creation so quota → `log.create_match` → lineup snapshot → `enqueue_match` all happen before the commit point; any failure before enqueue calls `_rollback_failed_create` (deletes the pending `job-<matchId>` via new `workqueue.discard_pending`, removes `events` / `coach_messages` / `matches` / `match_lineups` rows when present, refunds one match quota) and maps `RuntimeError` to a readable 503. After enqueue succeeds the match is committed: an `ensure_inline_worker` failure is logged and never rolls back a job another worker may already own.
- **3D joint consultation stage:** new `apps/web/consult3d.html` + `src/consult3d.js` + `src/consult3d.css` renders 2–6 consultation pods around a central core from `GET /eval/consultations/{id}` (2s polling while queued/running, signature-gated DOM updates), with CanvasTexture scoreboards, status-colored cores/progress arcs, winner crown + particle burst, OrbitControls, clickable pods, broadcast/top/side/pod-view/free camera presets with eased tweens, auto-orbit, accessible HUD detail (checks, transcript), WebGL fallback note, and the shared five-tier `arena3d-quality.js` ladder (`auto/low/medium/high/ultra`, composer/Bloom/OutputPass above low, auto dynamic pixel-ratio governor, visibility pause, full geometry/material/texture disposal). Light is the default warm studio theme and dark is a midnight neon theme driven by `--c3-*` tokens and `melee:theme`; mobile layout keeps controls ≥44px with zero horizontal overflow. The active consultation meta row in `eval-consult.js` links directly to `consult3d.html?consultation=<id>`.
- **Real telemetry collector:** new `services/match/evaluation/incident_ingest/collect.py` + executable `scripts/collect_incident_bundle.py` assemble a validated incident bundle from a Prometheus HTTP API (`--prometheus-url`, repeatable `--metric-query`, `PROMETHEUS_TOKEN` env Bearer, vector/matrix/scalar/string parsed, 10s timeout, 4 MiB cap, http/https only), metrics files, log files (redacted, 2 MiB tail cap), `.env/.conf/.json` configs, changes JSON or real `git log`, compose topology/config (normalized via PyYAML `parse_compose`, never copies the raw compose), optional topology JSON, and `docker inspect` (live command or exported JSON): container service labels, image, env redaction, networks and `depends_on`. Everything is staged in a sibling temp directory, validated through `import_bundle` + `task_from_pack`, then atomically moved into an empty/non-existent output directory; failures remove the staging directory and leave the output path untouched. Secrets in logs/configs/changes/git/compose/inspect/URLs are redacted before writing, and `collection.json` records only sanitized endpoints and basenames.
- **Documentation alignment:** ROADMAP 1.20 delivered-reference heading, RELEASE signing checklist keeps its three unchecked items with an explicit external-certificate blocker note, EVALUATION EN/ZH document the collector and 3D stage, and CHANGELOG/STATUS/PROJECT-BASELINE/README advance to 2.23.0. External blockers remain honest: no trusted Windows code-signing certificate and no vendor-hosted models (BYOK only).
- **Tests and release:** new `test_audit_v223.py` (12 tests) covers pending-job discard, enqueue/lineup failure rollback and quota refunds, commit-before-inline-worker, season generic refund, collector end-to-end against a real local HTTP fake Prometheus + git repo + compose/inspect/config/log fixtures with secret-leak assertions, collector error cleanup, CLI JSON/exit codes, and 3D page/CSS/i18n/JS static contracts. Real headless Chromium acceptance covers entry from `eval.html#consult`, 3D render, pod click focus, camera presets, auto-orbit, quality switching (low direct vs high composer), light/dark themes, 390×844 mobile, missing-id/guest states, and zero console/page errors on the normal flow. Full `scripts/verify_all.sh` gate ALL GREEN (`/tmp/melee-verify-2230.log`); three-platform sync and melee-hk deployment recorded in `docs/archive/plans/2026-12-31-v2.23-remaining-work-plan.md`. No Windows binary rebuilt; installer unsigned.

## [2.22.0] — 2026-12-31

### Fixed — Repository-wide bug scan: request limits, quota/state correctness, resource cleanup and library replacements

- **Request body limits and JSON errors:** request body limits are now path-aware — `/matches/import-episode` and `/matches/import-episode/live` share the 8 MiB episode ceiling (+16 KiB envelope) instead of being blocked by the global 2 MiB limit, while a new pure-ASGI `_BodySizeLimitMiddleware` counts actual received bytes so chunked / missing-Content-Length requests cannot bypass the limit and returns a readable 413 after draining the tail within the time budget. Malformed JSON on `/matches/import`, both episode import routes, `/director/{id}/cue` and `/webhooks/redispatch` now returns 400 instead of 500; import routes refund pre-deducted daily quota when validation or ingest fails before a match is created.
- **Input validation and headers:** `director/cue` rejects `durationMs` values that are not integers (null/list/Infinity) with 400; `POST /webhooks/redispatch` rejects non-object bodies and runs blocking delivery in the thread pool; `parseStartAt` rejects NaN/Infinity; `POST /auth/ticket` signs the SSE ticket with the advertised 60-second lifetime; stream 429 responses carry IETF rate-limit headers and a real `Retry-After`; share links URL-encode match IDs; clip downloads accept only safe renderer filenames; export IDs are validated; Web Coding preview recorder config JSON escapes `<`, `>`, `&`; and account-mode CSRF compares the full `host[:port]` netloc so same-host different-port writes are rejected.
- **Rate limits and seasons:** `limits` window reset time (Unix timestamp) is converted to relative `reset_in` seconds, so `RateLimit: ...;t=` reports the actual remaining window and `Retry-After` stops being hard-coded to 60; double-round-robin `remaining_fixtures()` and `/seasons/{id}` `played` flags use ordered `(playerA, playerB)` pairs, so second legs are no longer treated as played (and no longer escape quota accounting).
- **Resource lifecycle:** ffmpeg render failure paths now close stdin, terminate/kill, wait and close pipes (`_stop_process`), eliminating orphan/zombie processes; LLM/HTTP agents close only their own httpx client pools and worker/season runners close agents in `finally`; live episode ingestion closes its `EventLog` on errors and keeps per-match locks in a weak-value table.
- **Library replacements:** `docker-compose.yml` parsing uses PyYAML only — malformed YAML raises `IncidentBundleError` (HTTP 422) instead of silently falling back to a hand-written parser; Prometheus exposition parsing uses the official `prometheus_client.parser.text_string_to_metric_families` (escaped labels, timestamps, NaN/Inf); account email validation uses `email-validator==2.2.0` (Unlicense, NOTICE updated) while preserving the displayed address case.
- **Frontend fixes:** Web Coding winner ribbon is rebuilt once per render instead of accumulating duplicate `wcRibbon` badges via `insertAdjacentHTML`; OBS overlay guards malformed `gameState.board` rows, `view.narration`, `view.players` and `lastMove` instead of throwing during render.
- **Tests and release:** new `test_audit_v222.py` (27 tests) covers body limits/chunked middleware, JSON errors, quota refunds, cue/webhook/time parsing, ordered double-round-robin fixture flags, relative rate-limit reset, ticket payload TTL, ffmpeg child cleanup, agent client ownership, filename validation, recorder escaping, email validation and frontend source contracts; `test_incident_ingest.py`, `test_api_routes.py` and `test_auth.py` updated for library/rate-header semantics. Full `scripts/verify_all.sh` gate ALL GREEN (`/tmp/melee-verify-2220.log`; see the archived v2.22 plan for exact counts), three-platform sync and melee-hk deployment recorded in `docs/archive/plans/2026-12-31-v2.22-bug-scan-plan.md`. No Windows binary rebuilt; installer unsigned; BYOK-only boundary unchanged.

## [2.21.0] — 2026-12-31

### Changed — Evaluation subsystem deep audit: per-track catalogue package, projected queries, batched consultation summaries

- **Catalogue modularization:** the 1,347-line `services/match/evaluation/tasks_v2.py` became an `evaluation/tasks_v2/` package — `common.py` (shared `_task`/`_interactive` builders), `builder.py` (`build_v2_tasks` in canonical track order) and one focused module per track (`cyber`, `code`, `web`, `sql`, `data`, `agent`, `incident`, `math`, `office`). `catalog.py` and `manifest.py` keep importing `build_v2_tasks` from the package; task ids, order and scoring are unchanged.
- **Projected run queries and dead-code removal:** `store.py` defines one `_RUN_PUBLIC_COLUMNS` projection shared by `get_run_detail`, `get_run_summary`, `list_runs` and the new `get_run_meta` (adds `owner` without snapshot/manifest/result payloads). `get_run_snapshot` and `get_run_manifest` read only their single column, `publish_run` checks only status/manifest columns, and the unused `get_run_internal` and `published_run_for` helpers are deleted. `list_runs(include_owner=True)` removes the admin list N+1; `run_eval_job` uses `get_run_meta` + `get_run_result_statuses` instead of loading full snapshot/detail payloads twice; run detail and log routes authorise from metadata before loading result bodies.
- **Leaderboard and batch summaries:** `leaderboard()` selects only the run columns it aggregates and joins `eval_results` to public/completed runs of the selected manifest instead of grouping the entire results table. New `get_run_summaries()` returns a batch of lightweight summaries in one connection with a window-function first-result lookup, and `list_consultations()` uses it to replace per-run connections with one batch. Synthetic benchmark (10 consultations × 6 models × 35 results, 120KB snapshots + 20KB manifests, 5KB outputs, 7-run medians): leaderboard 35.75ms → 11.70ms, `list_runs(owner, 50)` 27.20ms → 3.29ms, `list_consultations(owner, 30)` 28.94ms → 12.78ms.
- **Consultation correctness and UI rendering:** `_consultation_status()` is now the single status rule shared by detail and history (all completed → completed, mixed completed+failed → completed, all failed → failed, any running → running, otherwise queued) with explicit unit tests. `eval-consult.js` caches detail and history signatures so the 2-second poll skips DOM rebuilds when nothing changed, updates `#evConsultStatus` to running progress or the final `All N/N models finished` / `全部 N/N 个模型已完成` copy (new i18n keys in both languages), and clears the line when there is no active consultation.
- **Tests, gate and release:** `test_evaluation_edges.py` now covers `get_run_meta`, single-column snapshot/manifest reads, corrupt JSON fallbacks, `include_owner`, and batch-first-result parity; `test_consultation.py` adds status-rule and batch-store cases plus frontend contract markers; architecture EN/ZH docs describe the `tasks_v2/` package. Full `scripts/verify_all.sh` gate ALL GREEN (`/tmp/melee-verify-2210.log`): 1810 passed / 1 skipped, lines 93.22%, branches 86.12%, Chromium UI audit 49/49 (Firefox/WebKit unavailable locally: SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip 302.3/720 KiB (html 28.3, css 37.5, js 236.5), acceptance 38/0 (45 games), resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.21.0; ruff, bandit (0 medium), licenses, contract, CVE (1 moderate Pillow GHSA-rr9w-vmjp-9cg9), Docker and installer checks passed. Version 2.21.0; no Windows binary rebuilt and the installer remains unsigned; BYOK-only boundary unchanged. Release/deploy record lives in `docs/archive/plans/2026-12-31-v2.21-code-deepening-plan.md`.

## [2.20.0] — 2026-12-31

### Changed — Repository-wide code health: legacy shims removed, focused modules, lighter consultation history

- **Legacy compatibility removed:** `accounts.py` now accepts Argon2id only (the v2.5.0 `scrypt$` verification/upgrade branch, helpers and constants are gone; regression test asserts legacy hashes are rejected without rehash). `worker.judge_missing_key` takes the structured `player_id` keyword and no longer parses the old Chinese error text. Private compatibility aliases in `evaluation/client.py` (`_as_int`, `_content_text`) and `engine/textarena_adapter.py` (`_columns_from_board`, `_says_no_moves`) were deleted and tests import the real modules directly. Removed unused `_board` parameters in `word_association.py`, unused local/imports, and the unreachable duplicate return in `scripts/verify_dockerfile.py`.
- **Backend modularization:** `services/match/evaluation/incident_ingest.py` became a package — `core.py` (limits, errors, redaction, file readers), `parsers.py` (metrics/logs/changes/configs/compose parsers), `bundle.py` (bundle composition, validation, `task_from_pack`) and `__init__.py` public facade. Multi-model consultation persistence moved to `evaluation/consultation_store.py`, leaving `store.py` focused on models, runs, results, and leaderboard.
- **Frontend modularization:** the multi-model consultation controller moved out of `eval.js` (2,124 → 1,825 lines) into `apps/web/src/eval-consult.js` as `createConsultController(...)`, with explicit getters for models/active tab/write permission and `bind()` for DOM events. `eval.js` keeps only tab wiring and boot calls; all dynamic text still uses `textContent` only and static contract tests cover both files.
- **Performance and tooling:** added `store.get_run_summary()` selecting only run aggregate columns plus the first result's status/score/pass/error; consultation history and list views no longer load full transcripts, checks, snapshots, or manifests per column. `scripts/check_licenses.py --write` now preserves the human-maintained vendored sections after the dependency table instead of truncating NOTICE, and its unused `OPTIONAL`/`DEV_ONLY` constants were removed. Completed-consultation summary fields gained explicit regression coverage.
- **Docs refreshed:** bilingual README headers collapsed from 20+ historical release banners and duplicate "latest" blocks to one current release plus CHANGELOG/ROADMAP/EVALUATION links; ARCHITECTURE EN/ZH game counts (45 live / 44 without optional TextArena), module maps and account-hash text updated; `zh-CN/EVALUATION.md` interactive-task count corrected to 10; `docs/PLATFORM.md` and `evaluation/catalog.py` docstrings refreshed; `docs/zh-CN/REFERENCE-UPGRADE-PLAN.md` marked archived (v2.11–v2.16 delivered). Plan archived at `docs/archive/plans/2026-12-31-v2.20-code-health-plan.md`.
- **Tests and release:** full `scripts/verify_all.sh` gate ALL GREEN (`/tmp/melee-verify-2200.log`): 1809 passed / 1 skipped, lines 93.2%, branches 86.13%, Chromium UI audit 49/49 (Firefox/WebKit unavailable locally: SKIP), contrast 26/26, i18n 23/0, accessibility 0 problems across 10 pages, web gzip 301.9/720 KiB (html 28.3, css 37.5, js 236.1), acceptance 38/0, resilience 15/0, frontend 78/78, visual regression 4 shots zero diff, installer template v2.20.0; ruff/bandit/licenses/contract/CVE (1 moderate Pillow GHSA-rr9w-vmjp-9cg9)/Docker/installer passed. Version 2.20.0; no Windows binary rebuilt and the installer remains unsigned. External blockers unchanged (no trusted code-signing certificate, BYOK only).

## [2.19.0] — 2026-12-31

### Added — multi-model incident consultations and real telemetry incident packs

- **Multi-model same-incident consultation (`eval_consultations`, `/eval/consultations`):** pick one of the four `incident` drills, 2–6 registered BYOK models and an optional seed; each model runs the same task and seed in its own run. `POST /eval/consultations` returns a consultation with per-model columns, `GET /eval/consultations` lists the owner's history and `GET /eval/consultations/{id}` returns live progress, per-model score/pass flags, deterministic checks and the full multi-turn transcript. Runs stay private by default (`submitToLeaderboard` opts in); another non-admin owner gets 404 and API keys never appear in responses. New `eval.html` **Joint consult** tab (`多模型联合会诊`): task and model pickers, seed, progress badge, side-by-side columns with status/percentage/checks/transcript, history list, 2-second polling while queued/running, write controls disabled for read-only roles; all dynamic text uses `textContent` (never `innerHTML`). New `test_consultation.py` (4 tests) covers validation edges, a strong-vs-weak two-model run, private vs published leaderboard behaviour, store missing-run tolerance and frontend static contract.
- **Offline telemetry incident packs (`incident_ingest.py`):** turn real operational exports into a deterministic `IncidentEnv` scenario. Parsers accept Prometheus text or JSON metrics, plain-text or JSONL logs, `changes.json` or `git log`, `config.json` and `config/*.env|conf|json`, plus `topology.json` or `docker-compose.yml` (`depends_on`, `environment`, `image`). Secrets (password/passwd/pwd/secret/token/api_key/access_key/private_key/credential assignments, `Bearer` tokens, URL credentials) are redacted to `[REDACTED]` before packing. `scenario.json` supplies title/service/root cause/label/mitigation/rollback/runbook (at least one safe and one forbidden action, mitigation must be safe); the importer assigns unique evidence IDs, derives `dependedOnBy`, auto-groups required evidence when omitted, validates the pack and emits an `IncidentEnv`-compatible task snapshot. Custom root-cause codes are shown in `IncidentEnv.tool_docs()` with their label while built-in scenarios stay byte-identical. New CLIs: `scripts/import_incident_bundle.py` (atomic write, exit 2 on invalid bundle) and `scripts/run_incident_pack.py` (run a pack against any OpenAI/Anthropic/Gemini endpoint, transcript + score, `--require-pass` exits 1). New `test_incident_ingest.py` (9 tests) covers redaction, every parser branch, compose fallback, end-to-end import + golden solve, validation errors and CLI behaviour.
- **Docs, tests and release:** `docs/EVALUATION.md` + zh-CN document the consultation API/UI and telemetry importer; `test_architecture.py` and `test_evaluation.py` route/frontend contracts updated; ROADMAP/STATUS/BASELINE/README/CHANGELOG (en+zh) advance to 2.19.0; closeout plan archived at `docs/archive/plans/2026-12-31-v2.19-closeout-plan.md`.
- **Explicit external blockers (unchanged, not faked):** Windows installers remain unsigned (no trusted code-signing certificate); melee still runs BYOK models only (no platform-hosted models or vendor SLA). Out-of-scope list in ROADMAP is unchanged; no 3D consultation studio ships in this version.

## [2.18.0] — 2026-12-30

### Added — Production Incident Response track in eval-v2 (real-world engineering drill)

- **New `incident` track (4 hard multi-turn tasks, eval-v2 now 9 tracks / 35 tasks):** `incident-payments-timeout`, `incident-orders-db-lock`, `incident-catalog-cache-stampede`, `incident-notify-cert-expiry`. Each is a deterministic on-call drill with realistic metrics, noisy logs, change records, configs, topology and a runbook containing safe decoys plus forbidden high-risk actions.
- **`IncidentEnv` (`services/match/evaluation/incidents.py`):** controlled in-process tool environment exposing `query_metrics`, `search_logs`, `get_changes`, `get_config`, `get_topology`, `get_runbook`, `apply_mitigation`, `get_state` and `final`; unknown services/tools/actions return readable errors; evidence IDs are only revealed by tool output and tracked as `seen`; forbidden actions are rejected by change-safety policy and recorded.
- **Strict deterministic grading:** root cause code 0.30, evidence chain 0.25 (one ID from each required evidence group, only valid and tool-observed IDs), correct mitigation applied via `apply_mitigation` 0.15 + named in final 0.10, rollback target 0.10, no forbidden-change attempt 0.10; passed requires all six checks. Final JSON: `root_cause / evidence / mitigation / rollback / summary`; environment also accepts markdown-fenced JSON, prose-wrapped JSON and structured object answers.
- **Catalog, manifest, UI and docs:** `catalog.TRACKS` adds `incident` (生产事故会诊 / Incident Response); manifest now freezes 35 tasks / 9 tracks (hash recomputed); `eval.js` `TRACK_ORDER` gains `incident`, i18n adds `eval.trackShort.incident`, quick/full labels become 9/35 across bilingual copy, `eval.html` fallback text updated. `docs/EVALUATION.md` + zh document the new track, rubric, tools and scenarios; README advances to 2.18.0.
- **Tests:** new `services/match/tests/test_incident_track.py` (14 tests) covers all four scenarios' golden tool paths, forbidden-action rejection, partial credit, invalid/unseen evidence, rollback and JSON parsing edge cases, tool filtering/errors, determinism and multi-turn runner integration with a scripted model; existing eval tests updated from 31/8 to 35/9 and include golden scripts for all incident tasks.

## [2.17.0] — 2026-12-30

### Added — Benchmark Arena completion: all 10 planned benchmarks go native live (45 live games)

- **Ten new pure-function deterministic engines:** `go` (9×9 Go: capture, suicide ban, simple ko, pass-pass / 162-ply area scoring, 5.5 komi), `dark-hex` (7×7 hidden-stone hex connection, probing reveals + hands over turn, full-board count), `bargaining` (4 private-value items, alternating offers, accept/reject, six-offer draw), `word-association` (2 teams × 2, clue category → six candidates, 3/2/1 points over four rounds), `word-art` (2 teams × 2, 10 prebuilt ASCII motifs, four candidates, 3/2/1 points over three rounds), `coin-game` (2v2 private 6×6 boards, team colour preferences, +1/−1 coins, strict `[red1, blue1, red2, blue2]` alternation), `stratego` (10×10 hidden 40-piece formation, scout slides, combat table with engineer/bomb/spy/marshal rules, flag capture), `catan` (19-hex island with 54 vertices/72 edges, snake setup, deterministic dice, robber, roads/settlements/cities, 4:1 bank, first to 10 VP), `diplomacy` (12-territory compact map 2–4 players, simultaneous hold/move/support with cut supports, bounces, dislodges, majority centres), `avalon` (5–6 players, Merlin/Percival/Loyal vs Assassin/Morgana, team proposals, 5-vote track, missions, Merlin assassination).
- **Catalogue closed:** every entry in `services/match/benchmarks.py` is now `live` with a `gameId`; `liveGames == 45` with TextArena installed (44 without), zero `planned` entries. `registry.catalog()` exposes label/players/family/benchmark for all 10 new ids with `source: builtin`.
- **Agent / prompt / broadcast wiring:** per-game deterministic strategies in `agents/strategy.py` (Go/Stratego/Catan/Avalon/Word Art/Coin Game etc.) so default `BoardAgent` matches finish legally; ten new `PromptProfile` rule protocols in `prompting.py`; bilingual `game.*` labels in `messages.py` and `apps/web/src/i18n.js`; team labels `good`/`evil` in `teams.py` + `messages.py`; glyph/tone entries in `api.js`; bilingual demo rosters in `scripts/_demo.py` and `scripts/seed_demo.py` seed order extended.
- **Broadcast surfaces:** new engines expose rectangular `gameState.board` grids so the 2D `renderBoard` and generic 3D arena grid render Go 9×9, Dark Hex 7×7, Stratego 10×10, Catan 5×5, Diplomacy 2×6, Avalon 1×N, Bargaining 1×4, Word Association 1×6, Word Art 6×12 ASCII art and Coin Game 6×12 double board without special-case code.
- **Docs & tests:** `docs/BENCHMARK-ARENA.md` + zh add Batch 7, list all 45 games and replace the Planned/import-first section with “None”; README/README.zh-CN, STATUS, ROADMAP and PROJECT-BASELINE advance to 2.17.0. New `services/match/tests/test_benchmark_games_batch5.py` (23 tests) covers rules, hidden-information boundaries, illegal/error branches, forfeits, determinism and JSON serialization for all ten games; existing counts (35/34 → 45/44) updated in `test_benchmark_games_batch4.py`, `test_coup.py` and `scripts/acceptance.py`; `test_benchmark_games.py` now asserts the whole catalogue is live. Every game passes the full `test_games_parity.py` contract suite (269 tests: narration, director cues, offline/live parity, recap verification, frame rendering).

## [2.16.0] — 2026-12-30

### Added — replay, highlights and broadcast layer (overlay lifecycle, storyboard short film, rrweb operation replay)

- **OBS / CasparCG overlay lifecycle:** `apps/web/src/overlay.js` now exposes `window.meleeOverlay` with `update(data, debug)`, `play()`, `stop()`, `getState()` and version 1 (aliases `window.update` / `window.play` / `window.stop` keep the default CasparCG HTML template convention). `update` handles `matchId`, `lang`, `preview`, `visible`, a `view` snapshot and single `event`; `stop()` disconnects SSE, cancels reconnect timers and keeps the last rendered frame (never cuts to black), while `play()` re-fetches the recent 320 events and reconnects; `beforeunload` cleans up; repeated calls are idempotent. Lifecycle events `meleeoverlay:update/play/stop` are dispatched. The existing transparent DOM surface (`.ob-panel`, `.ob-board`, `.ob-last`, `.ob-narr`) is unchanged. New bilingual docs: `docs/OVERLAY-CASPARCG.md`, `docs/zh-CN/OVERLAY-CASPARCG.md`.
- **Declarative highlight storyboard (`services/match/highlight_spec.py`):** inspired by Editly's JSON edit spec — every clip is a data-only object with a scene layer, title/subtitle text layers, per-event timeline layers (`startMs`/`stopMs`/progress), narration layers extracted from `narration.line`/`thought.delta`, and a `transition` (`cut` first, `fade` 160 ms afterwards). Top-level spec carries format `melee.storyboard/1`, width/height/fps (default 1080×1920 @ 10 fps), full source events for offline reproducibility and a canonical `specHash`; `validate_storyboard`, `write_storyboard` and `build_highlight_spec` are pure helpers.
- **Storyboard renderer + API + recap UI:** `render_storyboard(spec, out_path)` renders all clips into one H.264 MP4 with fade blending between clips, spec-driven title/subtitle/narration layers (narration sits in the vertical safe area above the bottom chrome) and atomic temp-file replacement; same spec → same frame sequence. Routes `GET /matches/{id}/storyboard` (limit/perEventMs/template/lang) and `POST /matches/{id}/storyboard/render` return the spec, `storyboard.json` download (`GET /matches/{id}/clips/storyboard.json`, JSON content type) and MP4 URL. Recap page adds a **Vertical 1080×1920** template option and **Render vertical storyboard** button showing the video and storyboard.json link; zh/en i18n keys added. Existing per-clip rendering is untouched.
- **Web Coding operation replay (rrweb feasibility → shipped):** feasibility was confirmed: vendored `rrweb` 2.4.2 UMD (`apps/web/vendor/rrweb/rrweb.umd.min.js` + `style.min.css`, MIT, listed in NOTICE) records DOM interactions inside the sandboxed preview iframe when the preview is requested with `?record=1`; the server inlines the recorder bundle plus a tiny `postMessage` bridge into that opt-in response only (normal previews remain byte-identical to the submission; CSP remains `sandbox allow-scripts; default-src 'none'; connect-src 'none'`). The parent page validates `event.source`/match/player, streams events up to 3000 in the frame, stops via `melee-webcoding-host` message, and replays them with rrweb's `Replayer` in the modal. Web Coding inspect modal adds **Operation replay** (`wcReplayBtn`), recording status/event count, **Stop & replay**, **Record again**, responsive scaling and cleanup on close; zh/en keys added.
- **Tests / verification:** new `test_highlight_spec.py` (storyboard determinism, layers/narration/transitions, validation edge branches, vertical frame narration, real 1080×1920 MP4 + ffprobe, route sync/edge states, storyboard.json download); `test_broadcast_surfaces.py` adds the CasparCG lifecycle contract; `test_web_coding_arena.py` adds opt-in recorder injection/CSP + vendor/UI wiring; `test_architecture.py` route list updated. Browser-verified: overlay lifecycle (`stop` freezes frame/resumes SSE, language/preview/visibility updates, invalid data rejected), Web Coding recording (`录制中 · 11 个事件`) → Replayer playback with real page DOM, recap storyboard render (`1080×1920 · 2 段 · 10.8s` + storyboard.json link), zero console/page errors. Full gates green; no Windows binary rebuilt.

## [2.15.0] — 2026-12-30

### Added — multiplayer role/team credit attribution, role leaderboard and Werewolf bidding experiment

- **Role attribution engine (`role_stats.py`):** pure event-log-only module for `secret-mafia`, `coup` and `codenames`. Infers every player's role/team (Mafia/Detective/Doctor/Villager; Coup hands and primary role; Codenames captains/agents and dynamic teams), survival, key actions (night kills, doctor saves, investigations, votes, speeches; Coup claims/coups/assassinations/steals/challenges/blocks/reveals; Codenames hints/correct/neutral/opponent/assassin picks, forfeits) and computes `actionScore` (per-match normalised 0–100) plus `roleScore = 60% action + 40% team win credit`; `creditShare` sums to 1.0 per team; deterministic MVP. Never touches season 1v1 Elo.
- **Insights / recap / board APIs:** `/matches/{id}/insights` and `/recap` now return `roleStats` (bilingual role/team labels, players sorted with scores, key actions, teams summary); `/stats` adds `roleLeaderboard` aggregated over the latest 60 native multiplayer matches (`coup`, `codenames`, `secret-mafia`), scoped to melee (empty for imported stats) with per-game/role/player matches, wins, win rate, average/best role score and MVP count.
- **UI:** recap page adds a **Role performance** section (role/team badge, role score bar, action score, team credit share, survival, key actions, MVP highlight); home sidebar adds a **Role leaderboard** card using localized role labels; full zh/en i18n keys.
- **Werewolf Arena bidding experiment:** new `services/match/speaking_auction.py` deterministically mirrors Werewolf Arena's bid-based speaker selection (highest bid wins, previous speaker excluded, mentioned top bidders double-weighted, seeded RNG), plus `docs/zh-CN/WEREWOLF-AUCTION-REPORT.md` with 1200-seed simulation table (tie ~50/50; mention ≈66.5%; previous speaker excluded 100%; unique high bid 100%). Default Secret Mafia turn order and event contract are unchanged; no upstream dependency added.
- **Tests / verification:** new `test_role_stats.py` (7 tests: fixed coup/codenames/secret-mafia replay contribution assertions, event immutability, team credit/mvp/share invariants, leaderboard aggregation, archive overview native-only scoping, bidding determinism/bounds). Browser-verified home role board (6 rows) and codenames recap (4 role cards, MVP highlight), zero console/page errors. Full gates green; no Windows binary rebuilt.

## [2.14.0] — 2026-12-30

### Added — Inspect-AI-style frozen manifest, task contracts and EvalLog endpoint

- **Frozen manifest (`evaluation/manifest.py`):** one deterministic manifest freezes all 31 `eval-v2` tasks across 8 tracks, full server-side task hashes, scorer/solver/sandbox versions and the global isolation policy. Manifest id `melee-eval-v2-2026-12-30`, `manifestHash` sha256 of canonical JSON; mutating any task definition changes its `taskHash` and the manifest hash. `/eval/manifest` returns the public manifest.
- **Explicit task contract:** every `EvaluationTask` now declares Inspect-style `dataset / solver / scorer / sandbox` objects (also returned by `/eval/tasks` public serialization): dataset name/sampleId/version, solver tool_loop/single_turn + maxTurns + prompt version, deterministic scorer name/version/no-LLM-judge, and a per-task sandbox policy (`network=false`, `hostFilesystem=false`, `readOnlyHost=true`, kind-specific timeout). `verifier-v1` / `solver-v1` / `sandbox-policy-v1` constants live in `evaluation/models.py`.
- **Manifest-bound runs + leaderboard isolation:** `eval_runs` stores `manifest_id`, `manifest_hash`, full `manifest_snapshot`, `verifier_version`, `solver_version`; `eval_results` stores `verifier_version` (runner writes it on every outcome, including errors). `/eval/leaderboard` filters by `manifest_hash` (default current; optional `?manifest=<hash>` to inspect another frozen manifest) and never mixes manifests. Publishing a run from a non-current manifest is rejected. `/eval/tracks`, `/eval/tasks`, run responses and board responses expose manifest id/hash/current flags.
- **EvalLog endpoint (`GET /eval/runs/{run_id}/log`):** Inspect-style JSON with `version=2`, `status` (`started/success/error`), `eval` spec (`eval_id`, model, config, manifest metadata, sandbox), `plan.steps` (solver/scorer/scorers/sandbox), `results`, `stats` (timing + model token usage), `sandbox` isolation statement and per-task `samples` (input/output, nested score, checks, usage, `verifierVersion`, `taskHash`, per-task sandbox). Access mirrors run visibility (owner/admin/public-completed); no API keys, hidden verifier specs or expected answers.
- **No legacy compatibility:** on first connect, pre-manifest `eval_runs`/`eval_results` tables are dropped and recreated in the new schema; old-suite runs and `eval-v1` compatibility paths are removed (`create_run` rejects old suite versions). `eval_models` (BYOK credentials) is preserved. UI removes the legacy-suite badge in favor of the manifest badge, shows the manifest in the hero tag, adds a **Download EvalLog** action and updates the run list metadata.
- **Tests / verification:** new `test_eval_manifest.py` (4 tests: deterministic manifest + mutation sensitivity, legacy table drop preserving models, EvalLog contract/status mapping, API manifest + EvalLog + manifest-isolated board); existing evaluation tests updated from old-suite isolation to manifest isolation and assert `verifierVersion`; browser-verified `eval.html`: hero tag `Manifest melee-eval-v2-2026-12-30 · 53ae9cb7`, run pills include manifest, Download EvalLog produces `melee-eval-<id>.evallog.json` (`version=2`, `status=success`, 3 samples) with zero console/page errors. Full gates green; no Windows binary rebuilt.

## [2.13.0] — 2026-12-30

### Added — axe-core-catalog objective accessibility scoring for Web Coding

- **Server-side audit engine (`engine/web_a11y.py`):** ships a 105-rule axe-core 4.14.1 catalog (`axe_rules.json`, MPL-2.0 metadata adapted, NOTICE updated). The default `melee-static-axe` engine executes **60 static rules** across text alternatives, names/labels, landmarks, headings, lists, tables, ARIA validity, focus/interactive structure and more; the 45 layout/dynamic rules (e.g. `color-contrast`, `target-size`) are reported as `incomplete` with `reason=static-runtime-cannot-verify` instead of being silently ignored. Impact weights follow Lighthouse (critical 10 / serious 7 / moderate 3 / minor 1) for the standalone 0–100 `score`.
- **Optional real axe-core browser mode:** vendored `vendor/axe-core/axe.min.js` + LICENSE + LICENSE-3RD-PARTY.txt (MPL-2.0); `MELEE_A11Y_BROWSER=1` runs submitted HTML offline through Playwright + vendored axe-core (all network requests aborted, JS allowed, no navigation) and returns `mode=browser`, `engine=axe-core-browser`. Any missing runtime/browser/timeout degrades explicitly to static with `reason=browser-runtime-unavailable` and `degraded=true`.
- **Scoring + API details:** new `evaluate_submission()` returns the four scores, heuristic baseline, compact `accessibilityAudit` (engine, mode, degraded reason, score, penalty, violationIds, violationsByImpact, violations with id/impact/help/count, passes, incompleteCount, inapplicable) and grade. Accessibility = legacy 0–10 heuristic minus rule-level penalties (critical 2.4 / serious 1.4 / moderate 0.7 / minor 0.3); `score_submission()` keeps its `dict[str,int]` contract. `WebCoding.apply` stores `accessibilityAudit` on submissions and exposes `accessibilityMode` / `accessibilityViolations` in the `web.submit` effect payload.
- **Verifiers + UI:** `_verify_web_html` and `_verify_web_html_spec` add an `accessibility_audit` check and include mode/engine in their detail; hard structure gates still zero the score. Web Coding cards and inspect modal show `A11y {mode} · {count} violations` plus rule IDs (zh/en i18n keys added).
- **Tests / verification:** new `services/match/tests/test_web_a11y.py` (8 tests: catalog/static coverage 60 vs 45, 37 rule fixtures incl. all four impact levels, monotonic/rule-flat penalties, `evaluate_submission` details, `WebCoding.apply`, verifier check, explicit fallback, real axe browser cross-check on Playwright/Chromium hosts). Browser-verified `webcoding.html`: cards show `可访问性审计 static · 1 项违规`, modal shows `heading-order`, zero console/page errors. Built-in scripted HTML scores 37/40 (static: `heading-order`); evaluation `SAMPLE_HTML` stays 37/40 with zero static violations; real axe browser cross-check flags `heading-order` on scripted HTML and `color-contrast` on SAMPLE_HTML (deferred in static mode). Full gates green; no Windows binary rebuilt.

## [2.12.0] — 2026-12-30

### Added — Theatre.js-style stage sequences, SMAA anti-aliasing and sequence-driven VFX/lighting

- **Declarative stage director (`arena3d-sequence.js`):** a zero-dependency keyframe engine inspired by Theatre.js — easing library, scalar/vector track sampling, additive track summing and cue crossing. Three presets ship: `intro` (wide FOV/stage lights come up over 1.6 s), `winner` (3.2 s exposure + light + VFX swell with a −1.8° FOV push-in and a gold stage burst cue at 0.06 s) and `capture` (0.9 s light/VFX lift on every capture/special cue).
- **One runtime for all stage channels:** `arena3d.js` plays `intro` after loading, `winner` alongside end-of-match celebration and `capture` on grid captures and special-scene cues; `applyStageState()` combines sequence tracks with the decaying impact pulse to drive camera FOV, tone-mapping exposure, key-light intensity and `arenaShell.setVfxIntensity()`. `reducedMotion` skips all sequences; `__arena3dDebug.sequence` exposes active/played/tracks and `data-sequence` mirrors active IDs.
- **SMAA via official Three r187 addon:** vendored `SMAAPass.js` + `SMAAShader.js` (MIT, NOTICE updated) and enabled it on the `medium` tier where MSAA is off; high/ultra keep MSAA 2x/4x and low stays direct. `data-smaa` / `__arena3dDebug.quality.smaa` expose the state. Evaluated pmndrs/postprocessing 6.39.6 (zlib, 635 KB raw / ~158 KB gzip build) and adopted its effect-chain idea with the lighter official SMAA pass plus the existing Bloom/cinematic grade.
- **VFX intensity channel:** `arena3d-vfx.js` gains `setIntensity(0.1–2.2)` used by sequence tracks for beams, embers and arch sparks; low tier keeps a no-op API.
- **Tests / verification:** new `services/match/tests/test_arena_stage_sequence.py` (5 tests) and `apps/web/test/arena3d-sequence.test.mjs` (4 tests); browser-verified medium/high/ultra on Coup end-state: `intro`+`winner` active, tracks reaching fovOffset −1.54 / exposure +0.143 / light +0.50 / vfx +0.59 at 1 s, SMAA on only medium, zero console/page errors. Full gates green; no Windows binary rebuilt.

## [2.11.0] — 2026-12-30

### Added — Special-scene physics cues, camera impact and closer Web Coding / poker framing

- **Non-board key-event physics:** new pure module `arena3d-cues.js` snapshots and diffs public game state for five dedicated scenes and turns real moments into cannon-es bursts: Coup elimination/reveal, Secret Mafia night kill/day vote-out, Battleship hit/sunk, Liar's Dice lost die, and Codenames reveal/assassin. `arena3d.js` resolves seat/local target coordinates and calls the extended `rigidEffects.burst(x, z, color, count, options)` (per-cue `scale / spread / up / ttl`) so the effects are no longer limited to grid captures.
- **Camera impact:** elimination/sink/assassin cues trigger `triggerImpact(strength)` — a short FOV punch plus exposure pulse that decays exponentially and restores the base FOV/exposure; `reducedMotion` silences it and `__arena3dDebug.physics.impact` / `data-impact` expose the pulse. Cues also set `data-physics="burst"` for automated checks.
- **Closer framing:** Web Coding Arena gets a smaller stage radius (6.6), 2-player desks scale up 16% (3-player 1.02, 4-player 0.92) and a dedicated closer broadcast preset; Texas Hold'em gets its own closer preset so cards, chips and stack labels are easier to read.
- **Reference study (Phase 0):** cloned and reviewed 15 open-source references (`_references/`, not committed) into `docs/zh-CN/REFERENCE-NOTES.md` and `docs/zh-CN/REFERENCE-UPGRADE-PLAN.md`; this version adopts the Theatre.js event→sequence cue idea as a zero-dependency pure module and extends cannon-es.
- **Tests / verification:** new `services/match/tests/test_arena_special_physics.py` (5 tests) and `apps/web/test/arena3d-cues.test.mjs` (7 tests); browser-verified special bursts in Coup (seq 97, impact 0.32), Codenames (seq 19), Secret Mafia (seq 34, impact 0.78), Liar's Dice (seq 17, impact 0.56) and Battleship (seq 26, impact 0.44) with zero page errors; camera screenshots rechecked for webcoding/poker. Full gates green; no Windows binary rebuilt.

## [2.10.0] — 2026-12-29

### Added — Real cannon-es rigid-body physics + richer studio VFX (beams, embers, arch sparks, cinematic grade)

- **cannon-es physics engine:** vendored `cannon-es` 0.20.0 (MIT) with its LICENSE and NOTICE entry. A new `arena3d-rigid.js` runs a real `CANNON.World` (gravity 11.5, fixed 1/60 steps, plane collider at table height, instanced foil meshes) with pooled rigid bodies: end-of-match victory confetti (76/44/18 foil pieces on ultra/high/medium) and capture shards when live grid games lose 1–3 pieces in one step. Bodies bounce, tumble and settle under gravity; `reducedMotion` disables emission; `low` never imports the module or downloads cannon-es.
- **More visual effects:** new `arena3d-vfx.js` adds volumetric light shafts (3 ultra / 2 high / 1 medium), floating gold/cyan ember point clouds (180/90/42), and flowing sparks along the portal arch (36/24/0), all token-coloured and quality-scaled with an empty low-tier fallback. `arena3d-arena.js` drives `vfx.update(now)` and disposes it with the shell.
- **Cinematic grade pass:** a `ShaderPass` (`GRADE_SHADER`) after Bloom adds quality-scaled vignette, film grain and ultra-only edge chromatic aberration before OutputPass; low stays direct. New profile fields `vignette` / `grain` / `chroma` and debug getters `__arena3dDebug.rigid` + `viewState` expose physics readiness/active bodies and match status.
- **Tests / verification:** new `services/match/tests/test_arena_physics_vfx.py` (6 tests) locks the cannon-es vendor/license, rigid module API, dynamic-import-only-above-low wiring, VFX integration, grade pass uniforms, and low-floor guarantees; `arena3d-quality.test.mjs` asserts the new grade fields. Browser-verified live chess capture burst (medium active 32) and ended-match confetti (high active 44) with zero errors. Full gates green; no Windows binary rebuilt.

## [2.9.0] — 2026-12-29

### Added — Five-tier GPU-aware rendering: Ultra ceiling, Low floor, GPU classification and auto dynamic resolution

- **Five quality tiers (`auto / low / medium / high / ultra`):** `arena3d-quality.js` now models the full ladder. `low` is the absolute floor (1x pixel ratio, no shadows, no PBR textures, no Bloom/MSAA/skyline, direct render, no texture pack or GLTFLoader/model download); `medium` is 1–1.5x; `high` is 2–3x with 2048 soft shadows, 8x anisotropy, 2x MSAA and full PBR; `ultra` pushes to 2.5–4x supersampling, 4096 soft shadows, 16x anisotropy, 4x MSAA, stronger Bloom (0.30/0.48/1.00), 420 dust particles and exposure 1.08.
- **GPU capability detection:** probes `WEBGL_debug_renderer_info` (unmasked renderer/vendor), `MAX_TEXTURE_SIZE`, `MAX_SAMPLES`, `EXT_texture_filter_anisotropic`, `navigator.deviceMemory` / `hardwareConcurrency`, pointer type, Save-Data and WebGPU availability. `classifyGpu` separates `software` (SwiftShader/llvmpipe → low), `integrated` (medium), `discrete` / `apple` (8 cores + 8 GB + 8K textures → ultra) and unknown (high); the detected class and caps are shown in `__arena3dDebug.quality.gpu` and `data-gpu-class`.
- **Auto dynamic resolution:** in `auto` mode a smoothed frame-time governor steps the pixel ratio down when the average exceeds 18/21 ms and recovers under 14.5/12 ms, clamped to each tier's `[minPixelRatio, pixelRatio]`; it runs at every auto-resolved tier including low. Manual tiers stay fixed so choosing Ultra always renders at maximum quality.
- **Real Ultra pipeline:** custom `WebGLRenderTarget({ type: HalfFloatType, samples })` feeds EffectComposer for 2x/4x MSAA on high/ultra; Bloom strength/radius/threshold and tone-mapping exposure now follow the tier; arena texture anisotropy follows the tier via `setArenaTextureAnisotropy`; low disposes composer/Bloom passes entirely; skyline dynamically imports GLTFLoader only above low and `loadArenaTexturesForCurrentQuality` lazily loads the 22-texture pack only above low (low switches to high later load on demand).
- **Tests / docs:** `arena3d-quality.test.mjs` expanded to cover GPU classification, ultra caps, environment mapping and dynamic-resolution steps; new `services/match/tests/test_arena_performance.py` locks the page wiring, low-tier resource skipping, MSAA/composer/Bloom/anisotropy and i18n labels. Full gates green; no Windows binary rebuilt.

## [2.8.0] — 2026-12-29

### Added — Open-source 3D ecosystem: GLTFLoader + CC0 Kenney city/nature models reused from 现代富翁 · 环游四十格

- **Official GLTFLoader:** vendored Three.js r187 `GLTFLoader.js` with its required `BufferGeometryUtils.js` and `SkeletonUtils.js` (MIT) under `apps/web/vendor/three/addons/`, added the shared `three/addons/` import map to `index.html` and `watch.html` (the arena page already had it), and loaded real glTF assets instead of only procedural geometry.
- **CC0 model reuse from an own open-source project:** copied nine Kenney GLBs (7 City Kit Commercial buildings + 2 Nature Kit trees) and their shared `Textures/colormap.png` + `License.txt` from the local open-source game《现代富翁 · 环游四十格》/《行商记》 into `apps/web/assets/arena/models/` (CC0 1.0; no new restrictions). A new `arena3d-skyline.js` builds a compact miniature skyline behind the studio arch: building heights normalized by bounding box, dark blue/cyan facade tints via `--a3-skyline-*` tokens, soft emissive window maps, tree accents, low-quality bypass and async load with no first-frame blocking.
- **Arena + home/watch stages:** the full Melee Studio arena adds 11 buildings + 6 trees around the rear rim; the home hero and watch 3D pane reuse a compact 5-building + 2-tree skyline inside the mini stage (`compact: true`). In reduced-motion mode the mini stage schedules one `renderOnce()` when the async models resolve; `skyline.dispose()` releases cloned geometries/materials/textures on teardown.
- **Tests / docs:** new `services/match/tests/test_arena_skyline.py` checks the 9 GLB files + colormap + CC0 licenses, the vendored GLTFLoader dependency chain, token-only colors, low-quality fallback, import maps and skyline disposal in both stages. Full gates green; no Windows binary rebuilt.

## [2.7.0] — 2026-12-29

### Changed — Melee Studio 3D stage overhaul: rebuilt arena, real chess pieces, post-processing and new home stage

- **Arena shell rebuilt:** replaced the oversized overhead halo and cyan fog with a low obsidian broadcast dais, a compact PBR table, 24-segment brass/glass rim, etched tick marks, floor light tracks and a rear brass/cyan portal arch. The CSS radial studio backdrop stays in charge; the panoramic sky is now used only for PMREM reflections so the stage reads dark and controlled.
- **Chess pieces are real 3D objects:** international chess and chess-openings now render Staunton-style lathed/extruded pieces (pawn, rook, extruded knight, bishop, queen/king crowns and cross) in ivory and obsidian PBR with metal accents, sitting on a wood-framed, brass-trimmed board instead of a cylinder + sprite glyph.
- **Player pods and HUD:** pods are now compact light-obsidian pedestals with a brass collar, felt insert, glass nameplate, team ring and 3D core orb; the HUD shows `Thinking` / `Winner` instead of repeating `IN SEAT`, and pods scale cleanly for 2–6 seats.
- **Three.js post-processing:** vendored the official r187 `EffectComposer`, `RenderPass`, `UnrealBloomPass` and `OutputPass` (MIT) and enabled restrained bloom on medium/high quality; low quality stays on the direct render path. `renderer.info.autoReset` is disabled and reset per frame so `__arena3dDebug.stats` reports the whole frame instead of the final fullscreen pass.
- **Camera framing:** grid board presets fit the new compact table; dedicated-scene presets keep their original `max(5, size×0.8)` radius but use the new higher broadcast angle, and the 35-game demo library is back in frame (Coup, Codenames, Tak, Battleship, Twenty Questions, Tic-tac-toe, Santorini, Chess checked on desktop, top/side presets and 390×844 mobile).
- **Home / watch mini stage rebuilt:** low dais + compact wood/felt table + rear arch + PBR floor/wood/brass/felt maps, team core orbs on plinths, reduced clutter (cards/chips removed), and the marker/HUD overlap fixed.
- **Tests:** `test_halo_textures.py` updated for the studio backdrop (`scene.background = null`, PMREM environment) and now also asserts the composer/bloom/output wiring. Full gates green; no Windows binary rebuilt.

## [2.6.3] — 2026-12-29

### Fixed — Deep audit: HTTP language weights, idempotency race, login redirects and stream lifecycle

- **Accept-Language weights:** `language.parse_accept_language` now parses `q` values, ignores `q=0`, and picks the highest weighted supported language (ties keep header order) instead of trusting header order. Malformed/out-of-range weights are ignored.
- **Idempotency concurrency:** `idempotency.begin` wraps its cleanup + lookup + placeholder insert in `BEGIN IMMEDIATE`, so two concurrent first requests with the same key serialize and return the documented 409 `IdempotencyInFlight` instead of raising a SQLite primary-key error.
- **Login open-redirect hardening:** `apps/web/src/auth.js` `safeNext` validates the target with `URL` against a fixed origin, rejecting protocol-relative paths, backslashes, control characters, non-http(s) schemes and `login.html`; a value like `/\evil.example` can no longer escape the site after login.
- **SSE / stream lifecycle:** `sse.js` now guards against duplicate reconnect timers from repeated error events and cancels pending timers on close; `main.js` and `webcoding.js` discard late-resolving stream handles after a quick match switch so two matches' events cannot mix; `overlay.js` deduplicates by seq and clears the error flag after reconnect.
- **Frontend polish & cleanup:** `pageUrl` carries `api`/`token`/`lang` across watch/arena3d/webcoding quick navigation; `shareLink` keeps the API/share origin for event deep links; `eval.js` board refresh preserves the selected sort; Web Coding attach keeps query params; touch swipe state resets on ignored targets; removed unused `cursor` in `roster.py` and duplicate local `sqlite3` imports in `rehydrate.py`/`control.py`.
- **Tests:** new `services/match/tests/test_deep_audit_263.py` (q-value matrix, idempotency in-flight/conflict/replay/abort, concurrent begin serialization) and `apps/web/test/auth.test.mjs` (safeNext matrix). Full gates green; no Windows binary rebuilt.

## [2.6.2] — 2026-12-29

### Fixed — Atomic media writes, accurate media GC, robust JSON extraction

- **Atomic media outputs:** `storage.atomic_write_bytes` now uses a unique `tempfile.mkstemp` sibling + `os.replace`; share cards (`card.py`), clip renders (`render.py`) and `LocalStorage.write_bytes` all use it. ffmpeg renders to a unique sibling temp with the original extension (so format probing still works), then atomically replaces the destination; failures clean the temp and never publish a partial mp4.
- **Media GC false positive:** `gc_media` previously treated any filename containing `"tmp"` as a stray temp, so a match whose ID contained `tmp` could have its clips/cards deleted. It now checks the real `.tmp-`/`.tmp` conventions only.
- **Evaluation JSON parsing:** `_scan_json` now decodes every embedded JSON candidate and returns the most substantial value, instead of the first `[`/`{` (e.g. `Step [1]: {"answer": 42}` previously parsed as `[1]`).
- **Tests:** new `test_deep_audit_262.py` (4 tests) covers atomic replacement/cleanup, GC with a `tmp`-containing match ID, failed render cleanup, and JSON extraction preference. Full gates green; no Windows binary rebuilt.

## [2.6.1] — 2026-12-28

### Fixed — Deep-audit follow-up: preview isolation, generated HTML, outbound redirects

- **Web Coding preview isolation:** preview responses now send `Content-Security-Policy: sandbox allow-scripts`, so opening a model-authored page directly in a new tab (`Open in new tab`) cannot run it on the app origin; `wcOpen` also carries `rel="noopener noreferrer"`. Generated scripted demo pages escape player IDs in the title/footer, truncate the raw brief before escaping, remove a dead palette ternary, and guard `localStorage` so adding notes works inside sandboxed previews (where storage access throws).
- **Safe frontend storage:** new `apps/web/src/storage.js` (`readStored` / `writeStored`) makes localStorage access fail soft in privacy modes, sandboxed frames and missing-storage environments; watch, 3D arena, overlay and Web Coding pages use it.
- **Outbound redirect hardening:** `outbound.open_no_redirect` rejects 3xx responses; webhooks, CLI requests, MCP server requests and doctor probes use it, so an SSRF-approved endpoint cannot redirect to cloud metadata or leak bearer tokens. MCP and CLI percent-encode match/season IDs and query values; CLI default export filenames sanitize path separators.
- **Cleanup & deduplication:** added `db.open_schema` and reused it in `lineups`, `stages`, `venues`; consolidated duplicate idempotency imports in `routes/matches.py`; removed dead `_b64e`, `_Ask`, `ASPECTS`, `WORDS`, `SHOT_WIDE`.
- **Tests:** new `test_deep_audit_261.py` (5 tests) and `apps/web/test/storage.test.mjs` (2 tests); Web Coding preview test asserts the sandbox CSP. Full gates green. No Windows binary was rebuilt.

## [2.6.0] — 2026-12-28

### Changed — Repository-wide quality audit, shared primitives and modern dependencies

- **Mature libraries replace hand-rolled code:** bounded retries in live agents and the evaluation client now use `tenacity`; SSE parsing uses `httpx-sse`; HTML title extraction and DOM scoring use BeautifulSoup; display-width folding uses `wcwidth`; passwords use Argon2id (`argon2-cffi`) with one-time verification and automatic upgrade for legacy v2.5.0 `scrypt` hashes on successful login. All new packages are pinned in `requirements.txt` and recorded in `NOTICE`.
- **Shared internals / less duplication:** new `model_wire.py` unifies OpenAI/Anthropic/Gemini request/response decoding and fixes Gemini `thought` fragments leaking into final text; new `engine/seat_game.py` centralises seat lookup, forfeit and terminal-state handling for six seat-based engines; new `evaluation/models.py` breaks the `catalog ↔ tasks_v2` import cycle; `_FlagEnv` shares flag evaluation in crypto challenge environments; `archive.find_by_source` is the single source-id lookup used by the live bridge and import paths; `routes/auth_routes.py` now owns `GET /me`; dead helpers and the unused cloud-storage stub were removed (`storage.py` is documented local/shared-volume atomic media only).
- **Frontend & tooling:** `npm run check` now syntax-checks every `.js` under `apps/web/src` recursively; docs and comments updated for 2.6.0.
- **Tests & docs:** new `test_audit_v260.py` (7 tests) covers legacy hash upgrade, all three wire protocols, DOM title parsing, `wcwidth` combining marks, `find_by_source` delegates and shared forfeit behavior. Architecture docs (EN/ZH), project baseline, roadmap, status and changelogs updated. Full gates green. No Windows binary was rebuilt; the installer remains unsigned.

## [2.5.0] — 2026-12-28

### Added — Local accounts: register / sign in, guests read-only

- **New `MELEE_AUTH=account` mode:** local accounts with username, email and password. Email verification is intentionally not required in this release: a valid-format, unique email is enough to register. Passwords are stored as per-user salted `scrypt` hashes; sessions are random 256-bit tokens whose SHA-256 digests are stored in SQLite and delivered in an `HttpOnly`, `SameSite=Lax` cookie (`MELEE_COOKIE_SECURE=on` for HTTPS deployments, 30-day default lifetime).
- **Auth API:** `POST /auth/register` (201, auto sign-in), `POST /auth/login` (username or email, case-insensitive), `POST /auth/logout`; `GET /me` now reports `auth`, `authenticated` and (for the signed-in user) `email`. Login/register are rate-limited (12/min) and account-mode writes reject cross-origin `Origin` headers.
- **Guest read-only permission model:** a new `anonymous` role has only `read`, so visitors can browse the home library, watch/replay matches and 3D arenas, read seasons, recaps, Web Coding previews and the eval board without signing in. Write and operator endpoints (`POST /matches`, seasons, eval BYOK, coaching, rendering, director, jobs/scheduler/webhooks, diagnostics, ops) return `401 请先登录`. Every registered account gets the `user` role with the full set of in-site permissions.
- **Web UI:** new `login.html` (sign-in / create-account tabs, bilingual and mobile-friendly), a topbar account menu (sign in / username + sign out), disabled permission-gated controls with a `登录后使用` tooltip for guests, automatic redirect to `login.html?next=…` on expired sessions, and operator pages redirecting guests to sign in. Token and off modes keep their previous UI.
- **Tests:** new `test_accounts.py` (7 tests) covers password hashing, duplicate/validation guards, session/revocation/expiry, guest read vs write denial, registration/login/logout cookie flow, CSRF origin checks, static API token compatibility and frontend contracts; `login.html` joins the accessibility page list. Existing 2.4.0 tests stay green.

## [2.4.0] — 2026-12-28

### Added — Repeat-run statistics, uncertainty bands and a mean-score ranking

- **Repeat runs in the eval studio:** the run planner now accepts 1, 2 or 3 repeats (default 1). Repeated runs use consecutive seeds on the same tracks (explicit seeds are validated against the 32-bit bound; an unset seed gets a random base), queue sequentially, and the studio shows the last run with a batch notice; the public board refreshes when the batch finishes. The plan hint and a bilingual helper explain that repeats sample both model and task-seed variance.
- **Leaderboard statistics (backend):** for every public completed `eval-v2` run, each per-track entry now aggregates all attempts: `attempts`, `bestScore` (still the headline `score`), `meanScore`, sample `stddev` (null when only one attempt), two-sided 95% Student-t interval `[ci95Low, ci95High]` (t critical values for df 1–30, normal 1.96 above, clipped to 0–100), and task-level `passRate`. Entry-level fields add `meanOverallScore`, `avgTrackStddev`, `repeatedTracks` and `totalAttempts`; `runs` now counts every distinct public completed run contributing to the model. A sixth sort mode, `mean`, ranks by per-track mean scores (`overall` still ranks by best scores); unknown values remain HTTP 400.
- **Evaluating stability on the board (frontend):** a `均值分（重复运行）` / "Mean score (repeat-aware)" sort option; entries show a `重复 N 赛道` badge and a `均值` line; capability bars draw the 95% interval band and a mean marker when a track has repeated attempts (tooltips carry best / mean / σ / 95% CI / pass rate / attempts) plus a stability summary line and mean-overall tag; the comparison table grows to 16 metric rows adding mean overall, repeated tracks and score volatility (σ, lower is better); all new strings are bilingual and mobile layouts at 320/390 px fit without horizontal overflow.
- **Verification:** eval tests expanded to 20 (new `test_leaderboard_repeat_stats_confidence_interval_and_mean_sort` checks attempt aggregation, private-run exclusion, sample σ, t-interval, pass rate, `runs`, per-track context values and the overall-vs-mean ranking flip); a local fake-provider Playwright flow queued 2 runs with seeds 777/778, verified the seed-overflow guard, completion of both runs, repeat badges, mean markers and `sort=mean`; all 35 `arena3d` scenes were re-audited at medium quality (35/35 rendered, zero page/console errors), and watch coach/share/theater plus the eval BYOK studio flow were re-checked.
- No Windows binary was rebuilt; the installer remains unsigned until a certificate is issued.

## [2.3.0] — 2026-12-28

### Added — Eval board investigation tools, 3D sky/PBR materials and physical feedback

- **Eval board exploration:** a third **Tracks & tasks** tab lists all 8 track guides and the 31 public task prompts (category, response format, single/multi-turn tool requirement, points). The leaderboard adds model/provider/model-ID search, server-side sorting (`overall`, `coverage`, `cost`, `latency`, `name`; `GET /eval/leaderboard?sort=` validates and rejects unknown values with 400), copyable deep links (`track`, `sort`, `model`), and a comparison rail for up to 3 models with a multi-series Canvas radar and a metric-by-metric table (overall score, coverage, lowest cost, fastest task, track wins, all 8 tracks; each row's best cell is highlighted, with a mobile horizontal-swipe hint).
- **3D arena sky and PBR materials:** ten generated maps added under `apps/web/assets/arena/` — a 2:1 2048×1024 sky panorama plus 1024² colour/normal/roughness sets for emerald felt, walnut wood and ivory marble (22 maps, ~2.68 MB total). Medium/high quality renders the equirectangular sky as a blurred background with PMREM environment reflections and slow rotation; low quality or `?textures=off` keeps the procedural fallback. Platform tables, chess boards, Codenames grid, Coup table ring and pod cushions use the new materials, as do the home and watch mini-stages.
- **Table physical feedback:** new pure module `arena3d-physics.js` (spring, drop bounce, shockwave) with Node tests. Pieces and tokens drop-bounce onto the table, moves and camera presets use under-damped springs, landings emit cyan ripple rings (gold for dedicated-table state updates), and physics is sub-stepped (≤ 33 ms) so low-FPS software WebGL still settles in real time; `window.__arena3dDebug.physics` exposes `bouncers`, `shockwaves`, `cameraSpring` and `backdrop`.
- **UX fixes:** Web Coding focus layout no longer goes blank when submissions already exist or when the focused card's button is toggled (it always chooses a valid player, and toggling a focused card returns to the grid); the director page consumes the new `status: live | ended` field from `GET /director/{id}`, disables camera cuts on ended matches and shows a localized read-only notice instead of a 400 console error; the Embed SDK queues control messages until `ready` and replays them without the old double-shift bug, and the watch player gains non-toggle `play()` / `pausePlayback()` while `setLang` updates `<html lang>`.
- **Tests & verification:** evaluation tests expanded to 19 (sort-mode ordering and invalid-sort API tests), halo texture contract updated to 22 maps with sky/PMREM/felt/wood/marble/physics static assertions, new `arena3d-physics.test.mjs` (4 tests) and `player.test.mjs` (2 tests). Playwright checks cover the eval board on desktop and 320–390 px mobile, comparison radar/table, search/sort/share/tasks, high/low 3D quality, physics settle, and a full-site interaction audit (home filters/empty state, watch 3D pane/replay, season modal, director live cut and ended lock, admin, venues, Web Coding focus/modal, embed demo).
- No Windows binary was rebuilt; the installer remains unsigned until a certificate is issued.

## [2.2.1] — 2026-12-28

### Fixed — `eval-v2` leaderboard & studio polish

- **The 8th track is visible everywhere:** `TRACK_ORDER`, score strips (now `grid-auto-flow: column`), capability bars, Canvas radar and EN/ZH short labels all include `code` / Code Reasoning; removed the stale seven-track copy and literal `eval.trackShort.code` keys.
- **Run and state UX:** boot now loads the full detail of the latest completed run instead of showing a summary shell; polling skips DOM rebuilds when the snapshot signature is unchanged so open result panels and keyboard focus survive; failed `selectRun` calls restore the previous selection; seed validation caps at 2147483647; failed task rows show an explicit skipped state rather than "waiting"; the radar redraws after returning from a hidden tab; the role hint moved outside `tablist` and localized ARIA labels were added.
- **Role and ownership clarity:** run detail/list/create/publish responses carry `owned`; admins viewing someone else's private run no longer see a publish action that would fail; director/coach writers get a writer hint instead of a read-only warning; viewer controls (model form, tracks, seed, submit checkbox) are disabled on desktop and mobile, and the mobile viewer hint is visible.
- **Legacy suite safety:** `POST /eval/runs/{id}/publish` rejects runs from a non-current suite (`eval-v1`) with a clear 400 error; the studio labels old-suite runs and hides their publish button.
- **Scoring hardening:** `web_html_spec` returns 0 whenever mandatory structural gates or forbidden patterns fail (a gate-failing page can no longer keep a high partial score) and checks the complete declared forbidden set (`alert/confirm/prompt`, `fetch`, XHR, WebSocket, external images/iframes/audio/video, CSS `url(http…)`); `json_close` counts extra keys and nested list leaves correctly so partial credit stays within 0–1 and extra keys cannot still earn full marks.
- **Environment and runner hardening:** `ConfigIncidentEnv` compares staging and prod as parsed JSON, rejects undefined extra prod fields and reports fixed vs unchanged checks explicitly; the WebChain root page no longer prints the header chain hint; the runner catches unexpected per-task and environment-evaluate exceptions so an eval run still finishes with explicit task errors.
- **Tests:** `test_evaluation.py` / `test_evaluation_edges.py` expanded to 18 tests covering all fixes above; manually verified desktop/mobile, EN/ZH, viewer/admin roles and a full BYOK → quick-8 run → publish UI flow against a local OpenAI-compatible fake provider.
- No Windows binary was rebuilt; the installer remains unsigned.

## [2.2.0] — 2026-12-28

### Added — Hard suite `eval-v2` + multi-turn tool runtime

- **8 deterministic tracks, 31 hard tasks (`eval-v2`, quick 8 = one representative task per track):** inspired by 2026 frontier benchmarks (HLE, FrontierMath, Terminal-Bench, SWE-bench Pro, Cybench/CTF, tau-bench, OSWorld/WebArena), all tasks are harder than `eval-v1` and remain deterministic with no LLM judge.
  - **cyber (5):** three multi-turn tool environments — RSA shared-prime recovery with `math.gcd/modinv/modpow` + `code.int_to_text`, a 5-step web auth-chain HTTP simulator (`/` → `robots.txt` → `backup/config.json` → `/api/v2/profile` with `X-Debug` → `/api/v2/notes/{id}` with `X-Debug` + `X-User: admin`), and two-time-pad OTP reuse — plus a custom stack-VM reverse-engineering trace and a multi-timezone Base64 forensic timeline with decoys and duplicate events.
  - **code (4, new track):** exact-output reasoning over CPython 3.12 closure/generator/mutable-class-attribute semantics, Node 20 event-loop microtask ordering, a buggy LIS trace (`integer`), and `lru_cache` type-key trap (CPython 3.12 fasttype behaviour).
  - **web (3):** richer single-file apps (offline Kanban with undo/dialog/drag, budget dashboard with native Canvas/SVG and CSV paste, accessible weekly planner). New `web_html_spec` verifier: four `score_submission` dimensions **plus** mandatory structural regex gates (landmarks, localStorage, aria-live, addEventListener, @media, task-specific elements), forbidden external-resource patterns, pass ≥ 32/40 (planner ≥ 34/40) and every dimension ≥ 7; score is total/40.
  - **sql (4):** next-month retention with full-vs-partial refund rules, FIFO stockout with same-timestamp receipt-before-order tie rules (window functions), per-category full-refund median days/amounts (multiple refund rows), and regional top-2 net revenue with returns and minimum sold-units filter; one read-only SQLite query compared to trusted rows.
  - **data (4):** dirty funnel (event-id dedupe, bot/QA filtering, UTC+8 window), multi-currency October-2026 revenue with half-up FX and refund cutoff, ticket SLA cleaning (duplicate keep earliest, missing response counts as breach, median), A/B contamination + 7-day conversion window + lift; `json_close` with numeric tolerance and per-field partial credit.
  - **agent (3, interactive state machines):** 90-minute calendar scheduling across four attendees with work-hours/lunch/Friday/Chen-15:00 constraints and earliest-legal-slot selection + notification email (verified on created event and sent email), production payments-worker config incident remediation (must read deploy manifest/runbook, fix only prod fields, leave staging untouched, explain root cause), and a read-only SQL audit whose 5 exact metrics must be written to `reports/audit.json`.
  - **math (4):** absorbing Markov chain hit probability (`fraction` exact linear system), constrained ternary string DP (`integer`, n=24, exact nine 2s, no 012/210), gcd(i², K) sum for i≤20000, and an optimal stopping urn game solved by exact rational DP (`fraction`).
  - **office (4):** multi-currency budget caps + shared-pool priority allocation, bank/ledger reconciliation with duplicate detection and ±2-day matching, Chinese contract extraction (uppercase amounts → cents, dates, notice days, governing law), and sales pivot with returns/dedupe/half-up rounding.
- **Multi-turn runner (`mode="interactive"`, `max_turns` 8–16):** model emits one JSON tool object per turn; deterministic environments in `services/match/evaluation/environments.py` return observations as user messages and mutate in-memory state only; `final` ends the task and verification inspects final state. No model-authored code, network or real filesystem access. Tokens/latency/cost sum across turns; max-turn exhaustion produces an explicit failed verification.
- **New deterministic verifiers:** `text_exact`, `integer`, `fraction`, `json_close`, `web_html_spec` (plus existing `flag`, `sql`, etc.); `sandbox.run_readonly_sql_table` returns columns + rows for the SQL audit agent tool.
- **Suite-isolated leaderboard:** public leaderboard filters runs by `suite_version = eval-v2` and returns `suiteVersion`; overall score averages all 8 tracks (untested = 0). Old `eval-v1` runs never mix in (still queryable explicitly by suite version in store). Quick profile = 1 task per track (8 tasks); UI/i18n copy updated to 8 tracks and 8-task quick count.

### Changed

- `services/match/evaluation/catalog.py` now describes 8 tracks and `eval-v2`; `tasks_v2.py` builds all 31 tasks deterministically per seed; dynamic flags/RSA/OTP/calendar busy times vary with seed.
- `routes/eval.py` reports `quickTasks=8` and `quickCount=1` per track.
- `services/match/tests/test_evaluation.py` and `test_evaluation_edges.py` rewritten/expanded for the hard suite: 17 test functions covering catalogue/selection, every verifier good/bad, all six interactive environments with golden scripts and cheat/error paths, multi-turn runner recovery/max-turn/token summing, API end-to-end with scripted interactive models, suite-isolated leaderboard and frontend static contract.
- No Windows binary was rebuilt; the installer remains unsigned until a certificate is issued.

## [2.1.0] — 2026-12-27

### Added — Multi-track model evaluation board + BYOK studio

- **Seven deterministic tracks, 24 tasks (`eval-v1`, quick suite 14):** Cybersecurity CTF (6 offline read-only tasks: Caesar, single-byte XOR, split-Base64 web source, JS reverse, hex forensics, reversed Base64 — flags derived per run seed), Web Coding (3 HTML briefs scored by `score_submission` on design/interaction/accessibility/brief fit, fractional credit, pass ≥ 24/40), SQL Analytics (3 single-query tasks), Data Analysis (3 CSV/JSON numeric tasks), Agent Tool Use (3 tool+arguments JSON tasks), Math & Logic (3 exact/numeric tasks), Office Documents (3 CSV budget, spreadsheet formula, action-item extraction tasks). No LLM judge.
- **Read-only SQL sandbox:** fresh in-memory SQLite, `PRAGMA query_only=ON`, deny-by-default authorizer (`SELECT`/`READ`/`FUNCTION`/`RECURSIVE` only), single-statement and row/VM-step caps. CTF artifacts are text-only; no model-authored code or HTML is executed server-side.
- **Encrypted BYOK model registry:** `POST/GET/DELETE /eval/models`, `POST /eval/models/{id}/test` probe. API keys are Fernet-encrypted with `MELEE_SECRET_KEY`, returned only as a short fingerprint, redacted from errors/results, and never placed in queue payloads. Registration and every model call re-run the outbound SSRF policy (metadata IPs always blocked; private endpoints require `MELEE_ALLOW_PRIVATE_ENDPOINTS=1`). OpenAI-compatible, Anthropic and Gemini wire protocols supported.
- **Platform-executed runs & durable queue:** `POST /eval/runs` snapshots public prompts + hidden verifiers server-side, enqueues the new `run-eval` worker job (`MELEE_WORKER_KINDS` default updated), decrypts the key only in the worker, verifies answers deterministically, updates progress after every task (idempotent on job retry), records tokens/cost/latency, and stores 30k-char output excerpts. `GET /eval/runs/{id}` exposes live progress and per-task checks; `POST /eval/runs/{id}/publish` publishes completed runs. `write_eval` permission granted to admin/director/coach, viewer stays read-only; models and private runs are owner-scoped.
- **Public leaderboard:** `GET /eval/leaderboard?track=` aggregates only platform-executed completed public runs; best run per model per track; overall score = mean of best scores across all 7 tracks with untested tracks counted as 0; coverage, attempts, latency and optional cost shown; no owner names or base URLs exposed.
- **Frontend (`eval.html` / `eval.css` / `src/eval.js`):** bright editorial default theme, 4-KPI hero, leaderboard tab with track chips, 7-segment score strips and Canvas capability radar (HiDPI, resize/theme redraw), studio tab with model registration/test, track picker, quick/full plan count, live polling progress, collapsible per-task prompt/output/check panels, publish action and run history; bilingual EN/ZH, keyboard accessible, skip-link, reduced motion, 390px mobile without overflow. Added **Eval** to shared and static navigation; a11y gate now audits 9 pages.
- **Docs & tests:** `docs/EVALUATION.md` / `docs/zh-CN/EVALUATION.md`; `services/match/tests/test_evaluation.py` covers catalog/selection, every verifier good/bad, SQL sandbox denials, protocol wire formats, encrypted-at-rest keys, SSRF rejection, full API flow with a local OpenAI-compatible fake provider, token roles/owner isolation, leaderboard aggregation, and frontend static contracts.

### Changed

- `scripts/check_a11y.py` includes `eval.html` (9 pages).
- Error responses in `apps/web/src/api.js` now flatten FastAPI validation arrays into readable messages.
- No Windows binary was rebuilt; the installer remains unsigned until a certificate is issued.

## [2.0.0] — 2026-12-27

### Added — Roadmap 1.20–2.0 closure

- **1.20 Release trust**: `.github/workflows/windows-release.yml` builds portable zip + installer on `windows-latest`, probes `/health` and `/games`, writes/verifies `SHA256SUMS.txt` and attaches artifacts; `scripts/release_checksums.py`; `docs/RELEASE.md` / zh release handbook with signing and rollback drill. Signing stays pending a trusted certificate — unsigned artifacts are labelled unsigned.
- **1.21 Arena performance & mobile 3D**: explicit one-finger orbit / two-finger dolly-pan touch mapping, `touch-action: none`, 44px coarse-pointer hit targets, `pagehide`/`beforeunload` lifecycle disposal (loop stop, controls, scene geometry/materials, sprite cache, renderer), stage-pack loading and camera filtering.
- **1.22 Replay distribution**: `watch.html?match=…&event=N` deep links (copy-moment button, clamping for out-of-range), `vertical` 1080×1920 H.264 clip template with caption safe area, `embed-sdk.js` v1 (`play`/`pause`/`seek`/`setLang`; `ready`/`event`/`ended`; whitelisted origins; parent/child versioned postMessage), `embed-demo.html`.
- **1.23 Agent preflight & insights**: `GET /matches/{id}/insights` (turns, p50/p95 latency, input/output tokens, cost or `n/a`, forfeits), `GET /matches/{id}/diagnostic` JSON/zip redaction bundle, `melee doctor` env/SSRF/JSON/live probe, `melee diagnose`, `melee report`, `melee verify-report`.
- **1.24 Tournament orchestration**: season `format` `round_robin|knockout|swiss` (8-player knockout → 7 fixtures, byes, 3-round Swiss without rematches), per-season `concurrentLimit` 1–8 with bounded worker pool, priority-ordered due queue and `/scheduler` queue status, versioned lineups (`/lineups` CRUD, immutable match snapshot at `/matches/{id}/lineup`).
- **1.25 Reliability & scale**: shared media root (`MELEE_SHARED_MEDIA_DIR`) storage adapter with atomic writes and optional S3 hook, `melee media-gc` dry-run/apply, `scripts/restore_drill.py`, Prometheus alerts + Grafana dashboard + runbook, `scripts/load_baseline.py` reproducible 8-match/32-SSE baseline.
- **1.26 Cross-engine & accessibility**: CI installs Chromium/Firefox/WebKit with `MELEE_REQUIRE_ALL_BROWSERS=1`, `scripts/visual_regression.py` with committed baselines and deterministic update, `scripts/check_a11y.py`, `scripts/check_web_budget.py`.
- **2.0 Event platform**: role tokens (`admin`/`director`/`coach`/`viewer`) with explicit permission matrix, `/me`, 403 JSON and UI `data-perm` guard; validated stage packs (`/stages`, arena CSS variable hooks, safe fallback); venues/tables overview API + `venues.html`; SHA256 auditable report bundle (`/matches/{id}/report` JSON/HTML) and verifier.

### Added — Web Coding Arena (flagship)

- New native `web-coding` benchmark (2–4 players): one shared prompt from a three-prompt library, each model submits a single self-contained HTML page; deterministic judging on design, interaction, accessibility and brief fit (0–10 each, total /40, S/A/B/C).
- Sandboxed preview endpoint `/matches/{id}/preview/{player}` with dedicated CSP (`default-src 'none'`, inline CSS/JS only, no external network) and `sandbox="allow-scripts"` frames; server never executes submitted markup; event log rehydrates full submissions.
- Spectator surfaces: live 2D watch previews, `arena3d.html` Web Coding studio scene (prompt hologram, per-seat desks, glowing monitors, active/winner rings), and dedicated bright editorial `webcoding.html` with prompt card, side-by-side previews, score meters, category awards, winner confetti, focus modal, 3D studio link and new-round flow.
- 35 registered games (with TextArena) and the benchmark catalogue marks Web Coding Arena live.

### Tests

- Added Web Coding Arena contract tests and a v2 platform suite covering every 1.20–2.0 exit criterion (release, mobile/lifecycle, deep link/embed/vertical, insights/doctor/diagnostics, tournaments/concurrency/lineups, storage/observability/budget, roles/stages/venues/reports).
- No Windows binary was rebuilt locally in this environment; the installer remains unsigned until a certificate is issued.

## [1.19.4] — 2026-12-27

### Added

- **Coup's 3D table is now furnished instead of an empty green felt disc.**
  - Per-seat cards are larger (0.70 × 0.98) and moved closer to table centre (towardX × 2.42), with generated Canvas card backs (navy / gold / cyan lattice + diamond emblem) for hidden cards and per-role patterned faces for revealed roles; labels are larger. Hidden cards still use card backs only — no role information leaks.
  - Central deck enlarged to five stacked card-back cards (0.74 × 1.02) with a golden ring and bigger remaining-count label (7); a three-card discard pile sits beside it. Coins are real larger 3D cylinders (r=0.125) in up to two stacks per seat (up to 5 coins), placed on the felt next to each seat's cards.
  - A nine-card floating holographic card ring (translucent cyan card fill, white geometric linework, gold orbit ring, single InstancedMesh draw call) hovers above the deck, rotating at 0.24 rad/s and bobbing ±0.05 inside the main render loop via collected `specialSpinners` — no extra rAF, and it is released on table rebuild.
  - `test_halo_arena.py` adds a contract for the card backs / role faces / holo ring / spinner wiring and keeps the hidden-information boundary assertion.
- Re-ran a real 4-player Coup live round (seed 33: 33 moves, 211 events, 丙 wins) and re-captured live, challenge/duel, top-down, ended and high-quality winner close-up screenshots on desktop with zero page errors; top-down now shows card backs, revealed role cards, chips, deck and floating holo cards clearly.

### Changed

- Coup ended-scene stats: draw calls 148 → 155, triangles 41,658 → 43,070, GPU texture objects 34 → 42 on high / 29 → 37 on medium; low 153 calls / 42,782 triangles / 29 textures (no HD photo maps applied). HD texture pack unchanged at 1.62 MB.
- No Windows binary was rebuilt; the installer stays unsigned until a code-signing certificate is issued.

## [1.19.3] — 2026-12-27

### Changed

- **Halo Arena material and lighting polish after reviewing a real live Coup broadcast.**
  - Re-baked the 12-map HD pack from 2.07 MB down to 1.62 MB (same map dimensions): the obsidian floor/terrace is now desaturated, darkened and lower-contrast (subtle cool veins, gentler normal map, 0.40–0.52 roughness, lower metalness) so it reads as dark polished stone instead of bright marble with gold glare; the etched glass rail was rebuilt as 24 sparse glass panels aligned with the 24 rail posts (fine top/bottom frame lines + faint frost, overlay opacity 0.24→0.17) instead of a dense vertical-stripe wall.
  - Pod materials tuned toward sculpted obsidian/brass: darker base/upper/cushion, lower team emissive wash, thinner and subtler active/responder/winner halos; monolith slab darkened with lower gradient and etch opacity, and coin/status labels switched to white/gold for legibility; stage-disc/table rims softened and the winner ring pulse calmed.
  - `glassEtch` now repeats 24× around the rail (was 16×) so panel mullions align with the 24 posts; `test_halo_textures.py` updated, asset dimension and 2.5 MB budget tests still pass.
  - Re-ran a real 4-player Coup live round (seed 33: 33 moves, 211 events, 丙 wins) and captured active, challenge/duel, ended and high-quality winner close-up screenshots on desktop with zero page errors. Performance structure is unchanged from 1.19.2 (148/146 draw calls, 41,658/41,370 triangles, 34/29/21 texture objects at high/medium/low); the pack is 1.62 MB.
- No Windows binary was rebuilt; the installer stays unsigned until a code-signing certificate is issued.

## [1.19.2] — 2026-12-27

### Added

- **Halo Arena HD texture pack — four material families, twelve generated maps baked into colour / normal / roughness / static AO.**
  - New `apps/web/src/arena3d-textures.js` loads `apps/web/assets/arena/*.jpg` (12 files, 2.07 MB): brushed brass (colour / normal / roughness), obsidian floor + terrace (colour / normal / roughness / static AO), etched glass rail (colour etch / normal / roughness, 16× wrapped around the rail) and holographic monolith panel etch / normal.
  - The static AO map is baked from permanent arena geometry (central table contact, inner brass/glass ring seams, step edge, 24 rail posts, outer rim); normal and roughness maps are derived from 1536 px generated HD material sources. All maps stay same-origin under CSP `img-src 'self' data:`.
  - Quality tiers: **high** applies all 12 maps; **medium** applies base colour + roughness + AO + glass/panel etch (7 maps, normal maps skipped); **low** keeps the procedural materials with zero extra texture sampling. Changing quality rebuilds the shell and pods with shared pack textures marked `userData.shared` so scene rebuilds do not release them.
  - Monolith dynamic Canvas doubles to 512×768 on high, composites the tinted panel etch into the same Canvas (no extra transparent plane; team colours, active/winner glow and name sprites stay live); the glass rail gets an additive etched overlay; floor, terrace, pod bases/upper/rim and rail posts receive PBR maps by tier.
  - Debug / benchmark hooks: `?textures=0|off|false` disables the pack for A/B runs; `window.__arena3dDebug.textures` reports the active level, loaded / applied / expected keys and load milliseconds.
- Tests: `services/match/tests/test_halo_textures.py` — 4 contracts covering asset dimensions and the 2.5 MB budget, manifest / tier / PBR wiring and no hard-coded colours, shell / pod / lifecycle integration, and same-origin serving plus CSP; `test_halo_arena.py` updated for the textured shell signature.

### Changed

- Measured in headless Chromium / SwiftShader at 1440×900 on the ended Coup scene (interleaved A/B, median of 2 trials): draw calls 146 → 148 (+2), triangles 41,370 → 41,658 (+288, +0.7%), GPU texture objects 23 → 34 on high (+11) and 23 → 29 on medium (+6), 21 → 21 on low; 12 texture requests total 2,068,142 bytes with local pack load 101–208 ms. Software-renderer FPS: high 0.47 → 0.33, medium 1.61 → 0.94; low uses the identical procedural pipeline and its 2.08 vs 1.73 spread is measurement noise. High/medium PBR sampling costs software FPS; low remains the zero-extra-sampling performance tier.
- Chromium checks on Coup live/ended/close-up, Chess, Twenty Questions and mobile Coup/Chess/Tic-Tac-Toe: zero page errors, zero horizontal overflow; runtime quality switching medium → high → low → medium keeps applied maps in sync (12 / 0 / 7).
- No Windows binary was rebuilt; the installer stays unsigned until a code-signing certificate is issued.

## [1.19.1] — 2026-12-26

### Added

- **「环穹擂台 / Halo Arena」3D arena rebuilt from the approved concept boards.**
  - New environment layer `apps/web/src/arena3d-arena.js`: floating stepped glass-ring arena (radius 12.4), 16-segment instanced brass broadcast halo with glowing underside strips and suspension cables, instanced glass-rail posts and 96 telemetry ticks, concentric brass/cyan inlays, deep-space dust and drifting gold motes, volumetric light cones, halo/under-glow sprites, central thought core, active-seat halo arc, winner gold ring, quadratic-Bezier thought beam with travelling particle, and a holographic duel shield + energy line for Coup challenges and blocks.
  - Sculptural competitor pods (`createArenaPod` in `arena3d-models.js`): obsidian two-tier pedestal, brass rim, team-colour ring, cached holographic identity monolith (gradient, scanlines, accent bar), glow orb and sprites; used by Coup and all generic grid boards. Coup seats move to the outer ring (radius 5.95), get brass/cyan table inlays, eight radial spokes, instanced coin stacks (up to 4 per seat) and a raised phase headline.
  - Interaction and camera: click any 3D pod or player row for a reverse-angle seat close-up (in-loop camera tween, drag/wheel cancels; second click/Esc returns to broadcast); top camera lifts above the broadcast halo; active seat arc/beam/thought stream follow the current player; winner ring and gold cone on end; Coup seat colours now follow HUD player order despite seed-rotated seating.
  - The canvas is now transparent over a CSS nebula gradient; new `--a3-brass` / `--a3-brass-hi` tokens; bilingual orbit hint mentions click-to-focus. Performance guards: instanced halo segments/strips/posts/ticks/coins, cached sprite and monolith textures, DPR caps, shadow-map on demand and hidden-tab pause unchanged.
- Tests: `services/match/tests/test_halo_arena.py` (5 contracts); Chromium verification of live/duel/close/top/side Coup, chess, Twenty Questions, mobile Coup and Tic-Tac-Toe with zero console errors.

### Changed

- Arena camera distance limit raised from 32 to 72 and broadcast/top/side presets refitted for the larger shell; seat focus now actually moves the camera (`presetPose('close')`).
- No Windows binary was rebuilt; the installer stays unsigned.

## [1.19.0] — 2026-12-26

### Added

- **Non-chess headliner: Coup (`coup`) — a 3–6 player hidden-identity bluffing tabletop game, bringing the registry to 34 live games.**
  - Native deterministic engine `services/match/engine/coup.py`: 15 cards (3 each of Duke, Assassin, Captain, Ambassador, Contessa), 2 coins + 2 hidden influence cards per player, seat order rotated by seed; actions `[income] [foreign_aid] [tax] [exchange] [coup T] [assassinate T] [steal T]`, responses `[pass] [challenge]`, blocks `[block ROLE]`, losses `[reveal idx]`, exchanges `[keep ROLE ...]`; tax +3, coup −7, assassinate −3, steal up to 2; forced coup at ≥10 coins; last player with unrevealed cards wins; 400-turn fallback ranks by remaining cards and coins.
  - Hidden-information boundary: `public_state().gameState.hands` exposes `role: null` for hidden cards (showdown reveal only when the game ends); `observe()` gives only the viewer's real hand; `thought_visibility` keeps thoughts private.
  - Default `CoupAgent` (deterministic, zero illegal moves across 3/4/6-player simulations), prompt profile, bilingual labels, theme `--game-34` / glyph `♛`, demo rosters and acceptance checks (34 games).
- **Dedicated Coup 3D arena table and 2D watch table**: circular table with a deck stack and remaining count, per-seat coins, role-coloured revealed cards, colour-coded seat podiums, active/responder halos, phase headlines (claim / challenge / block / lose / exchange / over) and a final showdown reveal; hidden cards use compact backs with no duplicated label clutter; the 390×844 six-seat 2D layout is checked with zero horizontal overflow.
- Tests: `services/match/tests/test_coup.py` (20 engine, agent, hidden-information, elimination, forfeit, phase-window and deck-reshuffle tests); `apps/web/test/arena3d-scenes.test.mjs` adds a Coup scene-model test (frontend 54 tests); Chromium smoke covers live and ended 2D/3D plus the six-seat mobile view.
- **Matchday Editorial interface redesign — light day-session paper by default, night-broadcast dark theme one click away.**
  - New light-first theme tokens (warm paper `#F2EDE3`, ink serif headlines, deep green accent) and a midnight broadcast dark theme; rewritten top bar, buttons, cards and editorial typography in `theme.css`; homepage, watch page, 3D arena, season, recap, director and admin pages all restyled with preserved functional hooks.
  - `apps/web/src/mini-stage.js`: zero-dependency Three.js mini stage shared by the homepage hero and an on-demand 3D pane on the watch page. Drag to orbit, wheel / `+` `-` to zoom, arrow keys, double-click reset, DPR capped at 1.5 (1.25 on coarse pointers), IntersectionObserver + `visibilitychange` pause, reduced-motion static frame, WebGL fallback, `dispose()` and `window.__meleeHero3d.stats()` metrics (60 draw calls / 12.9k triangles for the default four-seat stage).
  - 3D arena HUD: glass player dossier with clickable seats, camera shortcuts `1–5`, immersive mode `h`, mobile dossier `p`, fullscreen `f`, `Esc` cleanup; mobile Coup camera fit widened so all seats stay in frame; `/scene` state seeds the table before the first `state.change` event.
- Tests: `services/match/tests/test_editorial_ui.py` (5 editorial UI contract tests); Chromium UI audit 49/49; light/dark contrast 26/26; bilingual UI check 20/0; frontend 54/54.

### Fixed

- Runner raw-thought `thought.delta` events now trigger `director.cue` in lockstep with `on_thought` callbacks and offline `apply_director`, keeping live and replay camera cues identical for agents whose raw output is long.
- Coup final-showdown cards that become visible through a non-null `role` in the public state are rendered face-up even when `revealed` is still false.

### Changed

- `benchmarks.py` marks Coup live under Classic tabletop (34 live games with TextArena); `scripts/acceptance.py` expects 34 games; `test_games_parity.py` uses `CoupAgent`; `test_benchmark_games_batch4.py` tracks the new count.
- `scripts/_demo.py`, `scripts/seed_demo.py`, `apps/web/src/i18n.js`, `api.js` and `theme.css` include Coup labels, roster names and theme token.
- No Windows binary was rebuilt; the installer stays unsigned until a code-signing certificate is issued.

## [1.18.0] — 2026-12-26

### Added

- **Benchmark Arena batch 4 — Clobber, Five in a Row and Chess Openings (33 live games).**
  - **Clobber** (`clobber`): 5×6 board fully filled with alternating stones (15 X vs 15 O, X moves first); 49 opening captures; every move captures an orthogonally adjacent enemy stone; the first player with no capture loses. Moves `[r1 c1 r2 c2]`.
  - **Five in a Row** (`five-in-a-row`): 10×9 board (90 cells) matching Kaggle's Five in a Row grid; X moves first; five or more in a row horizontally, vertically or diagonally wins; a full board draws. Moves `[r c]`.
  - **Chess Openings** (`chess-openings`): standard Chess-v0 rules preceded by one of 20 popular two-ply openings selected deterministically by seed; the opening name and moves appear in `gameState`; White moves next.
- Heuristic default-agent strategies for Clobber (mobility trade-off) and Five in a Row (win/block/shape scoring), plus prompt profiles and bilingual labels for all three games.
- Generic 2D watch board now scales cells by both rows and columns, so the 10×9 Five in a Row board fits without clipping.

### Changed

- `benchmarks.py` marks Clobber, Five in a Row and Chess Openings live (13/19 Kaggle Game Arena entries live, 56 live benchmark entries in total); registry now exposes 33 games with TextArena installed.
- `scripts/acceptance.py` expects 33 registered game types; demo seeding and rosters include the new games; theme tones `--game-31..33` and game glyphs added.
- Tests: 14 engine/catalogue tests in `test_benchmark_games_batch4.py`; parity coverage adds narration, director, recap and rendering checks for the three new games.

## [1.17.0] — 2026-12-26

### Added

- **Benchmark Arena batch 3 — three native deterministic engines (30 games total).**
  - **Dots and Boxes** (`dots-and-boxes`): 4×4 boxes / 40 edges; completing one or two boxes scores immediately and grants another turn; higher box count wins, equal scores draw. Moves `[H r c]` / `[V r c]`.
  - **Nine Men's Morris** (`nine-mens-morris`): 24 points and 16 mill lines; placing → moving → flying, mill capture restricted to non-mill stones unless every opponent stone is in a mill, under-three/blocked loss, 60-ply quiet draw. Moves `[place p]` / `[move a b]` / `[capture p]`.
  - **Tak** (`tak`): 4×4 board / 15 flat stones + 1 capstone per player, matching TextArena Tak-v0 parameters; stack height and carry limit 4, multi-step straight carries with per-cell drops, walls block roads, a lone capstone flattens walls, first connected road (flat/capstone top across opposite edges) wins. Native engine works around the upstream `set_winner(player_ids=…)` TypeError and incomplete movement validation. Moves `[place r c F|W|C]` / `[move r c N|S|E|W n1 …]`.
- **Dedicated 2D and 3D views** for all three games: Three.js boards (dot-and-edge table, standing Morris board, stacked Tak table with gold winning road) and 2D watch tables (SVG for Dots/Morris, stack grid for Tak); seat colours follow the actual player order; new theme tones `--game-28..30`, bilingual labels and guidance strings.
- **Heuristic strategies** for the default scripted agents in all three new games, plus prompt profiles in `prompting.py` and message labels in `messages.py`.
- **Tests**: 22 engine/catalog tests in `test_benchmark_games_batch3.py`, 3 frontend scene-model tests (53 frontend tests total), and automatic parity coverage for narration, director cues, recaps and rendering.

### Changed

- `services/match/engine/registry.py` registers the three native games; `benchmarks.py` now lists 30 live games (Dots and Boxes, Nine Men's Morris and Tak move from planned to live).
- `scripts/acceptance.py` expects 30 registered game types; demo seeding and rosters include the new games.

## [1.16.0] — 2026-12-26

### Added

- **3D quality tiers and HiDPI supersampling.** A quality selector (auto / low / medium / high) is persisted per browser and exposed in the 3D HUD. High tier renders at 2x on 1x displays and 2.5x on Retina (capped at 3x), uses a 2048 shadow map and 2x text-texture supersampling; low tier caps pixel ratio at 1.25 and disables shadows. Pure decision logic lives in `apps/web/src/arena3d-quality.js` with unit tests.
- **Complete 2D visual coverage.** Texas Hold'em, Liar's Dice, Secret Mafia and Colonel Blotto now have 2D table views based on the same `buildArenaScene` model as their 3D scenes, so all 27 games have both 3D and 2D views.
- **`GET /events?tail=1&limit=N`** returns the last N events in ascending order for long-match 3D loading; long finished Battleship matches now show the final revealed fleets and afloat counts instead of a mid-game snapshot.
- **Debug metrics** on `window.__arena3dDebug` (quality, pixel ratio, shadow state, sprite cache, draw calls) for automated visual/performance checks.

### Changed / Fixed

- **Rendering performance**: shadow maps update on demand instead of every frame; animation loop pauses while the tab is hidden; Battleship 10×10 tiles and hit rings are InstancedMesh (21 draw calls); grid board tiles are instanced (chess 184 → 56 draw calls); 3D text sprite CanvasTextures are 2× supersampled at high quality and cached across scene rebuilds.
- **Mobile / portrait polish**: dedicated table scenes pull back less on narrow portrait viewports; the mobile 3D header hides the kicker and keeps Back on one line; the quality selector scrolls with the camera row.
- **Tests**: four quality-profile unit tests, a tail-events API test, and frontend test count 50/50.

## [1.15.0] — 2026-12-26

### Added

- **Benchmark Arena, batch 2: four more deterministic AI-vs-AI benchmark games — 27 playable games in total.** All are wrapped through the existing TextArena adapter with exact legal-move enumerators and fairness tests:
  - **Battleship** (`battleship`, 2p) — standard 10×10 board, seeded fleet placement, private fleets and tracking boards, 260-turn budget; fleets revealed only at the end.
  - **Santorini** (`santorini`, 2p) — 5×5 height/worker grid with 25 structured cells, 200-turn budget; upstream `valid_moves` plus a matching fallback enumerator.
  - **Quantum Tic-Tac-Toe** (`quantum-tictactoe`, 2p) — entangled pairs over nine cells, cycle collapse, 40-turn budget; the upstream "no two open cells" dead end settles as a draw.
  - **Iterated Prisoner's Dilemma** (`iterated-prisoners-dilemma`, 2p) — ten rounds of one free-text talk turn plus a simultaneous `[Cooperate]`/`[Defect]` choice, payoffs 3/5/0/1, 100-turn budget.
- **Four dedicated 3D scenes and matching 2D table views** — Battleship ocean grids, Santorini stepped island, Quantum entanglement board and Prisoners payoff table. The 2D watch renderer reuses the same `buildArenaScene` model; text sprites now shrink long labels instead of cropping titles.
- **Fairness and determinism fixes** — Battleship fleets are seeded from the match seed; IPD pending choices are hidden from the opponent view, public history, `action.proposed`/`action.applied`, narration and `thought.delta` until both sides submit (new `public_move_value` and `secret_action` hooks), then revealed by `lastRound`; Quantum no-move games no longer spin to the turn cap.
- **Catalogue, i18n and rosters** — the four games are live in `GET /benchmarks` (27 live games total); theme tokens `--game-24…27`, bilingual game/watch strings, prompt profiles, demo rosters and acceptance counts updated. Tak remains planned with the upstream `set_winner(player_ids=…)` TypeError documented.

## [1.14.0] — 2026-12-26

### Added

- **Benchmark Arena: seven flagship AI-vs-AI benchmark games are playable live.** All are deterministic TextArena environments wrapped by the existing adapter, with exhaustive legal-move enumerators and hidden-information tests:
  - **Chess** (`chess`, 2p) — 8×8 Unicode board, FEN, UCI legal moves, 150-turn cap per side.
  - **Texas Hold'em** (`texas-holdem`, 2–4p) — 10-hand tournament, own hole cards only, visible community cards only, showdown reveal.
  - **Secret Mafia** (`secret-mafia`, 6–8p) — Kaggle Werewolf proxy with night roles, day free-text discussion, voting, mafia/village team winner.
  - **Liar's Dice** (`liars-dice`, 2–4p) — private rolls, strictly increasing bids, call.
  - **Ultimate Tic-Tac-Toe** (`ultimate-tictactoe`, 2p) — forced micro-board rules and flattened 9×9 view.
  - **Lines of Action** (`lines-of-action`, 2p) — exact move-distance enumerator, no enemy jumping.
  - **Colonel Blotto** (`colonel-blotto`, 2p) — nine-round 20-unit allocations, allocation privacy.
- **Benchmark catalogue and provenance.** `GET /benchmarks` lists Kaggle Game Arena, TextArena, MindGames and classic benchmarks with live/planned status; `GET /games` now carries `benchmark` and `family`; home cards show the benchmark source. See `docs/BENCHMARK-ARENA.md`.
- **Dedicated 3D scenes** for Texas Hold'em (felt table, community card slots, pot, stack/bet/fold labels), Liar's Dice (cups, dice pips, bid plate), Secret Mafia (moonlit round table, revealed roles and winning team) and Colonel Blotto (A/B/C command pillars, round and score). Chess, Ultimate Tic-Tac-Toe and Lines of Action use the 3D grid board.
- **Free-text turn channel.** Secret Mafia's day discussion accepts a natural sentence (new `freeText` observation flag and LLM prompt branch); scripted agents emit a localized short speech so default matches still finish.
- **Per-game turn budgets.** `TextArenaGame.max_turns` feeds `Runner` (Chess 360, LOA 360, Poker 400, Secret Mafia 300, Liar's Dice 300, Blotto 100).

### Fixed

- **Chess legal moves were stale.** `Chess-v0` never updates `game_state["valid_moves"]` after a move; the enumerator reads `board.legal_moves` instead. State comparison uses a canonical fingerprint (FEN for chess boards) so illegal moves are still detected.
- **Hidden-state leaks closed** for Poker (`player_hands`, `community_cards`), Liar's Dice (`dice_rolls`), Secret Mafia (`player_roles`, `votes`, `pending_elimination`) and Colonel Blotto (`fields`, `player_states`). Public state is JSON-safe (sets, enums, tuples and `defaultdict` normalised; board object replaced by grid/FEN).
- **Multiplayer outcomes and labels.** Graded multi-rank rewards (Poker, Liar's Dice) map to the highest-ranked seat; Secret Mafia's team rewards map to `mafia`/`village`; `team.mafia` / `team.village` localised labels added server and frontend.
- **Universal tests now use per-game player ranges** instead of assuming two players; scripts' demo rosters, acceptance count (23 games) and theme palette (game-17…23) updated.

### Tests

- New `test_benchmark_games.py`: registration/provenance, default-agent completion with zero illegal moves, JSON-safe public state, hidden-key checks, chess grid/FEN, UTTT forced micro-board, LOA distance rejection, Poker showdown reveal, Liar's Dice call enumeration, Blotto allocation privacy, Secret Mafia own-role/free-text, LLM free-text prompt, catalogue live/planned invariant.
- `arena3d-scenes.test.mjs` covers the four new scene models and hidden-role/team reveal; total frontend tests 42.
- Live browser smoke at 1440×900 and 390×844 for all seven new 3D pages: correct `data-scene`, loading/error hidden, canvas sized, zero console/page errors, camera buttons clickable.

### Notes

- No Windows binary or installer was rebuilt for 1.14.0.
- Go, Stratego, Settlers of Catan, Battleship, Santorini, Tak, Quantum Tic-Tac-Toe, Diplomacy, Avalon/Resistance, Coup and IPD remain in the catalogue as `planned`; external episodes can still be imported.

## [1.13.4] — 2026-12-25

### Fixed

- **Every 3D camera preset now frames its scene, and labels stay readable.**
  - Codenames top view turns with the card table and pulls back 12%, so the 5×5 word grid stays square to the screen and clears the commentary bar; side view uses a three-quarter angle from the front right.
  - Twenty Questions clamps orbit to ±0.92 rad around the broadcast yaw and a 0.65–1.54 rad polar range, so the holographic wall cannot be dragged edge-on, behind, or past the top; top and side presets are aimed at the wall again.
  - Nim side view looks from the opposite front quarter so all three stone trays stay separate. Kuhn Poker and Game of Pure Strategy use a left-front side view, with seat names and chip/score labels split into two rows and a slightly lower top pitch, so labels no longer stack.
  - Grid boards and table scenes now stop at a 1.16 rad polar limit (about 24° of downward pitch) instead of collapsing into a flat line when dragged; Twenty Questions keeps its own range.
- **Camera motion no longer fights the user.** Auto-orbit speed rises from 0.35 to 0.8; a drag, wheel scroll or preset click cancels any running camera tween; resizing re-frames the active preset instead of leaving a cropped scene.
- **Portrait screens show the whole arena.** At 700px and below the side panel collapses, camera buttons become one scrollable row, the commentary bar narrows, and a `cameraFitScale` bias pulls the camera back on narrow aspect ratios.
- **Dark scrollbars in real browsers.** `color-scheme: dark` plus thin themed track/thumb colours replace the bright white scrollbar previously shown over the HUD in kiosk Chrome.

### Tests

- `test_broadcast_surfaces.py` now guards camera fit scaling, preset framing, polar/azimuth constraints, auto-orbit speed, narrow-screen CSS and themed scrollbars.
- A kiosk Chromium run at 1440×900 (SwiftShader WebGL) recorded all 16 games plus five control clips from live 3D pages with zero console or page errors.

### Notes

- No Windows binary or installer was rebuilt for 1.13.4; the installer stays unsigned until a code-signing certificate is issued.

## [1.13.3] — 2026-12-25

### Added

- **All 16 games now have a real 3D scene, not just the grid boards.** The six non-grid games used to fall back to a generic wireframe globe; each now builds its own table:
  - **Codenames** — 5×5 word-card table facing the broadcast camera, hidden cards dark and revealed cards in red / blue / neutral / assassin colours, with the clue and remaining count floating above the grid.
  - **Chopsticks** — two seats, two hand pads each, live values and greyed-out dead hands, winner halo.
  - **Nim** — three stone trays with stacked stones, per-pile counts and a “stones left” plaque.
  - **Kuhn Poker** — felt table, pot chips and plate, round number, two face-down cards per seat, chip counts; hole-card faces are never drawn.
  - **Game of Pure Strategy** — prize card on a podium, prize value and carry pot, both scores, hand counts and both bid cards.
  - **Twenty Questions** — holographic transcript wall with the latest public questions, yes/no badges, candidate count, turn and winner.
- New pure scene-model module `apps/web/src/arena3d-scenes.js` and Three.js builder `apps/web/src/arena3d-models.js`; `arena3d.js` switches between grid boards and these dedicated scenes.

### Changed

- Seat pods and name labels on small 3×3 / 4×4 boards no longer shrink below 45% scale, so player names stay legible.
- The 3D page prefers the game kind from `/scene` over the reducer’s default skin, so long replays whose tail snapshot lacks `match.created` still open the right scene.
- Dedicated table scenes keep the current camera while live updates rebuild objects; only a scene-type change resets to the broadcast camera.

### Tests

- Seven new frontend tests cover the six scene models (seat order, dead hands, pile counts, round corrections, hidden cards, GoPS values/bids, quiz history/drawer rules).
- The static 3D surface test now checks the new module wiring and scene colour tokens.
- All 16 3D pages opened with the expected `data-scene` kind and zero console/page errors; English labels and all three camera presets smoke-tested on the six dedicated scenes.

### Notes

- No Windows binary or installer was rebuilt for 1.13.3; the installer stays unsigned until a code-signing certificate is issued.

## [1.13.2] — 2026-12-25

### Fixed

- **Boardless games no longer show “Waiting for board state…” after they finish.** Chopsticks, Kuhn Poker and Game of Pure Strategy have no 2D board, so the watch page used to leave a blank panel for them. They now render their real state: each seat's two chopstick hands (dead hands marked), Kuhn's round, pot and chips, and GOPS's round, prize, carry pot, scores, remaining hand and bids. Public snapshots now include the seat order (`seats`) so seat-indexed hands and chips are labelled with the right player; replays without it fall back to `#1` / `#2`.
- **The 3D arena accepts non-grid boards.** Codenames puts 25 card objects in `gameState.board`; the 3D page passed that to the string-board renderer and errored with `row.join is not a function`, leaving an empty stage. Non-grid boards now fall back to the abstract arena with working HUD, commentary and player pods.
- **Draws say “Draw” / “平局” on the end card**, instead of “No winner” / “无人获胜” (hit by the 13-round GOPS draw).

### Tests

- Added a fairness test that public state exposes seat order without leaking hole cards, and a frontend view test that keeps `seats` across `state.changed` and `match.ended`.
- Verified all 16 registered games locally: one finished match per game, every 2D watch page and 3D arena loaded with zero console or page errors and non-empty board/panel content.

### Notes

- Patch after per-game inspection. No Windows binary or installer was rebuilt for 1.13.2; the installer stays unsigned until a code-signing certificate is issued.

## [1.13.1] — 2026-12-25

### Fixed

- **The home page's 14-day activity chart no longer stays empty for native matches.** Site matches only wrote `created_at` while the stats query required `played_at IS NOT NULL`, so every native game was filtered out (only imported episodes could ever appear). Site activity now falls back to `created_at`; imported activity still requires `played_at`, so back-dated historical imports stay out of today's chart. Covered by `test_overview_activity_counts_native_matches_without_played_at` and a browser audit check.
- **End cards on finished long matches show the real winner instead of "No winner".** On matches longer than the initial 320-event window, `state.changed(finished=true)` reached the client before `match.ended`; the 1.2 s timer closed over the older view and displayed `winner: null`. The timer now re-reads the latest state, waits for the terminal `finalState` (so a delayed `match.ended` re-schedules instead of showing a stale draw), and `audit_ui.py` checks the ended-match card.
- **Live watch no longer clips 8×8 boards behind the coach panel.** On a 900 px stage the stacked coach deck squeezed the board viewport to 177 px, showing only the top four rows. On desktop the coach deck is now a compact two-column strip, the duplicated "current position" headline yields while coaching, 8×8 cells shrink slightly only while the coach is open, and the latest coach line stays on one line; the full board fits with and without a sent instruction.
- **2D boards colour each side instead of printing same-coloured letters.** Checkers `b/r`, Othello `B/W`, and `X/O` games now use the theme's teal/amber piece tints so sides are distinguishable at a glance; the last-move highlight still wins.
- **3D arena pieces use per-game colours.** Checkers' black and red sides previously rendered in the same cyan, and Othello's black/white sides were inverted because non-chess glyphs were judged by the chess value table. Pieces now resolve per game (`b/B` dark, `r/R` red, `W` light, `X` dark, `O` light; chess unchanged) and the HUD material figure is shown only for chess (`—` for other games instead of nonsense numbers like `-39`).
- `scripts/capture_audit_shots.py` uses the shared `launch_browser` fallback so it runs on machines with only a system Chromium installed, instead of crashing on a missing Playwright headless-shell build.

### Notes

- Patch release after local end-to-end acceptance. No Windows binary or installer was rebuilt for 1.13.1; the existing unsigned packaging caveat still applies.

## [1.13.0] — 2026-12-25

### Added

- **Distributed tracing across HTTP → queue → worker → runner.** Opt-in with `MELEE_TRACING=otlp` and `MELEE_TRACING_ENDPOINT`; FastAPI and httpx are instrumented, every `POST /matches` response carries `X-Trace-Id`, and `/jobs/{id}` exposes the same `traceId`. The W3C `traceparent` is stored in the new `jobs.trace_parent` column (migration 6; old databases gain the column on connect) so a separate worker process can resume the trace. Spans: `melee.queue.publish`, `melee.job.process` (consumer), `melee.match.play`, `melee.match.turn`, `melee.agent.act`; failures set ERROR and record the exception. Standalone workers initialize their own OTLP provider in `Worker.__init__`. Verified against a real Jaeger instance: one tic-tac-toe match produced 22 spans under a single trace and correct parent links, both inline and in a separate worker process (`test_tracing.py`, plus real-Jaeger evidence in the 1.13 acceptance pack).
- **Mobile replay gestures.** Pinch to zoom the watch board from 1× to 2.5× around the pinch midpoint, pan with one finger while zoomed, and reset from the header button (which shows the current magnification) or by double-tapping the board. Swipe left/right on the page body to open the adjacent ended match with a toast; the list wraps, and inputs, timeline, coach box, clip panel and end card are excluded. Zoom uses `transform` plus clamped translation instead of CSS `zoom`, so the zoomed board keeps the panel clipped and can be panned. `gestures.js` holds the pure math, `touch.js` the DOM wiring; `scripts/audit_ui.py` now drives real CDP touch events at 390×844 and asserts pinch, magnification label, no page-level zoom, pan, reset and both swipe directions (8 checks).
- **Optional Windows Authenticode signing hook.** `scripts/sign_windows.py` runs `signtool sign /fd SHA256 /tr … /td SHA256` and then `signtool verify /pa /v`, redacting the certificate password from logs and error messages. `scripts/build_exe.py` signs `dist/melee/melee.exe` and `scripts/build_installer.py` signs the setup executable when `MELEE_SIGN_CERT` and `MELEE_SIGN_PASSWORD` are set; without them both builds proceed and print an unsigned notice. No certificate is in this repository: until a SignPath Foundation or OV/EV certificate is issued, `melee-setup.exe` remains unsigned and SmartScreen still warns.

### Changed

- `docker-compose.yml` includes an optional `jaeger` service under the `tracing` profile (`docker compose --profile tracing up`), and `.env.example` / `docs/DEPLOY.md` document the tracing variables.
- The quality gate now reports 47 Chromium UI checks; the extra eight are the mobile gesture checks.

## [1.12.0] — 2026-12-25

### Added

- **Four more deterministic games, taking the registry to 16.** Checkers (`checkers`), Breakthrough (`breakthrough`), Chopsticks (`chopsticks`) and Alquerque (`alquerque`) join the TextArena-backed catalogue as two-player formats. Each gets rule narration, automatic director cues, a verified recap, highlight clips, a prompt protocol, a scripted strategy and localized labels, so the cross-game contract suite covers them automatically (`test_games_parity.py`, `test_fairness.py`, `test_textarena_legal.py`).
- **Exact legal-move generators for the four new games.** Their observations carry no `Available Moves:` list — Checkers prints an example move, Breakthrough and Alquerque only print the board, Chopsticks prints `[attack M O]` placeholders — so `services/match/engine/textarena_legal.py` derives every legal move from the visible `gameState` (pure functions, seat-based). `normalize_action` accepts the bare spellings `a2a3`, `a2 a3`, `attack 0 1`, `split 1 2` and `5 0 4 1`.
- **Strategies and frontend metadata.** `checkers_move` prefers captures, `breakthrough_move` captures then advances, `alquerque_move` prefers captures; Chopsticks uses the stable move index. The web client gets tone slots 13–16, glyphs (`◉ ⇧ ✌ ⊞`), English/Chinese labels and light/dark theme tokens; the demo seeder covers all 16 games.

### Fixed

- **Checkers no longer deadlocks or picks the wrong side when a player has no moves.** textarena 0.7.4's `_check_gameover` runs `_has_legal_move(current_player_id)` *after* the move — testing the player who just moved instead of the opponent — and then calls `set_winners(player_id=…)`, which does not exist (`TwoPlayerState.set_winners` takes `player_ids` and also writes missing `self.info`). The adapter now completes the interrupted `state.step()` (turn counters, player rotation, turn-limit check, board observation) and settles "the side to move with no legal move loses" against the opponent. A move that leaves the mover stuck while the opponent can still move continues correctly with the opponent instead of forfeiting.
- **Breakthrough games where a player is blocked are settled.** Upstream `_check_winner` only checks home-row breakthroughs and captures, so a side with no legal move left the match hanging (the board agent ran out of moves and forfeited). After every legal move the adapter re-checks the opponent with the exact generator and awards the win to the mover when the opponent has none.
- `scripts/acceptance.py` now expects 16 registered games.

## [1.11.1] — 2026-12-25

### Fixed

- **Timeout forfeits are no longer reported as agent crashes.** `TurnTimeout` is a `RuntimeError` subclass and the runner's catch-all `except Exception` sat in front of `except TurnTimeout`, so the timeout branch was unreachable and `action.rejected` read `选手异常：TurnTimeout: …`. The timeout handler now comes first (`test_turn_timeout.py::test_timeout_reason_is_not_reported_as_agent_exception`).
- **The streaming request path now honours the real retry and budget contract.** `LLMBudgetExceeded` is raised outside the catch-all (it was swallowed into a failure output, so a burned budget stopped forfeiting the match), 429/5xx and dropped connections back off through `retry_for`, partial output from a failed attempt is discarded, and stream transport errors keep their `[stream-error]` prefix (4 new `test_streaming.py` cases).
- **English recaps no longer print `红队 wins`.** The end highlight stored the Chinese display name; it now stores the language-neutral reference (`team.blue`) and renders per language (`test_recap.py`).
- **The winners board excludes every team identifier** — `red`, `blue`, dynamic `team3`, `neutral` and `assassin` — instead of only the first two (`test_archive.py`).
- **A finished season is no longer due forever.** Completed fixtures never wrote `fixtures.match_id`: the scheduler kept treating a finished season as due, and `load()`'s round-order join never matched (lexicographically, `r10` sorts before `r2`). Fixture rows are upserted without wiping `match_id`, `run_season` writes it back, and `load()` falls back to parsing the round from legacy `{seasonId}_r{n}_{a}_{b}` ids (`test_season.py`).
- **Season runs refund quota they did not spend.** A `409` from a season already being advanced returns the whole pre-charge, and fixtures deferred to a future `startAt` return the unused remainder (`auth.refund`; `test_regressions.py`, `test_auth.py`).
- **The default Connect Four strategy plays its own side.** It always assumed `X`: as the second player it sealed the opponent's four and missed its own winning column (`test_strategy.py`).
- **Secure seed is the default again in the arena.** The "new match" button sent a `Math.random()` seed, which forced every match into replay mode and published the seed; hidden-information games could be solved from it (`apps/web/test/secure-seed.test.mjs`).
- **`reveal=1` no longer returns 403 for paginated reads of a finished match.** The reveal check read the already `limit`-truncated page instead of asking whether `match.ended` exists (`eventlog.has_ended`, `test_visibility.py`).
- **One manual cue is broadcast once.** The director route published a second copy after `EventLog.append` had already fanned the event out to subscribers (`test_api_routes.py`).
- **Forfeits from a missing `{env:VAR}` key finish like any other match.** Season scoring and the terminal webhook now run through `_after_match` instead of being skipped by an early `return` (`test_webhooks.py`).
- **Webhook `User-Agent` follows the single version source** (`melee-webhook/<APP_VERSION>`) instead of a hard-coded `1.8.0`.
- **`/metrics/business` really exposes the 50 most recent matches**: ordered by each match's last event, the remainder folded into `_other`, and stale labels removed from the Gauge instead of accumulating forever.
- **Redis subscriptions clear the wake flag before checking the buffer**, closing a lost-wakeup window that could hold an event until the 15-second timeout.
- **The browser UI audit no longer races a live match.** Its director step reused a 20-questions match that the greedy scripted player typically solves in about five 3.5-second moves (≈ 18 s); when the audit arrived after it ended, the expected `400` on a manual cue was logged once per attached section — five times — because console listeners were never detached between sections. The director step now opens its own fresh live match, and each section replaces the previous listeners (`scripts/audit_ui.py`).
- **README badges, release links and sync notes point at the repositories that actually exist.** The CI badge, release badge and Windows download link all went to `Morningstar202604/melee`, one of two GitHub forks that now return 404. They now target `badhope/melee`, and `VERSIONING.md` names the three live mirrors (GitHub, Gitee, GitCode) instead of pointing at a list that was never in `DEPLOY.md`.
- **Documentation drift:** roadmap, the version-carrier table, and the seed/card comments now describe what the code actually does.

## [1.11.0] — 2026-11-24

### Added

- **The broadcast identity.** A new mark — two rising strokes meeting at a gold event core — plus a wordmark, dark badge, favicon and installer icon. The same signature now sits in the top bar, the 3D arena header, the browser tab and the Windows build.
- **A README with a point of view.** New 1600×720 hero, a 1280×640 social card, and a system map that shows intent → referee → append-only log → views. Screenshots and social preview share one visual language.
- **`docs/BRAND.md`.** Mark construction, palette, voice, clear space, file map and the rule that the logo is a signature in the corner, not the headline.

### Changed

- The 3D header, watch-page mark and global navigation now load the shared `brand-mark.svg`; no page draws its own letter tile.
- The Windows portable executable and installer use the new icon. The installer icon path is now part of the PyInstaller spec instead of being installer-only.

## [1.10.3] — 2026-11-24

### Fixed

- **Imported live snapshots are read-only at the API boundary.** `POST /matches/{id}/coach` used to accept commands as long as the imported match had no end event, even though the 2D/3D coach forms were hidden. The endpoint now rejects any imported episode with `409`, not just finished replays, so a direct API call cannot write into an external arena's live facts.

## [1.10.2] — 2026-11-24

### Changed

- **The 3D trace window is incremental.** Live events are appended to a bounded 20-item trace cache instead of re-filtering the full event history on every tick; thought updates no longer rebuild the play-by-play list.
- **Long reasoning can be read in full.** Thoughts longer than two lines get a `Show full thinking` control; expanding a card removes the clamp and lets the panel scroll through the complete model output.

### Fixed

- **Structured actions no longer print `[object Object]`.** Codenames/QA style action objects are flattened into key/value text for the timeline.
## [1.10.1] — 2026-11-24

### Added

- **AI trace panel in the 3D arena.** The left deck now shows a live thinking stream (`lastThoughts`, accumulated per turn) and a play-by-play rail for turns, proposed/applied actions, coach deliveries, narration and the final result. Long thoughts are no longer reduced to the last streamed chunk.
- **Coach onboarding.** The live coach form carries a one-line instruction guide; the empty trace states explain what will appear before sending.

### Changed

- The 2D player cards and the 3D trace both read the complete per-turn thought buffer, so streamed reasoning stays readable as one paragraph.
- Event reads and SSE subscriptions now pass the active language (`lang`) explicitly, keeping live commentary in the same language as the UI.

### Fixed

- Live SSE commentary no longer falls back to English after the initial localized snapshot; the stream URL carries the same language as the page.
- The 3D trace keeps turn deltas and coach commands in sequence order, so a coach delivery is visible next to the action it preceded.

## [1.10.0] — 2026-11-24

### Added

- **Coach deck.** Live matches accept `POST /matches/{id}/coach` with a target and a 280-character instruction. Commands are validated, persisted in `coach_messages`, delivered at most once before the next model call, injected as `coachInstruction`, and recorded as `queued`/`delivered` `coach.message` events. The 2D watch page and the 3D arena share the same endpoint; imported replays stay read-only.
- **3D arena.** `arena3d.html` renders the same event stream with Three.js: board tiles, piece movement/capture tweens, player pods, broadcast/top/side/free cameras, auto orbit, a holographic stage for boardless games, SSE deltas and a clear WebGL fallback.
- **Prompt protocols.** Every registered game gets a scene protocol appended to the LLM system prompt (objective, information boundary, action constraints, JSON output contract); unknown games fall back to a safe generic protocol. Coach instructions get their own guardrail block.
- **Concurrent stress harness.** `scripts/stress_arena.py` creates matches across all registered games, tracks completion/stuck counts and writes a machine-readable report. A 24-match run and a 48-match run each covered 12/12 games with 0 stuck; raw reports live in `docs/benchmarks/`.
- **Baseline and research.** Four-module `docs/PROJECT-BASELINE.md`, `docs/zh-CN/PROJECT-BASELINE.md` and `docs/RESEARCH-2026-11-24.md` record provenance, competitive boundaries and the 3D feasibility path.

### Changed

- **CSP for the arena import map.** The page uses a SHA-256 allow-list for its inline import map instead of `unsafe-inline`; a static test keeps the hash in sync.
- **3D colours come from tokens.** `arena3d.js` resolves its palette from `arena3d.css` custom properties, so the theme test no longer needs an exception for the arena.
- **Long sprite labels** expand their canvas to the measured text width; names such as `GPT-5.5` no longer clip.

### Fixed

- The 3D first frame now builds tiles, stage and coordinates even when the match starts on an 8×8 board (the old `stageSize = 8` guard skipped `rebuildBoard`).
- Boardless games no longer show an empty chess grid; they get a framed holographic stage instead.
- The 3D panel receives pointer events, so the coach form is clickable rather than blocked by the WebGL canvas.

## [1.9.10] — 2026-11-24

### Added

- **Standard PGN export.** `GET /matches/{id}/export?format=pgn` and `melee match export --format pgn` write a standard PGN for Lichess/Stockfish/ChessBase, with provenance, result, and per-move thought comments. The runtime stays GPL-free; the test suite reads the output back with `python-chess`.
- **Dataset resolver.** `melee match import-batch --dataset kaggle/chess-text-gameplay` uses `kagglehub` to resolve/download the dataset and fills `sourceUrl`/`sourceLabel` automatically.
- **Import-aware home.** A library that contains only imported games now fetches `?source=import` and renders the imported activity chart and leaderboard, instead of an empty "no results" state.
- **Broadcast surfaces.** `GET /matches/{id}/scene` exposes a compact, replica-independent snapshot for OBS and third-party lower-thirds; `/embed/{id}` wraps the watch page without product chrome; `/overlay.html` is a transparent browser source with board, last move and material balance. Cross-site framing is opt-in through `MELEE_EMBED_ORIGINS`.

### Changed

- **Hero preview is live data.** The homepage poster no longer hard-codes fictional players; it is filled from the first live match and links to its watch page.
- **Licence ledger cleaned.** `NOTICE` is split into runtime and dev-only tables; `python-chess` is a test-only GPL dependency, `kagglehub` is recorded as Apache-2.0.

## [1.9.9] — 2026-11-23

### Added

- **Live external episodes.** `POST /matches/import-episode/live` creates a match from the first external snapshot and appends only new steps as the arena pushes updates; `finished: true` closes it once. Frames are prefix-stable (rewinds return 409), duplicates are idempotent, and `GET /matches/{id}/state` stays live without re-running an engine.
- **Idempotent replay import.** `matches.source/source_id` and a partial unique index make `(source, episodeId)` one match; re-imports return the existing `matchId`, and duplicate API calls do not consume another quota slot. Historical imported rows are backfilled from `match.created.config`.
- **Batch import through the API.** `--via-api` posts each episode through the authenticated HTTP entry, with quota and rate limits; daily quota exhaustion stops the batch immediately instead of retrying 100 times. `--sample hash` is the default, so a 100-game slice is spread across models instead of taking the first filenames.
- **Provenance and board semantics.** Imports record `license`, `sourceUrl`, `sourceLabel`, `played_at` and show them on the watch page; chess boards get a–h/1–8 coordinates and last-move from/to highlighting. Numeric `actionHistory` is recovered to SAN by comparing consecutive FENs with optional `python-chess` (no `pyspiel` required).
- **Resource bounds.** 10,000 steps, 60,000 events, 8MB input and 2,000-character thoughts; batch rejects oversized files and reports `bytes`.

The 1.9.9 demo imports 100 real `kaggle/chess-text-gameplay` episodes through the authenticated API: 100 imported / 0 duplicate / 0 failed, 8,265 moves, 42,466 events, 40 distinct players and 18 draws. A 34-move live snapshot is then pushed through the live bridge (206 events), giving a 101-match demo database with 42,672 events.

### Changed

- Site statistics separate imports from the domestic ladder: `topWinners` and 14-day `activity` only count `source='melee'`; `importedMatches`, `importedActivity` and `?source=import` expose the import side. Activity never treats import time as game time.
- The home library marks imported cards, uses `playedAt` for the timestamp, and explains why imported wins are absent from the leaderboard.
- `MELEE_RATELIMIT=off` explicitly disables per-IP windows for trusted offline batch runs; token auth and daily quotas stay on.

## [1.9.8] — 2026-11-23

### Added

- Real Kaggle dataset support. `kaggle` import unwraps the dataset file's `root`, reads `steps[*].action.actionString` for readable SAN moves, `info.stateHistory` for the board after every move, `observation.playerId` for the acting seat and `rewards` for the winner/draw.
- `melee match import-batch` imports a directory/glob of episodes, keeps going after individual failures and writes a per-file JSON report. The first 100 real `kaggle/chess-text-gameplay` episodes imported in one run: 100/100, 9,007 moves, 13 draws.
- Model reasoning from Kaggle `generate_returns[*].main_response` becomes `thought.delta`, so imported games show what the player was thinking at each move.
- `GET /matches/{id}/clips` now localizes clip titles and details with `?lang=` / `Accept-Language`; the watch-page player name no longer squeezes the status badge into a vertical column when a model name is long.

## [1.9.7] — 2026-11-23

### Added

- External episode import. `POST /matches/import-episode` and `melee match import-episode` accept `melee.episode/1`, Kaggle Game Arena episodes and TextArena `turns` snapshots; unmatched games such as chess or Go replay through the same watch/recap surface without re-running an engine.
- Imported episodes are replay-only: facts become melee events, `/state` projects the last public snapshot, and the original reason is preserved in `finalState.sourceReason` while the public reason stays localizable.
- `docs/EPISODES.md` documents the neutral schema, the Kaggle/TextArena adapters and the CLI/HTTP entry points; `examples/episodes/` carries runnable tic-tac-toe and Kaggle chess samples.

## [1.9.6] — 2026-11-22

### Changed

- Every legal move result now goes through `engine.base.legal_result()`; the three engines no longer rebuild `MoveResult(next_state, effects, public_state(...))` in each branch.
- Event-log construction, insertion and broadcast live in `EventLog._new_event()` / `_insert_event()` / `_notify()`; `append()` and `append_terminal()` share them instead of copying the row and retry tail.
- `db.open_db()` adds the missing connection lifecycle context manager; routes now close connections without hand-written `try/finally`.
- Card and render text wrapping share `textfit.wrap_text()`; display-width and newline handling are parameters rather than two loops.
- Watch timeline construction shares `makeTimeline()` between full build and incremental append.
- Match and season creation share `routes.common.validate_players()`; unsupported game, duplicate id and roster size are checked once.
- Demo rosters live in `scripts/_demo.py`; seed, screenshot, walkthrough and audit scripts stop maintaining four copies of the same names.

## [1.9.5] — 2026-11-22

### Changed

- Player agents no longer carry private redaction copies: `http_agent` and `llm` use `base.redact_sensitive_text`, and HTTP failure text goes through `agents/errors.py`.
- Request retries for every player agent now share `agents/retry.py`; budget checks, retryable status and linear backoff are defined once instead of three times.
- SSE and media-download authentication share `routes.common.ticket_principal()`: ticket first, Bearer fallback, same 401/403 translation.
- SSE and media tickets share one serializer reader in `auth.py`, with the media match binding as a parameter rather than a second copy of the expiry checks.
- BYOK and external-HTTP outbound validation share `player_specs._reject_internal()`.
- Poker helpers read "your card / your hand" through one `_own_value()` lookup; the card and hand readers no longer repeat the seat-index fallback.
- Read-only CLI commands share `_fetch()`, so token, language, timeout and non-200 handling are written once.

## [1.9.4] — 2026-11-22

### Changed

- One version source. `services/match/version.py` now feeds the API, CLI, A2A card and both packaging scripts; the A2A card (1.8.0) and installer (1.9.2) can no longer drift behind the release.
- One SQLite connection factory. The 23 direct `sqlite3.connect` sites and four private `_connect` helpers now go through `db.connect()`, so timeout, row factory and thread flags are explicit instead of per-module folklore.
- Language, clock and team labels have single homes: `language.py` (supported languages, fallback, `Accept-Language`), `clock.py` (UTC ISO timestamps), `teams.py` (reference keys and Chinese labels, including dynamic `teamN`).
- The three engines share `base.ensure_turn()`; Connect Four's column parser lives in `engine/connect_four.py`, and the archive list/detail queries share one event-column subquery.
- Media font loading moved to `font.py`, and the share-card / social-preview color palette to `palette.py`; neither script re-declares the light-theme colors.
- Front-end share, error bar and page bootstrap live in `ui.js`; the five pages no longer copy the same startup sequence.
- Demo and gate scripts share `scripts/_harness.py` (free port, health wait, JSON client, browser launch) instead of seven local copies.
- The "no legal moves" observation rule lives in `engine/observations.py`; the adapter and scripted player no longer keep two copies.
- Clip ticket fallback is one `api.clipTicket()` helper; tests share `support.wait_job()` / `support.wait_ended()`.

## [1.9.3] — 2026-11-22

### Added

- Response compression for JSON and HTML (gzip above 1 KB). SSE is deliberately excluded, so live matches still arrive event by event instead of in buffered chunks.
- The watch page now paints from the most recent window of the event log instead of waiting for the whole match. The remaining events stream in from the window's last `seq`; long matches no longer open on an empty stage.

### Changed

- Player and season demo data can be seeded in English or Chinese, and the walkthrough recorder follows the same switch. Screenshots and video no longer mix languages.
- Documentation is English-first. Every core document carries an `English | 简体中文` switch at the top; the Chinese set lives in `docs/zh-CN/`.

### Fixed

- `docs/` no longer mixes current guides with old audit reports. Historical reviews moved to `docs/archive/` and are clearly marked as point-in-time records.

## [1.9.2] — 2026-11-08

### Added

- Webhook delivery log: every attempt stored with status, HTTP code, attempt count, readable error and a payload digest. Bounded to the latest 500 rows and 30 days.
- `GET /webhooks/deliveries` and `POST /webhooks/redispatch`; admin table with a retry button; CLI `melee webhooks --redispatch`.

### Fixed

- Webhook tests no longer share receiver state across cases; the receiver thread is joined and cleared on teardown.

## [1.9.1] — 2026-11-08

### Fixed

- Oversized request bodies return a readable JSON 413 instead of a reset connection.
- Imports are atomic: validate everything, then write in one transaction. Errors name the offending element.
- SSE reconnect backfill loses no events; event pagination is pushed down to SQL; migrations refuse to open a newer database.

## [1.9.0] — 2026-11-07

### Added

- Light studio theme is the default; dark is a toggle. Contrast gate covers both themes.
- Idempotent match creation via `Idempotency-Key`; rate-limit headers on 200 and 429.
- Secure matches can be replayed from their log even when the seed is not published.

## Earlier releases

| Line | Theme | Where to read |
|---|---|---|
| 1.8.x | CLI, packaged exe, admin console, agent harness | [Chinese archive](docs/zh-CN/CHANGELOG.md) |
| 1.7.x | Bilingual interface and language-neutral event narration | [Chinese archive](docs/zh-CN/CHANGELOG.md) |
| 1.6.x | Player capability surface, turn wall clock, credential references | [Chinese archive](docs/zh-CN/CHANGELOG.md) |
| 1.5.x | Multi-team Codenames, fairness audit, leak and deadlock fixes | [Chinese archive](docs/zh-CN/CHANGELOG.md) |
| 1.4.x | Event visibility, highlight templates, twelve game types | [Chinese archive](docs/zh-CN/CHANGELOG.md) |
| 1.3.x | Event log as the single source of truth, SSE resume, share card | [Chinese archive](docs/zh-CN/CHANGELOG.md) |
| 1.0–1.2 | First broadcast pipeline and replay | [Chinese archive](docs/zh-CN/CHANGELOG.md) |

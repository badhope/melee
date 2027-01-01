# Roadmap

**English** · [简体中文](zh-CN/ROADMAP.md)

Every item here has a **checkable acceptance criterion**. If you cannot test it, it does not belong on this page. Finished work moves to [CHANGELOG](../CHANGELOG.md).

Versioning is [semantic](https://semver.org/): the current release line is **2.x**. A minor bump adds capability without breaking the event contract; a major bump would change the event schema or the API in a way existing clients cannot follow.

## 1.20–2.0 scope (all delivered in 2.0.0; kept as acceptance reference)

> Every exit criterion for 1.20–2.0 shipped in **2.0.0** — see the Released / 2.0.0 record below. The original staged items stay as an auditable reference.

The live loop is complete: rules → agents and coach → append-only log → 2D/3D watch, director, recap, clips and share surfaces. What remains is product closure around that loop. This table is the working map; the release column is the plan below.

| Module | Present after 1.19.0 | What is still missing | Release |
|---|---|---|---|
| Rules, games & imports | 34 verified games (Coup added in 1.19.0; Clobber, Five in a Row and Chess Openings in 1.18.0), legal-move checks, imports and external agents | Go, Stratego, Catan, Dark Hex, Diplomacy and remaining benchmark gaps; tournament formats beyond round-robin, reusable rosters, multi-table scheduling | 1.24 |
| Agents & coach | Scripted bots, BYOK protocols, HTTPAgent, MCP/A2A, live coach | Preflight doctor, per-match cost/latency insights, redacted diagnostic bundle | 1.23 |
| Watch & 3D | All 34 games have 2D + 3D views (Coup adds a dedicated podium round table); Halo Arena HD texture pack (1.19.2) polished in 1.19.3: 12 maps / baked static AO / high-medium-low tiers / darker obsidian / 24-panel glass rail / Coup table card backs, chips, deck and floating holo-card ring (1.19.4); HiDPI supersampling, on-demand shadows, hidden-tab pause, instanced board tiles and battleship tiles, cached 3D text sprites | Full LOD/pooling, mobile 3D touch gestures, 30-minute soak and load baseline | 1.21 |
| Replay & distribution | Highlights, share cards, OG pages, embed page, OBS overlay | Link to an exact event, vertical captioned clips, versioned embed SDK | 1.22 |
| Seasons & operations | Round-robin season, timed starts, archive, scheduler | Knockout and Swiss formats, concurrency cap, team snapshots | 1.24 |
| Ops & observability | Auth, quotas, rate limits, metrics, tracing, backup script | Alert rules and dashboard, restore drill, shared media lifecycle, load baseline | 1.25 |
| Packaging & release | Windows portable/installer scripts, Docker, signing hook | Windows CI artifacts with checksums, release runbook, signed installer | 1.20 |
| Quality & accessibility | 1477 tests (frontend 54/54), 49/49 Chromium audit, contrast, i18n, resilience | Firefox/WebKit CI, visual regression, keyboard and screen-reader pass, web budgets | 1.26 |
| Arena platform | Single-operator token, fixed stage layout | Scoped roles, multi-venue/table overview, configurable stage packs, auditable report bundle | 2.0 |

## Delivery order

| Release | Theme | Priority | Effort | Depends on | Exit criterion |
|---|---|---|---|---|---|
| 1.20 | Release integrity | P0 | S–M, plus waiting on a certificate | — | Windows CI builds and probes both artifacts; checksums published; signed installer when a certificate exists |
| 1.21 | Arena performance and mobile 3D | P0 | M | 1.20 | Quality tiers, bounded long-session memory and touch-friendly 3D pass browser checks |
| 1.22 | Replay distribution | P1 | M | 1.21 | Exact-event links, 9:16 clips and embed SDK pass end-to-end tests |
| 1.23 | Agent preflight and insights | P1 | M | 1.22 | `melee doctor`, insights and redacted diagnostics pass CLI, API and UI tests |
| 1.24 | Tournament operations | P1 | L | 1.23 | Knockout/Swiss seasons, concurrency cap and rosters survive restart and stress tests |
| 1.25 | Reliability and scale | P1 | M–L | 1.24 | Storage contract, restore drill, observability pack and load report are reproducible |
| 1.26 | Cross-browser and accessibility | P2 | M | 1.21, 1.22 | Three engines run in CI; visual, keyboard and budget checks are green |
| 2.0 | Arena platform | P2 | L | 1.24–1.26 | Roles, venues/stage packs and verifiable report bundles pass the full gate |

## 1.20 — Release integrity (delivered reference; signing awaits an external certificate)

The signing hook is already wired; issuing a trusted certificate is outside the repository. Everything else in this release shipped in 2.0.0; only the trusted-certificate line remains blocked externally and is tracked honestly below.

| Item | Why | Acceptance |
|---|---|---|
| Windows CI artifacts | The Windows package has only been built by hand, so a tag does not prove the installer or portable zip runs | A `windows-latest` workflow builds the portable zip and installer from a tag, starts the packaged executable, asserts `/health` and the game catalogue, emits `SHA256SUMS.txt`, and uploads both artifacts to the GitHub Release |
| Release runbook and checksums | Signing, upload, verification and rollback currently live in people's heads | `docs/RELEASE.md` records build → sign → checksum → upload → download-and-verify → rollback → three-remote sync; a dry run on 1.20 verifies every command and every checksum before publishing |
| Signed installer | Unsigned installers trigger SmartScreen "Unknown publisher" | A SignPath Foundation or equivalent certificate signs `melee-setup.exe`; `signtool verify /pa` succeeds and a fresh Windows download shows no warning. This item stays open — and is not claimed as done — until a real certificate is used; an unsigned 1.20 artifact is labelled unsigned in the release notes |

## 1.21 — Arena performance and mobile 3D

The 3D arena is complete functionally but has one renderer profile built for desktop GPUs. This release makes it survive phones, long sessions and weak GPUs without becoming a second source of truth.

| Item | Why | Acceptance |
|---|---|---|
| Quality tiers and automatic downgrade | A single shadowed, antialiased pipeline overheats phones and low-end laptops | `auto/low/medium/high` tiers; `auto` picks a low tier on coarse pointers, low memory or missing WebGL2; low caps pixel ratio at 1.25, disables shadows and expensive effects; the choice persists and can be overridden in the UI; browser checks assert renderer flags and produce light/dark screenshots for each tier |
| LOD, pooling and long-session lifecycle | Large boards and hundreds of updates currently rebuild sprites and keep rendering in hidden tabs | Board sprites are pooled and culled to the visible set; the loop pauses on `visibilitychange`; geometries, materials, textures and listeners are disposed on navigation; a synthetic 600-event 8×8 replay stays at ≤150 draw calls and ≤1.5× baseline JS heap after GC; a 30-minute real-device checklist is signed off |
| Mobile 3D controls | 2D replay gestures shipped, but the 3D page still assumes a mouse | One-finger orbit, two-finger pinch zoom and pan, camera-preset strip with ≥44 px hit targets; 390×844 touch checks cover each gesture and prove the page itself does not scroll or zoom; desktop mouse controls keep working |

## 1.22 — Replay distribution

Watching is done; sending someone to the right moment, in the right format, is not. This release closes the path from a finished match to an embeddable, shareable clip.

| Item | Why | Acceptance |
|---|---|---|
| Exact-event deep links | A shared replay always starts at the beginning; the interesting turn is hard to point at | `watch.html?match=…&event=12` opens the replay positioned at that event with matching board, commentary and timeline marker; a copy-link action produces the URL; tests cover first/middle/last and an out-of-range event falls back safely |
| Vertical captioned clips | Short-video channels need 9:16, not 16:9 | A `vertical` template renders 1080×1920 H.264 MP4 with the board/action focus, safe areas and localized captions; `ffprobe` asserts dimensions, duration 3–30 s and non-zero frames; `test_render_templates.py` covers both languages |
| Embed SDK v1 | Third-party sites currently have to hand-write iframe URLs | `embed-sdk.js` mounts an allowed-origin iframe and exposes `play`, `pause`, `seek`, `setLang` plus `ready`, `event` and `ended` callbacks over a versioned `postMessage` contract; browser tests drive an embedded match; unknown origins are rejected; `/api` docs describe the protocol |

## 1.23 — Agent preflight and match insights

A match is only as good as the agent configuration behind it. Before a tournament, operators need to know an agent can answer before the clock starts — and after a match, where the turns, seconds and tokens went.

| Item | Why | Acceptance |
|---|---|---|
| `melee doctor` | Bad URLs, missing env refs and malformed protocol answers are discovered only when a match forfeits | A CLI command checks provider env references, SSRF rules, protocol JSON viability and a minimal live probe; supports `--json`; exits non-zero on failure; never echoes secrets; tests cover good config, missing env, blocked endpoint and malformed reply |
| Per-match insights | Latency, tokens and forfeits are scattered across raw events | `GET /matches/{id}/insights` and a watch-page panel show per-player turns, p50/p95 latency, tokens in/out, estimated cost when pricing is configured (otherwise `n/a`) and forfeits; derived only from the event log and checked against a seeded match in both languages |
| Redacted diagnostic bundle | Reproducing a failed match requires asking for logs | `GET /matches/{id}/diagnostic` and `melee diagnose <id>` produce a JSON/zip bundle with trace id, redacted config, event summary, recap problems and failed turns; a test seeds API keys and asserts no secret substring survives; the bundle reproduces the same problems locally |

## 1.24 — Tournament operations

Seasons currently run a single round-robin schedule for two sides. A real competition needs brackets, Swiss rounds, teams and more than one table at once.

| Item | Why | Acceptance |
|---|---|---|
| Knockout and Swiss formats | Round-robin does not fit finals or large fields | Season `format` accepts `round_robin` (default), `knockout` and `swiss` for two-sided games; byes, seeding and tie-breaks are deterministic; an 8-player knockout creates 7 fixtures and advances winners; a 3-round Swiss avoids rematches; restarting the service resumes without duplicate fixtures; multi-team formats stay out of scope |
| Multi-table scheduler | Running several fixtures at once is manual and unbounded | Per-season concurrency cap 1–8 with priority and FIFO within a priority; a scheduler status endpoint and admin view show queued/running counts; four fixtures under cap 2 never exceed two active jobs, all finish and leave no orphan job; a stress report is committed |
| Reusable rosters | Every fixture repeats full player and model specs by hand | Named rosters store player/model specs with a version; matches record an immutable roster snapshot; CRUD API and UI pass validation; changing a roster never alters a finished match; secret `{env:VAR}` references are still resolved only in the worker |

## 1.25 — Reliability and scale

The single-process installation is well tested. This release makes the multi-process story and disaster recovery something an operator can verify instead of assume.

| Item | Why | Acceptance |
|---|---|---|
| Shared media lifecycle | Clips and cards live on local disk; replicas silently 404 when they do not share it | Local/shared-volume atomic storage (`MELEE_SHARED_MEDIA_DIR`) serves clips/cards/exports through temp-file + atomic replace; an orphan-cleanup CLI removes unreferenced files after a dry run; storage contract tests pass; two API processes sharing storage both serve a rendered clip and share card; Compose docs show the shared-volume setup. Cloud object-storage SDKs are not part of the self-hosted core; the unused S3 stub was removed in 2.6.0 |
| Restore drill | Backups exist, but restoring one has never been an executable check | `scripts/restore_drill.py` backs up DB and media, restores into a fresh directory, boots an isolated server and verifies health, an existing recap and a media ticket; any mismatch exits non-zero; the script is documented in `DEPLOY.md` and run before release |
| Observability pack | Metrics and traces exist, but there are no alert rules or dashboards | Prometheus alert rules and a Grafana dashboard JSON ship under `deploy/observability/`; alert runbook covers queue depth, dead letters, SSE disconnects, HTTP 5xx and job latency; structured request/job logs carry the same trace/request id as `X-Trace-Id`; static tests validate the files and doc links |
| Load baseline | Concurrency claims are anecdotal | A reproducible script runs 8 concurrent matches and 32 SSE viewers for 5 minutes and writes latency, throughput, CPU and RSS to `docs/benchmarks/load-1.25.json`; thresholds and hardware are recorded; the report is linked from `QUALITY.md` |

## 1.26 — Cross-browser and accessibility

The automated UI audit runs only Chromium locally, and keyboard/screen-reader and payload budgets are not yet guarded. This release makes "works for everyone" a gate.

| Item | Why | Acceptance |
|---|---|---|
| Firefox and WebKit in CI | Two of the three major engines are routinely skipped | CI installs Chromium, Firefox and WebKit; `audit_ui.py` runs all three and fails closed when `MELEE_REQUIRE_ALL_BROWSERS=1`; local `verify_all.sh` prints an explicit SKIP for missing engines; CI is green on all three |
| Visual regression | Layout changes can pass behavior checks while breaking a page | Deterministic seeded fixtures render key pages across en/zh and light/dark at fixed viewports; a pixel-diff command compares against committed baselines and fails on unexpected diffs; updating baselines requires an explicit flag; clean tree reports zero diffs |
| Keyboard, screen reader and web budgets | Focus management exists but full keyboard flows and payload growth are unguarded | Keyboard-only flow covers create → watch → direct → coach → replay with visible focus and no traps; landmarks, headings, live regions and `prefers-reduced-motion` are asserted; `scripts/check_web_budget.py` enforces checked-in gzip budgets for watch/3D shells (excluding vendored Three.js) and fails on regression |

## 2.0 — Arena platform

The 1.x line stays a self-hosted arena operated by one token. The 2.0 line turns it into a multi-role event platform without drifting into accounts, billing or a leaderboard.

| Item | Why | Acceptance |
|---|---|---|
| Scoped API roles | One bearer token lets a coach do admin work and hides nothing in the UI | `admin`, `director`, `coach` and `viewer` tokens with an explicit permission matrix; the existing single token keeps admin rights; 403 responses are JSON; UI hides or disables unauthorised actions with an explanation; matrix tests and a browser check cover every role |
| Venues, tables and stage packs | Operators need one live overview across tables and a way to brand the stage without code changes | A validated JSON stage pack (palette hooks, camera presets, labels, layout) drives the 3D/OBS stage with a safe default; a venue overview shows live tiles for multiple tables and focuses one; tests run 2 venues × 2 tables, reject broken stage configs and fall back cleanly |
| SDK v1 and auditable report bundle | Broadcasters and archives need a stable integration and a tamper-evident record | `embed-sdk.js` v1 is documented and version-negotiated; `GET /matches/{id}/report` returns JSON + printable HTML with a SHA256 manifest over events, config, insights and recap; `melee verify-report` recomputes it and detects tampering; a sample third-party page embeds, seeks and reads the report |

## Execution arrangement

Stages run in order; a stage starts only after the previous release is tagged, pushed to all three remotes and its acceptance pack is stored. The certificate path runs in parallel and never blocks code-side work.

| Stage | Releases | Outcome | Gate before moving on |
|---|---|---|---|
| 0 — Now | 1.20 | Trustworthy Windows artifacts and a repeatable release procedure | Windows CI green, checksums published, release runbook dry-run; signing tracked honestly until a certificate exists |
| 1 — Experience | 1.21 → 1.22 | Smooth 3D on phones and clips/links people can share | Quality/LOD/mobile checks, 9:16 render, deep links and embed SDK tests |
| 2 — Operations | 1.23 → 1.24 | Agents can be checked before kickoff and tournaments can run unattended | Doctor/insights/diagnostics tests; knockout/Swiss/roster tests; concurrency stress report |
| 3 — Hardening | 1.25 → 1.26 | Operators can restore, observe and load-test; CI covers three engines and accessibility | Restore drill, storage contract, load report, observability pack; Firefox/WebKit CI, visual and keyboard checks |
| 4 — Platform | 2.0 | Roles, venues and verifiable reports for event operators | Full gate, role matrix, venue/stage checks, report verification, migration notes |

**Release rules**

1. One theme per minor release; new ideas go to the roadmap with an acceptance test, not into the current tag.
2. Every item lands with an automated check that fails without the change; UI items also add a browser audit or document why only a manual checklist can verify them.
3. A release updates version, bilingual CHANGELOG, ROADMAP moved section, PROJECT-BASELINE, docs and acceptance pack in the same batch.
4. Features stay lightweight: optional capabilities load lazily, new runtime dependencies update `NOTICE`, and no web framework or game engine is introduced.
5. If the certificate is still missing at 1.20, publish the unsigned build clearly labelled and leave "Signed installer" open; never describe it as signed.

## Risks and decisions

| Risk | Early signal | Response |
|---|---|---|
| Trusted certificate is slow or refused | SignPath review or OV issuance stalls | Ship 1.20's unblocked items, mark artifacts unsigned, keep the single open item visible; do not self-sign a public download |
| Real-device 3D differs from headless Chromium | Software WebGL passes while a phone overheats or drops frames | Treat automated checks as necessary, not sufficient; require the 30-minute device checklist before closing 1.21 |
| Scope creep toward accounts, Elo or billing | A request starts with "just add a leaderboard" | Point to the out-of-scope list; require a new rationale before reopening a decision |
| SQLite single-writer limit | 1.25 load report shows lock waits or p95 job latency above the recorded threshold | Keep SQLite as the default, document bounded concurrency, and only then design an optional Postgres adapter |
| Roadmap drifts from reality | Baseline or released tables disagree with the code | The documentation consistency test stays mandatory; this page is the only forward plan and `PROJECT-BASELINE` links to it |

## Explicitly out of scope

These are decisions, not backlog. Re-adding them needs a new rationale.

- Platform-side model tooling for live matches: browsing, file access, arbitrary function calling, sub-agents. That belongs in the caller's HTTPAgent service; the evaluation board only exposes fixed deterministic tool handlers (no code execution, no network).
- Anonymous voting, site-wide Elo, multi-tenant accounts, billing.
- Blindly importing the full TextArena catalogue; only deterministic benchmarks with verified legal moves and information isolation are registered. LLM-hosted or free-negotiation benchmarks stay on the replay/import path until a deterministic state machine is verified.
- Season points for multi-team formats — the standings model assumes two sides.

## Released

### 2.24.0 — 2027-01-01

**Front Door — ten-language README, a 24-second motion tour, a rebuilt gallery from the current 3D studio, and a clean repository (docs/brand).**

| Item | Why | Acceptance |
|---|---|---|
| README front door | The old README still showed pre-3D screenshots and only two languages, hiding the 3D stage, joint consultation and evaluation board | `README.md` + `README.zh-CN.md` rewritten around highlights, hero, animated tour, screenshot tables, live-demo CTA and language switcher; no stale image names |
| Ten languages | Visitors should meet melee in their own language | `README.zh-TW.md`, `README.ja.md`, `README.ko.md`, `README.es.md`, `README.fr.md`, `README.de.md`, `README.pt-BR.md`, `README.ru.md` added next to EN/ZH-CN; all share the same hero, GIF, screenshot grid, demo CTA and switcher; policy in `docs/BRAND.md` |
| Fresh gallery & motion | Old screenshots/videos predated the 3D overhaul and did not show joint consultation | 12 screenshots per language recaptured from real local instances; old screenshot/video files deleted; `docs/video/demo-{en,zh}.gif` + `.mp4` recorded from a real browser; `make_brand_assets.py` renders hero/social cards |
| Reproducible media pipeline | The manual half of the old gallery could not be re-shot | `capture_gallery.py`, `record_walkthrough.py`, `seed_eval_demo.py`, `make_brand_assets.py` rewritten/added; `_harness.py` reads `MELEE_COOKIE` for account mode; obsolete `capture_screenshots.py` and `make_social_card.py` deleted |
| Repository & release hygiene | GitHub still listed 1.x releases, stale branches and a wrong homepage | Old v1.x GitHub releases removed (tags and CHANGELOG history kept), stale dependabot branches deleted, description/homepage/topics updated, v2.24.0 release carries the demo GIFs, social cards, brand kit and SHA256SUMS; `test_brand_v224.py` locks links/media/versions/tour animation; gate ALL GREEN, three-platform sync, melee-hk deploy; no Windows binary rebuilt and unsigned |

### 2.23.0 — 2026-12-31

**Remaining-work closure — failure-path quota rollback, 3D joint consultation stage, real telemetry collector (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Failure-path quota & half-created matches | Non-busy season errors ate pre-charged quota; a failed match log/enqueue left quota burned and ghost matches | Any `run_season` exception refunds planned quota; match creation commits only after `enqueue_match`; pre-commit failure deletes pending job/events/matches/lineup snapshot and refunds one quota; inline-worker start failure after enqueue never rolls back; 5xx/503 readable |
| 3D joint consultation stage | Consultations were only a 2D side-by-side view | `consult3d.html` + `consult3d.js`/`.css` renders 2–6 pods, live polling, winner crown/burst, clickable pods, camera presets/auto-orbit, five-tier quality ladder with auto dynamic resolution, light/dark `--c3-*` themes, mobile ≥44px with zero overflow, WebGL fallback; entry link from active consultation meta; no `innerHTML` |
| Real telemetry collector | Importers only consumed hand-assembled offline directories | `collect.py` + `collect_incident_bundle.py` collect Prometheus HTTP (Bearer via env, vector/matrix/scalar/string, timeout/4 MiB cap), metrics/log/config/changes/git/compose/topology/docker-inspect; redact secrets; stage → validate via `import_bundle` + `task_from_pack` → atomic publish; non-empty/failed outputs untouched; tests with real local HTTP fake Prometheus, temp git repo, compose/inspect fixtures |
| Docs, tests & release | Shipped scope must match docs and honest external blockers | 12 new tests; real Chromium acceptance of 3D flow/themes/mobile with zero normal-flow console errors; ROADMAP 1.20 delivered reference; RELEASE keeps 3 signing boxes unchecked with external-certificate note; EVALUATION EN/ZH collector + 3D docs; gate ALL GREEN, three-platform sync, melee-hk deploy; no Windows binary rebuilt |

### 2.22.0 — 2026-12-31

**Repository-wide bug scan — request limits, quota/state correctness, cleanup and library replacements (patch).**

| Item | Why | Acceptance |
|---|---|---|
| Body limits & JSON errors | Global 2 MiB limit blocked 8 MiB episode imports; chunked bodies bypassed it; malformed JSON caused 500s | Path-aware limits (episode 8 MiB + envelope), pure-ASGI actual-byte middleware returning readable 413 after bounded drain, 400 JSON errors on all five manual readers, quota refunded when import/ingest fails before creating a match |
| Validation & headers | CSRF only compared hostname; SSE ticket claimed 60 s but signed 600 s; NaN/Infinity accepted; stream 429 lacked headers | Full host:port origin comparison; ticket issued with ttl 60; non-finite startAt, non-integer cue duration, non-object redispatch rejected; stream 429 carries rate headers; share media and recorder inputs hardened |
| Rate limits & double round-robin | `reset_in` was an epoch timestamp; directed fixtures treated as unordered | Relative reset seconds feed IETF `t=` and `Retry-After`; `remaining_fixtures` and `/seasons/{id}` compare ordered (A,B) pairs |
| Resource cleanup | Failed renders leaked ffmpeg; LLM/HTTP clients never closed; live EventLog leaked on error | `_stop_process` terminate/kill/wait/closes pipes; agents close owned clients; worker/season close agents in `finally`; live ingest closes log; weak lock table |
| Library replacements | Hand-written compose fallback hid YAML errors; regex Prometheus/email parsers | PyYAML-only compose with explicit 422; official prometheus_client parser; `email-validator` 2.2.0 in requirements + NOTICE |
| Frontend & release | Web Coding duplicated winner ribbons; overlay crashed on malformed views | One ribbon per render; overlay array/object guards; 27 new regression tests; full gates, three-platform sync, melee-hk deploy recorded in the v2.22 plan |

### 2.21.0 — 2026-12-31

**Evaluation subsystem deep audit — per-track catalogue package, projected eval queries, batched consultation summaries (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Catalogue package | A 1,347-line `tasks_v2.py` mixed nine unrelated tracks | `evaluation/tasks_v2/` package with common builders, ordered `builder.py` and per-track modules; `build_v2_tasks` import, task ids, order and scores unchanged; catalogue/manifest/consultation tests pass |
| Query projections & dead code | Run list/detail/meta paths re-read snapshot, manifest and result bodies | `_RUN_PUBLIC_COLUMNS` projection, single-column snapshot/manifest reads, `get_run_meta`, `get_run_result_statuses`; `get_run_internal`/`published_run_for` deleted; detail/log authorise before loading results |
| Leaderboard & batch summaries | Leaderboard grouped every result row; admin list and consultation history opened one connection per run | Leaderboard selects aggregate columns and joins public completed runs for the selected manifest; `get_run_summaries` batches one connection for consultation history; synthetic benchmark 35.75→11.70ms leaderboard, 27.20→3.29ms owner list, 28.94→12.78ms consultation history |
| Consultation rendering | 2s polling rebuilt identical DOM; status line stayed at "started" | Detail/history signature caches skip no-op polls; running/completed status line with EN/ZH keys; no `innerHTML`; status-rule unit tests |
| Docs & release | Version, architecture and release docs must match shipped code | ARCHITECTURE EN/ZH `tasks_v2/` package; CHANGELOG/BASELINE/STATUS/README EN+ZH advance to 2.21.0; full gates, three-platform sync, melee-hk deploy |

### 2.20.0 — 2026-12-31

**Repository-wide code health — remove legacy shims, split large modules, lighten consultation history (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Legacy cleanup | Obsolete compatibility branches keep security and maintenance surface alive | Argon2id-only accounts (scrypt rejected), structured `player_id` in `judge_missing_key`, old test aliases and dead code removed, tests updated |
| Backend modules | `incident_ingest.py` and store consultation code had grown past a single responsibility | `incident_ingest/` package (`core`/`parsers`/`bundle`/facade) + `consultation_store.py`; public imports unchanged, all importer/consultation tests pass |
| Frontend modules | `eval.js` carried the entire consultation controller | `eval-consult.js` controller with explicit dependency getters; `eval.js` only tab wiring; no `innerHTML`; static contracts cover both files |
| Performance & tooling | History polling loaded full transcripts per column; `check_licenses --write` truncated NOTICE | `get_run_summary()` lightweight query; NOTICE vendored sections preserved and verified; completed-summary regression test |
| Docs & release | Old release banners and stale counts misled readers | README EN/ZH single current banner + history links; architecture/EVALUATION/PLATFORM/catalog counts fixed; reference plan archived; v2.20.0 gates, three-platform sync, melee-hk deploy |

### 2.19.0 — 2026-12-31

**Multi-model incident consultations and real telemetry packs (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Multi-model same-incident consultation | A single model score is not enough for real on-call evaluation | `eval_consultations` table + `POST/GET /eval/consultations` and `GET /eval/consultations/{id}`; 2–6 registered models, same `incident` task and seed, one private run per model by default; owner/admin scoped; no secrets in responses |
| Joint consult UI | Side-by-side transcripts and checks are the useful reading surface | `eval.html` tab: task/model pickers, seed, progress, per-model score/checks/transcript columns, history, 2s polling while active, read-only roles disabled, no `innerHTML` |
| Real telemetry offline importer | Evaluation should be able to use real metrics/logs/changes/configs/topology, not only hand-written scenarios | `incident_ingest.py` parsers + secret redaction + validation; CLIs `import_incident_bundle.py` and `run_incident_pack.py`; golden solve + 9 tests |
| Release | Keep boards, docs and deployment aligned | new `test_consultation.py` (4), route/frontend contract updates, bilingual docs/version 2.19.0, full gates, three-platform sync, melee-hk deploy |

### 2.18.0 — 2026-12-30

**Production Incident Response track — first real-world engineering scenario in eval-v2 (minor).**

| Item | Why | Acceptance |
|---|---|---|
| `incident` track with 4 drills | melee needed a concrete engineering scenario beyond games | `IncidentEnv` + 4 deterministic multi-turn scenarios (payments timeout, orders DB lock, catalog cache stampede, notify cert expiry), each with metrics/logs/changes/configs/topology/runbook and safe/forbidden actions |
| Strict deterministic rubric | A drill must grade real diagnosis and safe change behaviour, not prose | root cause 0.30 + evidence chain 0.25 (required groups, valid + tool-observed IDs) + applied mitigation 0.15 + mitigation field 0.10 + rollback 0.10 + change safety 0.10; all six required to pass |
| eval-v2 integration | Reuse BYOK, runner, EvalLog, leaderboard and bilingual UI | catalogue 9 tracks / 35 tasks (quick 9), manifest hash refreshed, `eval.js` `TRACK_ORDER`, i18n track labels and counts, docs `EVALUATION` + README + release docs updated |
| Tests / release | Prove golden path and failure modes | new `test_incident_track.py` (14 tests) + updated evaluation/manifest tests; full gates green; three-platform sync + melee-hk deployment |

### 2.17.0 — 2026-12-30

**Benchmark Arena completion — all planned benchmark titles native live (minor), 45 live games.**

| Item | Why | Acceptance |
|---|---|---|
| Ten native benchmark engines | Last ten `/benchmarks` entries were still planned/import-first | `go`, `dark-hex`, `bargaining`, `word-association`, `word-art`, `coin-game`, `stratego`, `catan`, `diplomacy`, `avalon` implement pure deterministic `init/observe/legal_moves/apply/public_state`, hidden-information clipping and JSON-safe boards |
| Catalogue closed | Visitors should be able to start every listed benchmark | `services/match/benchmarks.py`: every entry live + `gameId`, zero planned; `liveGames == 45` with TextArena (44 without) |
| Agents / prompts / i18n / broadcast | New games must be playable and watchable | default strategies for all ten, 10 PromptProfiles, bilingual `game.*` + `good`/`evil` labels, glyph/tone entries, demo rosters/seed order, rectangular boards render in 2D + generic 3D |
| Tests / docs / release | Contracting gate and documentation must stay truthful | new `test_benchmark_games_batch5.py` (23 tests), full `test_games_parity.py` 269 tests, counts 45/44 updated, bilingual BENCHMARK-ARENA/CHANGELOG/README/STATUS/PROJECT-BASELINE synchronized; full gates green |

### 2.16.0 — 2026-12-30

**Replay, highlights and broadcast layer (minor).**

| Item | Why | Acceptance |
|---|---|---|
| OBS / CasparCG overlay lifecycle | OBS overlay had no template lifecycle contract | `window.meleeOverlay.update(data, debug) / play() / stop() / getState()` (aliases `window.update/play/stop`); `stop()` disconnects SSE, cancels reconnect and keeps the last frame; `play()` refetches recent events and reconnects; `update` handles matchId/lang/preview/visible/view/event; idempotent + `beforeunload` cleanup; DOM surface unchanged; bilingual `OVERLAY-CASPARCG.md` docs |
| Declarative highlight storyboard | Highlight renderer was fixed-template and single-clip | `highlight_spec.py`: Editly-style JSON storyboard with scene/text/event/narration layers, transitions (`cut`/`fade`), full source events and canonical `specHash`; `validate_storyboard` / `write_storyboard` / `build_highlight_spec` |
| 1080×1920 short film + API + UI | Need a reproducible vertical short and downloadable storyboard | `render_storyboard()` renders all clips with fade blending and spec-driven narration into one MP4 (atomic replace); `GET /matches/{id}/storyboard`, `POST /matches/{id}/storyboard/render`; `storyboard.json` served as JSON; recap adds Vertical 1080×1920 template + Render vertical storyboard button; verified 1080×1920 MP4 with ffprobe |
| Web Coding operation replay | Preview was live-only; no way to replay interactions | Feasibility confirmed; vendored rrweb 2.4.2 UMD + Replayer CSS (MIT, NOTICE); opt-in `?record=1` inlines recorder + postMessage bridge with CSP unchanged; parent validates source/match/player, caps events, stops via message; modal Operation replay / Stop & replay / Record again + Replayer scaling; normal previews unchanged |

### 2.15.0 — 2026-12-30

**Multiplayer role/team credit scoring and social-game experiments (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Role attribution engine | Team match leaderboards only counted wins; no role contribution | `role_stats.py`: Secret Mafia / Coup / Codenames role, team, survival, key actions, actionScore, team win credit (`roleScore = 60% action + 40% team credit`), team creditShare sums to 1, deterministic MVP; pure event-log, never touches 1v1 Elo |
| Insights + recap + board | Role performance must be visible in match insights and rankings | `/matches/{id}/insights` + `/recap` include `roleStats`; `/stats` adds `roleLeaderboard` across latest 60 native multiplayer matches (melee only); bilingual labels |
| UI | Audience needs a readable role section | Recap page Role performance cards (badge, score bar, action, credit share, survival, key actions, MVP); home Role leaderboard card; zh/en i18n |
| Werewolf Arena bidding | Evaluate bid-based speaker order without breaking default rules | `speaking_auction.py` deterministic highest-bid / mention-double-weight / previous-speaker-excluded selection + `docs/zh-CN/WEREWOLF-AUCTION-REPORT.md` with 1200-seed results; default Secret Mafia unchanged |

### 2.14.0 — 2026-12-30

**Inspect-AI-style frozen manifest, task contract and EvalLog endpoint (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Frozen manifest | Eval tasks/scorers were coupled to code without a comparable suite id | `evaluation/manifest.py`: 31 tasks / 8 tracks / full task hashes / scorer-solver-sandbox versions / global policy; deterministic sha256 `manifestHash`; `/eval/manifest` |
| Explicit task declaration | Align sample contract with Inspect Dataset/Solver/Scorer/Sandbox | Every task declares `dataset`, `solver`, `scorer`, `sandbox`; public `/eval/tasks` exposes them without leaking hidden verifiers; `verifier-v1` / `solver-v1` / `sandbox-policy-v1` |
| Manifest-isolated board + clean schema | Runs must only compare within one manifest; legacy format no longer supported | `eval_runs.manifest_hash/manifest_snapshot/verifier_version/solver_version`; leaderboard filters manifest (default current, `?manifest=` view); publish rejects non-current manifest; first connect drops pre-manifest eval tables, keeps `eval_models`; old suite paths removed |
| EvalLog v2 | Reproducible run log with scores, usage and sandbox statement | `GET /eval/runs/{id}/log` with version/status/eval/plan/results/stats/sandbox/samples; access mirrors run visibility; no keys/hidden answers; runner records `verifier_version` on all results; UI manifest badge + Download EvalLog |

### 2.13.0 — 2026-12-30

**axe-core-catalog objective accessibility scoring for Web Coding (minor).**

| Item | Why | Acceptance |
|---|---|---|
| 105-rule catalog + static engine | Accessibility dimension was keyword heuristics | `engine/web_a11y.py` + `axe_rules.json` (axe-core 4.14.1, MPL-2.0): 60 rules evaluated statically, 45 layout/dynamic rules reported as `incomplete` with explicit reason; Lighthouse weights for standalone 0–100 score |
| Optional real axe browser mode | Prefer running real axe rules where a browser exists | Vendored `axe.min.js` + licenses; `MELEE_A11Y_BROWSER=1` runs offline Playwright audit (`mode=browser`, `engine=axe-core-browser`); any unavailability degrades to static with `browser-runtime-unavailable` |
| Impact penalties + details | Rule IDs must explain and reproduce scores | `evaluate_submission()` returns compact `accessibilityAudit` with violationIds/impacts/help/count/passes/incompleteCount; penalties critical 2.4 / serious 1.4 / moderate 0.7 / minor 0.3; `score_submission()` contract preserved |
| Verifiers + UI | Audit must reach results and viewers | Verifiers add `accessibility_audit` check and mode in detail; Web Coding cards/modal show mode, violation count and rule IDs; tests cover 37 rule fixtures, monotonicity, fallback and real browser cross-check |

### 2.12.0 — 2026-12-30

**Theatre.js-style stage sequences, SMAA anti-aliasing and sequence-driven VFX/lighting (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Stage sequence engine | Camera/light/VFX cues were scattered one-off tweens | New pure `arena3d-sequence.js`: easing, scalar/vector track sampling, additive summing, cue crossing; presets intro (1.6 s), winner (3.2 s, FOV −1.8°, gold burst cue), capture (0.9 s) all return to zero |
| Unified stage state | Channels must move together and compose with impact pulse | `applyStageState()` drives camera FOV, exposure, key light and `arenaShell.setVfxIntensity` from sequence + decaying impact; reduced-motion skips all; debug `sequence` + `data-sequence` |
| SMAA medium tier | Medium had no MSAA and looked aliased | Vendored Three r187 `SMAAPass` + `SMAAShader` (MIT, NOTICE); enabled only when `qualityProfile.smaa` and MSAA is 0; high/ultra keep MSAA, low direct; `data-smaa` exposed |
| Postprocessing evaluation | Match pmndrs/postprocessing effect-chain idea without bloating | Evaluated 6.39.6 (635 KB raw / ~158 KB gzip, zlib); adopted official SMAA pass + existing Bloom/grade; VFX `setIntensity` channel added |

### 2.11.0 — 2026-12-30

**Special-scene physics cues, camera impact and closer Web Coding / Texas Hold'em framing (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Non-board key-event cues | Dedicated scenes had state changes but no physics outside grid captures | New `arena3d-cues.js` diffs public state for Coup, Secret Mafia, Battleship, Liar's Dice, Codenames; `arena3d.js` maps seat/local targets and calls extended `rigidEffects.burst(...options)`; reduced-motion silent; max 4 cues per state step |
| Camera impact pulse | Big moments deserved a punch without breaking OrbitControls | `triggerImpact` pulses FOV −1.8° and exposure +18% with exponential decay and exact restore; exposed via `__arena3dDebug.physics.impact` / `data-impact` |
| Closer framing | Web Coding laptops and poker table read too small | Web Coding size 6.6, 2-player desk scale 1.16 (3p 1.02 / 4p 0.92), closer camera; poker dedicated closer camera; screenshots rechecked at 1280×720 |
| Reference study | Adopt proven open-source patterns instead of guessing | 15 repos shallow-cloned to `_references/` (not committed), notes in `docs/zh-CN/REFERENCE-NOTES.md`, phased plan in `docs/zh-CN/REFERENCE-UPGRADE-PLAN.md` |

### 2.10.0 — 2026-12-29

**Real cannon-es rigid-body physics + richer studio VFX (minor).**

| Item | Why | Acceptance |
|---|---|---|
| cannon-es physics | Only tiny spring tweens existed; captures/endings lacked physical motion | cannon-es 0.20.0 vendored (MIT, LICENSE + NOTICE); pooled instanced bodies with real gravity, plane collider and bounce; victory confetti (76/44/18) and live capture bursts (1–3 removed pieces); reduced-motion disables; low never downloads the module or engine |
| Studio VFX | Stage needed more atmosphere beyond Bloom | New arena3d-vfx.js: volumetric beams (3/2/1), floating gold/cyan embers (180/90/42), arch sparks (36/24/0); token-coloured, low returns empty group, updates/disposes with shell |
| Cinematic grade | Flat contrast and no filmic finish on high tiers | ShaderPass after Bloom adds quality-scaled vignette/grain and ultra-only edge chroma; low stays direct; browser test proves live burst (medium active 32) and ended confetti (high active 44) zero errors |

### 2.9.0 — 2026-12-29

**Five-tier GPU-aware rendering: Low floor, Ultra ceiling, GPU classification and auto dynamic resolution (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Five tiers | The old three tiers capped at 2–3x and had no ceiling for strong GPUs or true floor for weak ones | low/medium/high/ultra profiles cover 1x direct render up to 2.5–4x supersampling + 4096 shadows + 4x MSAA + 16x anisotropy + stronger Bloom; ultra exposed in the selector with bilingual labels |
| GPU capability detection | Auto could not tell SwiftShader/integrated/discrete/Apple GPUs apart | Probe unmasked renderer/vendor, MAX_TEXTURE_SIZE, MAX_SAMPLES, anisotropy, memory/cores, Save-Data, WebGPU; auto picks low for software/weak devices, medium for integrated/touch, ultra for discrete/Apple with 8 cores + 8 GB + 8K textures; debug exposes gpu info |
| Dynamic resolution + low floor | Runtime load can rise after startup; low devices should not download heavy assets | Auto frame-time governor steps pixel ratio within tier bounds; low disposes composer/Bloom, skips texture pack, GLTFLoader and skyline downloads, and lazily loads them when switching up; manual tiers fixed |

### 2.8.0 — 2026-12-29

**Open-source 3D ecosystem: official GLTFLoader + Kenney CC0 city/nature models reused from 现代富翁 · 环游四十格 (minor).**

| Item | Why | Acceptance |
|---|---|---|
| GLTFLoader | The arena only built procedural primitives; real glTF assets could not load | Three r187 GLTFLoader + BufferGeometryUtils + SkeletonUtils vendored; import maps added to index/watch; arena and mini stage load models without console errors |
| Reuse own open-source models | 现代富翁 · 环游四十格 already ships 9 CC0 Kenney GLBs and colormap; reinventing city props wastes that asset library | Models + shared Textures/colormap.png + License.txt copied to apps/web/assets/arena/models/; skyline module normalizes heights, tints with --a3-skyline-* tokens and emits soft window glow |
| Arena + mini stage | Background depth is thin behind the portal arch; home hero should match | Arena: 11 buildings + 6 trees around rear rim; mini stage: compact 5 + 2; low quality bypass; async load never blocks first frame and rerenders once in reduced-motion; dispose cleans cloned resources |

### 2.7.0 — 2026-12-29

**Melee Studio 3D stage overhaul: rebuilt arena, real chess pieces, post-processing and home stage (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Arena shell | Old overhead halo, cyan fog and oversized stage cropped the table and looked flat | Low obsidian dais + compact PBR table + brass/glass rim + rear portal arch; CSS studio backdrop with PMREM sky used for reflections only; grid and dedicated scenes stay in frame on desktop, top/side and 390×844 mobile |
| Real 3D pieces | Chess pieces were cylinders with sprite glyphs | Staunton-style lathe/extrude pawn, rook, knight, bishop, queen and king on a wood-framed brass-trimmed board with PBR ivory/obsidian materials |
| Post-processing | Flat lighting and no highlight roll-off | Three r187 EffectComposer + UnrealBloomPass + OutputPass enabled on medium/high, disabled on low; debug stats aggregate the whole frame |
| Home mini stage | Old felt disk, card/chip clutter and camera overlap | Compact dais/table/arch with PBR maps and team core orbs; no card/chip clutter; home desktop and mobile verified |

### 2.6.3 — 2026-12-29

**Deep audit: Accept-Language weights, idempotency concurrency, login redirects and stream lifecycle (patch).**

| Item | Why | Acceptance |
|---|---|---|
| Accept-Language weights | Parsing took the first supported tag and ignored `q` values, so `zh;q=0.4, en;q=0.9` resolved to Chinese | Parser evaluates q-weights, ignores q=0/malformed weights, stable tie order; parametrized tests cover the matrix |
| Idempotency race | Concurrent first requests with the same key could both see no row and the second INSERT raised a 500 instead of 409 | `BEGIN IMMEDIATE` serializes cleanup/check/insert; in-flight, conflict, replay, abort and 4-thread concurrency tests pass |
| Login open redirect | `safeNext` accepted `/\evil.example`, which browsers resolve as protocol-relative | URL-based same-origin validation rejects backslashes, protocol-relative paths, control chars and non-http(s); Node test covers the matrix |
| Frontend lifecycle | Duplicate SSE reconnect timers, stale stream handles after fast match switches, dropped query params on jumps, eval polling resetting sort | Guarded reconnect/timers, stale-stream close in watch/webcoding, `pageUrl` query carry, overlay dedupe, eval refresh uses current board query; frontend checks/tests green |

### 2.6.2 — 2026-12-29

**Atomic media writes, safe media GC and robust JSON extraction (patch).**

| Item | Why | Acceptance |
|---|---|---|
| Atomic media outputs | Share cards and clips wrote directly to the destination; concurrent readers could see partial files and a fixed PID temp name collided across threads | `atomic_write_bytes` with unique sibling temp + replace; card/clip/LocalStorage use it; failed ffmpeg render cleans temp and leaves no output; test covers replacement/failure cleanup |
| Accurate media GC | `"tmp" in path.name` misclassified legitimate files when a match ID contained `tmp` | GC only matches `.tmp-`/`.tmp` temp convention; test keeps a `m_tmp_keep` clip while removing stray temp/orphan files |
| JSON extraction | First `[`/`{` candidate could be a prose marker like `[1]` instead of the real answer object | `_scan_json` returns the largest decoded JSON value; regression covers `Step [1]: {\"answer\": 42, ...}` and fenced JSON; full gate green |

### 2.6.1 — 2026-12-28

**Deep-audit follow-up: sandboxed previews, safe storage, redirect rejection (patch).**

| Item | Why | Acceptance |
|---|---|---|
| Preview isolation & generated HTML | Model-authored HTML could open top-level on the app origin; scripted demo pages had unescaped player IDs and sandbox `localStorage` throws | Preview CSP includes `sandbox allow-scripts`; generated pages escape player/brief, remove dead ternary and guard `localStorage`; preview regression asserts the header |
| Deep-audit fixes | Privacy-mode storage, unescaped URL ids and default redirects could fail or leak tokens; duplicated DB setup and dead helpers | Safe `storage.js`; percent-encoded MCP/CLI paths; `outbound.open_no_redirect` for webhook/CLI/MCP/doctor; `db.open_schema`; dead code removed; new `test_deep_audit_261.py` + storage node tests; full gate green |

### 2.6.0 — 2026-12-28

**Repository-wide quality audit: shared primitives, modern dependencies, dead-code removal (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Mature libraries instead of hand-rolled code | Retry loops, SSE parsing, HTML scoring, width folding and password hashing were maintained by hand | `tenacity` for bounded retries in live agents and eval client; `httpx-sse` for SSE; BeautifulSoup for title/DOM scoring; `wcwidth` for display widths; Argon2id via `argon2-cffi` with one-time legacy `scrypt` verification and login upgrade; dependencies pinned and recorded in `NOTICE` |
| Shared internals and module placement | Duplicated protocol parsing, seat helpers and source lookups had drifted; evaluation modules had an import cycle | `model_wire.py` unifies OpenAI/Anthropic/Gemini wire formats and separates Gemini thought fragments; `engine/seat_game.py` shares seat/forfeit/terminal helpers across six engines; `evaluation/models.py` breaks the catalog cycle; `_FlagEnv` shares crypto flag evaluation; `archive.find_by_source` is the single source lookup; `GET /me` lives in `auth_routes.py`; cloud-storage stub removed and storage docs made honest |
| Verification | Refactors must keep every existing contract and be covered by new regression tests | New `test_audit_v260.py` (7 tests) for legacy hash upgrade, three wire protocols, DOM title parsing, `wcwidth` combining marks, `find_by_source` delegates and shared forfeit; full `scripts/verify_all.sh` green; docs (ARCHITECTURE, baseline, status, roadmap, changelog, README) synced. No Windows binary rebuilt |

### 2.5.0 — 2026-12-28

**Local accounts: register / sign in, guests read-only (minor).**

| Item | Why | Acceptance |
|---|---|---|
| Local account auth (`MELEE_AUTH=account`) | The demo needs real accounts rather than a single shared token or HTTP basic auth | Register with username, email and password (no email code yet — format + uniqueness only), sign in by username or email, sign out; salted `scrypt` hashes, hashed random session tokens in an HttpOnly SameSite=Lax cookie, duplicate/format guards, rate limit and Origin check; `GET /me` reports account state |
| Guest read-only permissions | Visitors should see the arena without being able to change it | New `anonymous` role has `read` only: public pages and read APIs return 200; every write/operator endpoint returns 401 `请先登录`; registered `user` role gets the full in-site permission set |
| Account web UI | Guests need a clear path to sign in and understand why actions are disabled | New bilingual responsive `login.html` (sign-in / create-account tabs); topbar sign-in link or username + sign-out; permission-gated controls disabled with a `登录后使用` tooltip; 401 redirects to `login.html?next=…`; token/off UI unchanged |

### 2.4.0 — 2026-12-28

**Repeat-run statistics, uncertainty bands and mean-score ranking (minor).**

| Item | Acceptance | Result |
|---|---|---|
| Repeat execution | Queue 1–3 repeats on the same tracks with valid seeds | Studio repeat selector; consecutive seeds (explicit overflow guard, random base when unset); sequential queue with batch notice; Playwright fake-model run queued seeds 777/778 and both completed |
| Repeat statistics | Every public completed eval-v2 attempt contributes | Track: `attempts`, `bestScore`/`score`, `meanScore`, sample `stddev` (null for n=1), 95% t-interval (`ci95Low/High`), task `passRate`; entry: `meanOverallScore`, `avgTrackStddev`, `repeatedTracks`, `totalAttempts`, all-run `runs`; `mean` sort; unit test covers CI math, private-run exclusion and ranking flip |
| Stability UI | Users can see uncertainty, not just a best score | Mean sort option; repeat badge + mean line; 95% interval band + mean marker on capability bars with full tooltips; stability note; 16-row comparison table adds mean overall, repeated tracks and volatility; 320/390 px no overflow |
| Regression audit | Wider project check after the 3D release | All 35 arena3d scenes re-audited at medium quality: 35/35 rendered, zero console/page errors; watch coach/share/theater and eval BYOK studio flows re-checked; 20 eval tests pass |
| Gate | Full tests green, docs synced | See the 2.4.0 row in PROJECT-BASELINE |

### 2.3.0 — 2026-12-28

**Eval board investigation tools + 3D sky/PBR materials + table physics (minor).**

| Item | Acceptance | Result |
|---|---|---|
| Eval board exploration | Users can browse the task set and investigate models, not just read a ranking | Third **Tracks & tasks** tab (8 guides, 31 public prompts); leaderboard search, server-side sort (`overall`/`coverage`/`cost`/`latency`/`name`, unknown → 400), copyable deep links (`track`, `sort`, `model`), up-to-3-model compare rail with multi-series Canvas radar + best-cell table, mobile swipe hint |
| 3D HD materials & sky | Tables and backdrop read as real materials; clear quality fallback | 10 new generated maps (2:1 2048×1024 sky + felt/wood/marble colour-normal-roughness 1024² sets; 22 maps ~2.68 MB); PMREM-reflected drifting sky on medium/high, procedural fallback on low / `?textures=off`; wired into tables, chess, Codenames, Coup cushions and home/watch mini-stage |
| Physical feedback | Motion feels alive on landing, moving and camera cuts without slow-motion at low FPS | Pure `arena3d-physics.js` (springs, bounce, shockwave) + 4 Node tests; drop-bounce pieces, spring moves/camera, cyan/gold landing ripples, ≤33 ms sub-stepping; `__arena3dDebug.physics` |
| Interaction fixes | No blank focus view, no raw 400 on ended-director cuts, reliable embed controls | Web Coding focus picks a valid player and toggles back to grid; director `status: ended` locks cuts with localized notice; Embed SDK ready-queue replay + non-toggle `play`/`pausePlayback`; 2 player Node tests |
| Gate | Full tests green, docs synced | See the 2.3.0 row in PROJECT-BASELINE |

### 2.2.1 — 2026-12-28

**`eval-v2` leaderboard and studio polish (patch).**

| Item | Acceptance | Result |
|---|---|---|
| 8-track UI | Code Reasoning must appear in every track surface | `TRACK_ORDER`, 8-segment strips, capability bars, radar and EN/ZH labels include `code`; no seven-track copy or literal keys |
| Interaction polish | Polling / selection / role UX must not flicker or mislead | Boot loads latest run detail; signature-gated rerenders; selection restored on error; focus preserved; view-role/hint/disabled controls fixed on desktop and mobile |
| Scoring & legacy safety | Gate failures and old suite runs cannot pollute the board | `web_html_spec` gate failure → 0; `json_close` extra keys/nested leaves counted; legacy publish rejected with 400 and hidden in UI; admin sees `owned=false` runs without a publish action |
| Gate | Full tests green, docs synced | See the 2.2.1 row in PROJECT-BASELINE |

### 2.2.0 — 2026-12-28

**Hard suite `eval-v2` with multi-turn tool environments (8 tracks, 31 tasks, quick 8).**

| Item | Acceptance | Result |
|---|---|---|
| Hard task suite | Far harder than eval-v1, deterministic, no LLM judge | 31 tasks in 8 tracks (cyber 5, code 4, web 3, sql 4, data 4, agent 3, math 4, office 4); code reasoning track added; frontier-benchmark-inspired reasoning depth |
| Multi-turn runtime | Real tool loops with state grading, safe server-side | 6 interactive environments (RSA shared-prime, web auth chain, OTP reuse, calendar+email, config incident, SQL audit); JSON tool protocol, max_turns 8–16, final-state verification, per-turn tokens summed |
| New verifiers | Exact program output, exact numbers, JSON tolerance, structural web gates | `text_exact`, `integer`, `fraction`, `json_close` with partial credit, `web_html_spec` (4 dims + regex gates + forbidden external resources + pass thresholds) |
| Leaderboard isolation | Old easy suite must not mix with hard board | `leaderboard(suite_version=eval-v2)` filtering + returned `suiteVersion`; overall mean over 8 tracks (untested=0); quick = 1 task per track = 8 |
| UI copy | Quick count and board notes match eval-v2 | `eval.js` quick count 1/track, default 8 tracks; EN/ZH board note and quick label updated |
| Gate | Full tests green, docs synced | See the 2.2.0 row in PROJECT-BASELINE |

### 2.1.0 — 2026-12-27

**Multi-track model evaluation board with encrypted BYOK studio.**

| Item | Acceptance | Result |
|---|---|---|
| Tracks & tasks | 7 deterministic tracks with objective verifiers and no LLM judge | 24 tasks (`eval-v1`; quick 14): 6 CTF, 3 Web, 3 SQL, 3 Data, 3 Agent, 3 Math, 3 Office; prompts public, verifiers hidden server-side |
| Execution & scoring | Platform executes submitted models; answers verifier-scored | `run-eval` worker job, in-memory read-only SQLite sandbox, fractional Web HTML score, numeric/JSON/CSV rules; flags regenerated per seed |
| BYOK & isolation | Keys encrypted and never exposed; no self-reported scores | Fernet-encrypted at rest, fingerprint only, redacted errors, SSRF guard on register + call, owner-scoped models/runs, `write_eval` role matrix |
| Leaderboard | Public best-per-track + overall with coverage | Best public completed run per track; overall mean across 7 tracks (missing=0); coverage/attempts/cost/latency tags; no owner/base URL leak |
| UI | Bright editorial page, live progress, radar, bilingual, mobile | `eval.html` + `eval.css` + `src/eval.js`, verified against a local fake OpenAI server (3 models, 14-task quick runs, 97.5/57.1/28.6 board), zero page errors, mobile overflow 0, a11y 9 pages |
| Gate | Full suite green and docs synced | See the 2.1.0 row in PROJECT-BASELINE |

### 2.0.0 — 2026-12-27

**Roadmap 1.20–2.0 closed and Web Coding Arena shipped.**

| Stage | Exit criteria | Result |
|---|---|---|
| 1.20 Release trust | Windows CI builds/probes both artifacts, checksums, release handbook; signing awaits certificate | `windows-release.yml` + `release_checksums.py` + `RELEASE.md` / zh; signing remains explicitly pending |
| 1.21 Arena & mobile 3D | Touch orbit/pinch/pan, 44px targets, lifecycle release, safe stage packs | arena3d touch mapping, `touch-action:none`, disposal on pagehide, `stage-pack.js`; checks in `test_v2_platform.py` |
| 1.22 Replay distribution | Event deep links, 1080×1920 vertical clip, Embed SDK v1 | `event=` deep link + copy-moment; `vertical` template 1080×1920; `embed-sdk.js` + bridge + demo + docs |
| 1.23 Preflight & insights | doctor, insights (cost or n/a), redacted diagnostics | `melee doctor/diagnose`, `/insights`, `/diagnostic` JSON/zip, secret-redaction tests |
| 1.24 Tournaments | Knockout/Swiss, concurrency cap, priority/FIFO queue, versioned lineups | 8-player knockout → 7 fixtures, 3-round Swiss no rematches, cap 2 stress test, lineups v1/v2 + immutable match snapshot |
| 1.25 Reliability | Shared media storage + GC, restore drill, observability pack, load baseline | storage adapter + `media-gc`, `restore_drill.py`, alerts/dashboard/runbook, `load_baseline.py` |
| 1.26 Cross-engine & a11y | Three-engine CI, visual regression, keyboard/a11y, web budget | CI browsers + required mode, `visual_regression.py` + baselines, `check_a11y.py`, `check_web_budget.py` |
| 2.0 Platform | Role matrix, stage packs, venues overview, SHA256 report + verifier | role tokens + `/me` + UI guard, `/stages`, `/venues/overview` + `venues.html`, `/report` + `/reports/verify` + `verify-report` |
| Web Coding Arena | Same prompt, different models; live previews, scoring, record/replay | `web-coding` engine (2–4 players), sandboxed preview CSP, 2D previews, 3D studio scene, `webcoding.html` editorial stage, 35 games total |

### 1.19.4 — 2026-12-27

**Coup's 3D table furnished: card backs, role cards, chips, deck, discard pile and a floating holo-card ring.**

| Item | Acceptance | Result |
|---|---|---|
| Table furniture | Cards/chips/deck are clearly visible from broadcast and top views; hidden cards never reveal role info | Larger cards (0.70×0.98) closer to centre; generated card backs on hidden cards and role-patterned faces on revealed cards; 5-card deck + discard pile; 3D coin stacks (up to 5, two stacks); top-down Chromium capture shows all clearly |
| Holo cards & motion | Floating holographic card array above the deck with real motion in the main loop and no extra rAF | 9 translucent cards in one InstancedMesh + gold orbit ring; `specialSpinners` rotates 0.24 rad/s and bobs ±0.05; released on rebuild |
| Live round | Real 4-player Coup round works end-to-end with new table, zero page errors | Seed 33: 33 moves, 211 events, 丙 wins; active/duel/top/ended/close-up captures; zero page errors; stats 155 calls / 43,070 tris / 42 textures high (148→155 calls vs 1.19.3) |
| Gate | Full suite green and docs synced | See the 1.19.4 row in PROJECT-BASELINE |

### 1.19.3 — 2026-12-27

**Halo Arena material and lighting polish after reviewing a live Coup broadcast.**

| Item | Acceptance | Result |
|---|---|---|
| Floor & glass | Obsidian floor no longer reads as bright marble with gold glare; glass rail reads as clear framed panes instead of a vertical-stripe wall | Re-baked floor (desaturated/darkened, 0.40–0.52 roughness, lower metalness) and glass (24 sparse panels aligned with 24 posts, 0.17 overlay); pack 2.07 MB → 1.62 MB; 61 affected tests pass |
| Pods & legibility | Bases read as obsidian/brass rather than saturated discs; halos thinner; monolith names/coins readable; table/stage rims subdued | Lower emissives, thinner halos, darker monolith slab and etch overlay, white/gold sub-labels, softer stage/table rings and winner pulse; `test_halo_textures.py` updated for 24× repeat |
| Live round | Run a fresh 4-player Coup round and capture active / duel / ended / close-up with zero page errors | Seed 33: 33 moves, 211 events, 丙 wins; desktop Chromium captures at medium live and high ended/close-up; zero page errors; performance structure unchanged from 1.19.2 (148/146 calls, 41,658/41,370 tris, 34/29/21 textures) |
| Gate | Full suite green and docs synced | See the 1.19.3 row in PROJECT-BASELINE |

### 1.19.2 — 2026-12-27

**Halo Arena HD texture pack: generated HD materials on real 3D geometry.**

| Item | Acceptance | Result |
|---|---|---|
| Texture pack | Four material families — brushed brass, obsidian floor/terrace, etched glass rail, holographic monolith panel — with colour / normal / roughness and baked static AO; no extra CDN or CSP relaxation | 12 JPG maps (2.07 MB) in `apps/web/assets/arena/`; AO baked from permanent arena geometry; four contracts in `test_halo_textures.py`; same-origin serving verified |
| Quality tiers & live state | High applies all 12 maps, medium 7, low stays procedural; runtime quality switches rebuild cleanly; dynamic names, team colours, active/winner glow remain real 3D/canvas state | `arena3d-textures.js` manifest + tiers; monolith Canvas 512×768 on high with tinted etch composited inline; Chromium quality switch medium→high→low→medium yields 12/0/7 applied maps with zero errors; `?textures=off` and `__arena3dDebug.textures` for A/B |
| Performance | Report real draw calls, triangles, texture objects, load time and software-render FPS with an honest caveat | Calls 146→148, triangles +0.7%, textures 23→34 high / 23→29 medium / 21→21 low, pack load 101–208 ms; SwiftShader FPS high 0.47→0.33, medium 1.61→0.94, low identical-pipeline noise 2.08 vs 1.73; mobile 390×844 Coup/Chess/Tic-Tac-Toe zero overflow |
| Gate | Full suite green and docs synced | See the 1.19.2 row in PROJECT-BASELINE |

### 1.19.1 — 2026-12-26

**Halo Arena: the 3D stage rebuilt from the approved concept boards.**

| Item | Acceptance | Result |
|---|---|---|
| Arena shell | Floating glass-ring arena, 16-segment brass broadcast halo, stepped terrace, telemetry lights, light cones and dust with zero console errors | `arena3d-arena.js` builds the shell once with instanced halo segments/strips, posts, ticks and coins; Coup, Chess, Twenty Questions and mobile views render without errors; active-seat arc/beam, winner gold ring and halo bob verified |
| Pods & table | Sculptural obsidian/brass pods with holographic monoliths and orbs; Coup table gets inlays, coins and HUD-aligned colours | `createArenaPod` shared by Coup and generic boards; Coup seats on outer ring (r=5.95), team colours mapped to HUD player order despite seed rotation; monolith/sprite textures cached |
| Interaction | Click a 3D pod or HUD row for reverse-angle close-up; drag cancels tween; top/side/broadcast presets refit; live thought beam and challenge/block duel shield animate | Chromium live/duel/close/top/side captures at 1440×900, mobile 390×844 Coup and Tic-Tac-Toe; in-loop camera tween and seat mapping verified; 5 contract tests in `test_halo_arena.py` |
| Gate | Full suite green and docs synced | See the 1.19.1 row in PROJECT-BASELINE |

### 1.19.0 — 2026-12-26

**Non-chess headliner: Coup (3–6 player hidden-identity bluffing), the Matchday Editorial light-first interface with interactive 3D hero / watch pane and HUD, and dedicated Coup 3D / 2D tables — 34 live games in total.**

| Item | Acceptance | Result |
|---|---|---|
| Coup engine | 3–6 seats, 15 cards (3 each of five roles), 2 coins + 2 hidden cards per seat, seed-rotated seat order; challenge/block/lose/exchange state machine; forced coup at ≥10 coins; last player with cards wins; 400-turn fallback | Native deterministic `coup.py`; 14 tests in `test_coup.py` cover claims, proven/refuted challenges, blocks, assassinate/steal/coup costs, exchange, elimination, hidden-state masking and default-agent termination; default `CoupAgent` finishes 3/4/6-player tables with zero illegal moves |
| Hidden information | Unrevealed roles stay hidden from public state and other players' observations | `public_state` emits `role: null` until the showdown; `observe()` exposes only the viewer's hand; `thought_visibility` keeps thoughts private; public state is JSON serialisable |
| 3D & 2D broadcast | Dedicated Coup scene on desktop and mobile, zero console errors, live and ended states both readable | Round table with deck stack, coins, role-coloured revealed cards, active/responder halos and phase headline; 2D table with a six-seat 390×844 check; Chromium live/ended captures at 1440×900 with zero errors and a 2880 high-quality canvas |
| Catalogue & parity | 34 live games match registry and catalogue; narration, director, recap and frame rendering pass for Coup | `benchmarks.py` marks Coup live under Classic tabletop; `test_games_parity.py` uses `CoupAgent`; Runner raw-thought director cue fix keeps live and offline camera cues identical; frontend tests 54/54 |
| Matchday Editorial & 3D | Default theme is light warm paper; dark theme reachable in one click; hero stage and watch 3D pane interactive with zero console errors; 3D arena HUD shortcuts and seat focus work on desktop and mobile | `theme.css` day/night palettes + serif editorial type; `mini-stage.js` zero-dependency stage with DPR cap, offscreen pause, reduced-motion and WebGL fallback (60 draw calls / 12.9k triangles); watch 3D pane share and arena shortcuts (`1–5`, `h`, `p`, `f`, `Esc`) verified in Chromium; season, recap, director and admin restyled; contrast 26/26, UI audit 49/49, bilingual 20/0, frontend 54/54, 5 contract tests |
| Gate | Full suite green and docs synced | See the 1.19.0 row in PROJECT-BASELINE |

### 1.18.0 — 2026-12-26

**Benchmark Arena batch 4: Clobber, Five in a Row and Chess Openings — 33 live games in total.**

| Item | Acceptance | Result |
|---|---|---|
| Clobber | 5×6 board fully filled with alternating stones (15 each, X moves first); 49 opening captures; every move captures an orthogonally adjacent enemy stone, no move loses | Native `clobber.py` plus two rule tests (49 opening moves, capture/no-move loss, pure state); default agent mobility heuristic; reuses grid 3D and 2D board |
| Five in a Row | 10 rows × 9 columns (90 cells); five or more in a row (horizontal/vertical/diagonal) wins, full board draws | Native `five_in_a_row.py` plus three rule tests (five/six runs, directions, occupied/out-of-range rejection); default-agent win/block/shape heuristic; 3D board and responsive 2D grid scaling |
| Chess Openings | Standard Chess-v0 rules plus one of 20 popular two-ply openings chosen by seed; White moves after the opening | `chess_openings.py` lists 20 UCI openings; adapter applies the opening, exposes the 8×8 grid plus opening name/moves, and two tests iterate all 20 seeds to verify legal moves |
| Catalogue & shared UI | 33 live games match the registry and catalogue; generic 2D board scales by rows and columns | `benchmarks.py` marks Clobber / Five in a Row / Chess Openings live; 14 tests in `test_benchmark_games_batch4.py`; `test_games_parity.py` covers the new games automatically; `renderBoard` no longer overflows for a 10×9 board |
| Gate | Full suite green and docs synced | See the 1.18.0 row in PROJECT-BASELINE |

### 1.17.0 — 2026-12-26

**Benchmark Arena batch 3: Dots and Boxes, Nine Men's Morris and Tak as native deterministic engines — 30 games in total, each with a 3D scene and a 2D watch table.**

| Item | Acceptance | Result |
|---|---|---|
| Dots and Boxes | 4×4 boxes, 40 edges; completing a box scores and keeps the turn; double-box chains; final score and draw | Native `dots_and_boxes.py` with four behaviour tests; completing a box keeps the turn, a double completion scores +2; 3D dot/edge/box table and a 2D SVG board |
| Nine Men's Morris | 24 points, 16 mill lines; placing → moving → flying, mill capture, under-three/blocked loss, 60-ply draw | Native `nine_mens_morris.py` with four behaviour tests; only non-mill stones can be captured unless every opponent stone sits in a mill; 3D standing board and 2D SVG |
| Tak | 4×4 / 15 flats + 1 capstone (matching TextArena Tak-v0); stack ≤4, carry ≤4, walls block roads, capstone flattens walls, road wins | Native `tak.py` works around the upstream `set_winner` signature and move-validation bugs; five behaviour tests cover flattening, carry order, stack cap, roads and illegal rejections; 3D stacked table and 2D stack grid |
| Agents & catalogue | All three games finish with zero illegal moves using the default scripted agent; live catalogue matches the registry | `benchmarks.py` lists 30 live games; 22 tests in `test_benchmark_games_batch3.py`; `test_games_parity.py` automatically covers narration, director, recap and rendering for the new games |
| Gate | Full suite green and docs synced | See the 1.17.0 row in PROJECT-BASELINE |

### 1.16.0 — 2026-12-26

**High-resolution 3D, rendering performance and complete visual coverage: four quality tiers, HiDPI supersampling, 2D + 3D views for all 27 games, and a long-match 3D state fix.**

| Item | Acceptance | Result |
|---|---|---|
| High-resolution quality tiers | `auto/low/medium/high` selectable and remembered; high tier genuinely raises render resolution | High tier supersamples 2x on 1x displays and 2.5x on Retina (capped at 3x); 1440×900 canvas becomes 2880×1800; 2048 shadow map and 2x text textures at high; 390×844 high canvas is 780×1688; four unit tests cover the pure `arena3d-quality.js` functions |
| Rendering performance | Fewer draw calls, no hidden-tab burn, no per-frame shadow recomputation | Battleship's 200 cells use InstancedMesh (21 draw calls); instanced grid tiles cut chess from 184 to 56 calls; shadows update on demand; RAF pauses on hidden tabs; 3D text CanvasTextures are cached and reused |
| Visual completeness | All 27 games have both a 3D scene and a 2D watch view; portrait framing stays readable | 2D table views added for Texas Hold'em, Liar's Dice, Secret Mafia and Colonel Blotto (same `buildArenaScene` model); dedicated scenes pull back less on portrait; mobile header hides the kicker and keeps the back button on one line |
| Long-match 3D state | Finished long matches show the final position in 3D, not a mid-game snapshot | `/events?tail=1&limit=N` returns the last N events in ascending order; fixes Battleship afloat counts and final fleet reveal sticking at event 320 in 3D |
| Gate | Full suite green and docs synced | See the 1.16.0 row in PROJECT-BASELINE |

### 1.15.0 — 2026-12-26

**Benchmark Arena, batch 2: Battleship, Santorini, Quantum Tic-Tac-Toe and Iterated Prisoner's Dilemma — 27 live games, four new 3D scenes and 2D table views.**

| Item | Acceptance | Result |
|---|---|---|
| Four new benchmark games | Battleship (10×10 hidden fleets), Santorini, Quantum Tic-Tac-Toe and Iterated Prisoner's Dilemma start, finish and broadcast deterministically | Registered as 27 live games; exact legal-move enumerators; default scripted agent finishes every game with zero illegal moves |
| Hidden information & determinism | Fleets, pending simultaneous choices and thoughts stay private; identical seeds reproduce identical boards | Battleship own fleets / shots only, revealed at the end; IPD pending choices hidden from opponent, history, proposed/applied events, narration and thoughts until the round settles; Battleship fleet placement seeded; Quantum no-move draw settled instead of spinning to the turn cap |
| 3D & 2D broadcast | Four dedicated Three.js scenes plus 2D table views; long 3D labels never clip | Battleship ocean grids, Santorini stepped island, Quantum entangled board, Prisoners payoff table; 2D renderers reuse the same `buildArenaScene` models; 3D text sprites scale long titles instead of cropping; desktop 1440×900 and mobile 390×844 zero errors |
| Catalogue & copy | `/benchmarks` marks the four as live; Tak and Go/Battleship/etc. planned notes stay honest | `services/match/benchmarks.py` live derived from registry; bilingual game names, scene strings, prompt profiles and demo rosters updated |
| Gate | Full suite green and docs synced | See the 1.15.0 row in PROJECT-BASELINE |

### 1.14.0 — 2026-12-26

**Benchmark Arena, batch 1: seven flagship benchmarks, 23 live games, catalogue and 3D scenes.**

| Item | Acceptance | Result |
|---|---|---|
| Seven benchmark games | Chess, Texas Hold'em, Secret Mafia, Liar's Dice, Ultimate Tic-Tac-Toe, Lines of Action and Colonel Blotto start, finish and broadcast deterministically | Registered as 23 live games; exhaustive legal-move enumerators; default scripted agent finishes every game with zero illegal moves |
| Benchmark catalogue | `/benchmarks` lists live vs planned; `/games` carries provenance; live entries must exist in the registry | Kaggle Game Arena / TextArena / MindGames / classic sources; `docs/BENCHMARK-ARENA.md`; home cards show source |
| Hidden information & JSON | Public state and each player's observe() are clipped; event log stays JSON-safe | Poker hole cards/deck, Liar's Dice rolls, Secret Mafia roles/votes, Blotto allocations; chess board → grid + FEN; sets/enums normalised |
| 3D broadcast | Dedicated scenes or grid boards, desktop and mobile pages load clean | Poker, Liar's Dice, Secret Mafia, Blotto dedicated scenes; Chess / UTTT / LOA grid; seven pages smoke at 1440×900 and 390×844 with zero errors |
| Free text & multiplayer | Day discussion accepts a sentence; team winners and per-game turn budgets work | `freeText` observation + LLM prompt branch; `mafia` / `village` team labels; Runner uses per-game `maxTurns` |
| Gate | Full suite green and docs synced | See the 1.14.0 row in PROJECT-BASELINE |


### 1.13.4 — 2026-12-25

Camera and input polish after recording all 16 3D arenas in a real browser.

| Item | Acceptance | Result |
|---|---|---|
| Camera presets | Every preset frames its scene without clipped tables or overlapping labels | Codenames top follows the card-table yaw and pulls back 12%, side is a front-right three-quarter view; Twenty Questions top/side re-aimed at the wall; Nim side separates the three trays; Kuhn/GOPS left-front side plus separated name and chip/score rows; grid pitch raised |
| Orbit limits | Dragging cannot flatten a table or lose a wall | Non-quiz scenes capped at polar 1.15 rad (~24° downward pitch); Twenty Questions ±0.92 rad yaw and 0.65–1.54 rad polar bounds |
| Motion and input | Auto-orbit is visible; gestures and resizes do not fight tweens | Auto-orbit 0.8; drag/wheel/preset cancel the active tween; resize refits the current preset; portrait `cameraFitScale` backs the camera off |
| Portrait and chrome | Narrow screens show the full arena; dark HUD has dark scrollbars | ≤700px hides the side panel, one-row camera buttons, narrower commentary; `color-scheme: dark` and themed scrollbars |
| Verification | Live 3D capture of all 16 games and controls with zero errors | 1440×900 kiosk Chromium + SwiftShader WebGL; 16 tour clips + 5 control clips; 64 s tour and 30 s controls reel; full gate green |

### 1.13.3 — 2026-12-25

Every game in 3D: the six non-grid games get dedicated tables instead of the generic wireframe globe.

| Item | Acceptance | Result |
|---|---|---|
| Codenames 3D | 25 word cards readable on a 3D table, revealed colours and clue visible | 5×5 card table turned to the broadcast camera; red/blue/neutral/assassin cards, clue and remaining count; word textures legible |
| Chopsticks 3D | Two seats, two hands each, values and dead hands visible | Hand pads with live/dead states, winner halo; hand labels sit clear of the value |
| Nim 3D | Three visible piles with counts and total | Stone trays with stacked stones (capped visual at 18, exact count shown as a numeral), total-stones plaque |
| Kuhn Poker 3D | Pot, round, chip counts, face-down cards only | Felt table, pot plate and chips, corrected terminal round, per-seat chip labels; no hole-card values in the model |
| GOPS 3D | Prize, value, carry pot, scores, hand counts, bids | Podium prize card, 13-round clamp, prize value, carry pot, both scores and hand counts, two bid cards facing the camera |
| Twenty Questions 3D | Public Q&A readable in 3D, plus candidates and winner | Holographic transcript wall with recent rows, yes/no badges, candidate count, turn and footer |
| Model and wiring | Pure model + Three builder, reusable tests | `arena3d-scenes.js` and `arena3d-models.js`; 7 new frontend tests; original grid-board path unchanged |
| Verification | All 16 3D pages load with the right scene and zero errors | 16/16 `data-scene` checks and console/page errors 0; English smoke test on the six new scenes plus three camera presets |

### 1.13.2 — 2026-12-25

Per-game inspection: every registered game was played to completion, opened in the 2D watch page and 3D arena, and screenshotted.

| Item | Acceptance | Result |
|---|---|---|
| Boardless watch views | Chopsticks, Kuhn Poker and GOPS show their real state, never “Waiting for board state…” | Chopsticks renders both hands per seat (dead hands marked); Kuhn shows round/pot/chips; GOPS shows round/prize/carry pot/scores/hand/bids; Kuhn hole cards are not shown because upstream redeals after terminal |
| Seat labels | Seat-indexed hands and chips carry the correct player name | Public state includes `seats`; `view.js` keeps it across `state.changed` and `match.ended`; fairness test and frontend test added |
| Codenames in 3D | 3D arena loads Codenames without an error panel | Object-shaped board falls back to the abstract stage with HUD, commentary and player pods instead of throwing on `row.join` |
| Draw end card | A tied game says Draw / 平局 | Winner text checks the draw reason; GOPS 13-round draw verified |
| All 16 games | Every 2D page and 3D arena loads with zero console/page errors and non-empty content | 16/16 in 2D and 3D; each game also played to a terminal state |

### 1.13.1 — 2026-12-25

Patch after running the product locally end to end (desktop 1440×900, mobile 390×844, real Chromium against seeded matches).

| Item | Acceptance | Result |
|---|---|---|
| Home 14-day activity | Native matches appear in the activity chart | Site activity falls back to `created_at` because `played_at` is NULL for native matches; imported activity still requires `played_at`; `test_overview_activity_counts_native_matches_without_played_at` and a browser check |
| Finished-match end card | Long matches show the real winner, never "No winner" | The 1.2 s timer reads the latest view and waits for `match.ended`'s `finalState`; verified on a 506-event Othello match (`白子`) and a new UI audit check |
| Live watch with coach | 8×8 boards show every row while the coach deck is open | Desktop coach deck becomes a compact two-column strip; duplicate headline yields; 35 px cells and a one-line latest instruction keep the full board visible before and after sending |
| Piece clarity | 2D and 3D pieces of opposing sides are distinguishable | 2D cells get theme teal/amber tints; 3D pieces resolve per game (checkers red/dark, Othello light/dark); chess-only material HUD shows `—` for other games |
| 3D coach and capture polish | 3D coach send works; capture script runs with system Chromium | 3D coach queued/executed verified live; `capture_audit_shots.py` uses `launch_browser` |

### 1.13.0 — 2026-12-25

| Item | Acceptance | Result |
|---|---|---|
| Distributed tracing | An OpenTelemetry trace_id follows HTTP → queue → runner and a single match's full path is visible in Jaeger | Opt-in `MELEE_TRACING=otlp`; `X-Trace-Id` on HTTP, `traceId` on `/jobs/{id}`, `traceparent` in `jobs.trace_parent` (migration 6); spans from HTTP through `melee.queue.publish`, `melee.job.process`, `melee.match.play`, `melee.match.turn`, `melee.agent.act`; verified in Jaeger with 22 spans on one trace for both the inline and a standalone worker (`test_tracing.py`) |
| Mobile replay gestures | Pinch to zoom the board, swipe left/right to change match | Pinch 1×–2.5× around the focal point, one-finger pan while zoomed, reset button/double-tap reset, left/right swipe switches adjacent ended matches with wrap-around; `gestures.test.mjs` (7 tests) and eight CDP touch checks in `audit_ui.py` at 390×844 |

### 1.12.0 — 2026-12-25

| Item | Acceptance | Result |
|---|---|---|
| Game types to 16 | At least 4 new deterministic games, each with commentary/cuts/recap, automatically covered by contract tests | Four added — Checkers, Breakthrough, Chopsticks, Alquerque. Exact legal-move generators (`textarena_legal.py`), narration, director cues, verified recaps, highlights and prompt protocols; upstream Checkers/Breakthrough stalemate holes closed in the adapter; covered by `test_games_parity.py`, `test_fairness.py` and `test_textarena_legal.py`; 16 game types registered |

### 1.11.1 — 2026-12-25

| Item | Acceptance | Result |
|---|---|---|
| Full-module correctness pass | Every backend/frontend module audited; real defects fixed with a test that fails without the fix | 17 fixes (timeout branch order, streaming retries and budget, recap winner reference, winners-board team filter, season `fixtures.match_id` + round ordering + quota refunds, Connect Four side inference, secure seed default, reveal paging, double cue broadcast, missing-key forfeit finalisation, webhook version header, latest-50 metrics, Redis lost wakeup, UI-audit live-match race, README links and sync notes, documentation drift); 20+ new regression tests; see CHANGELOG 1.11.1 |

### 1.11.0 — 2026-11-24

| Item | Acceptance | Result |
|---|---|---|
| Broadcast identity | One mark runs from README to installer: hero, system map, icon, 3D header | `docs/BRAND.md`; shared `brand-mark.svg`; new icon in portable/installer builds |

### 1.10.0 — 2026-11-24

| Item | Acceptance | Result |
|---|---|---|
| Coach deck | Live matches accept a 280-character instruction, delivered at most once before the next model call | `POST /matches/{id}/coach`; `coach.message` events; `test_coach.py` |
| 3D arena | The same event stream rendered in Three.js with cameras, SSE deltas and a WebGL fallback | `arena3d.html`; `arena3d.js` |
| Prompt protocols | Every registered game gets a scene protocol with an output contract | `prompting.py`; `test_prompting.py` |
| Concurrent stress harness | 12/12 registered games finish with zero stuck matches | `scripts/stress_arena.py`; reports in `docs/benchmarks/` |

### 1.9.3 — 2026-11-22

| Item | Acceptance | Result |
|---|---|---|
| Event-stream compression | JSON and HTML over 1 KB are gzipped; SSE stays uncompressed | `GZipMiddleware`; `test_compression.py` asserts gzip on events, none on the stream |
| Fast first paint | Long matches do not wait for the whole log | The watch page loads a 320-event window, then streams from its last `seq`; replay for the rest is server-side |
| Language-consistent media | Screenshots and video do not mix Chinese player names into an English UI | Demo seeding and the walkthrough recorder accept `--lang en/zh` |

### 1.9.2 — 2026-11-08

| Item | Acceptance | Result |
|---|---|---|
| Webhook delivery log | Every attempt persisted with status, HTTP code, attempt count and a readable error | `webhook_log.py`; `GET /webhooks/deliveries`; 6 tests, log bounded to 500 rows |
| Manual re-dispatch | A failed match can be re-sent after the receiver is fixed | `POST /webhooks/redispatch` (synchronous, returns per-target result); CLI `melee webhooks --redispatch` |
| Admin visibility | Failed deliveries are visible without reading server logs | Admin table with status/HTTP/attempts/error and a per-row retry button; browser-verified |
| Test isolation | Webhook tests are not order-dependent | Receiver thread joined and state cleared on teardown; 3 consecutive clean runs |

### 1.9.1 — 2026-11-08

| Item | Acceptance | Result |
|---|---|---|
| Readable 413 | Oversized bodies return a JSON error the client can read | Full declared body drained with a 2s budget; 3MB/8MB verified in ~75ms |
| Atomic import | A failed import leaves nothing behind | Validate-all-then-one-transaction; rollback test |
| Diagnosable import errors | Error names the offending element | `invalid export: event[1].seq should be 1, got 9` |
| Reconnect backfill | No events lost across an SSE gap | Browser-verified 21 → 92 events, zero missing |
| Incremental timeline | Long live matches do not degrade | 5.2x on 5000 events, exact points |
| Paginated events | `limit` pushed down to SQL, capped | 10/566, 5000 ceiling |
| Migration framework | `user_version` + ordered steps + refuse newer DB | 8 tests; old-DB upgrade verified |
| Resilience gate | Real-usage scenarios are gate items | `check_resilience.py`, 15 checks, gate step 13 |

### 1.9.0 — 2026-11-07

| Item | Acceptance | Result |
|---|---|---|
| Light theme by default | Every page renders on a light canvas; dark is a toggle, not the only option | Design tokens in `theme.css`; no colour literal outside the token file; `test_theme.py` |
| No theme flash | The first painted frame is already the chosen theme | `theme-boot.js` synchronous and before the stylesheet; `test_every_page_boots_theme_before_styles_are_used` |
| Contrast gate | Secondary text readable in both themes | `check_contrast.py`, 26 combinations, WCAG AA; wired as gate 10b |
| Share card in both themes | `?theme=dark` returns a genuinely different image | `test_card_light_and_dark_are_different_images` (pixel brightness assertion) |
| Idempotent match creation | A retried POST cannot create a second match | `Idempotency-Key`; 6 tests incl. 422 on key reuse with a different body |
| Rate-limit headers | Clients can back off before being throttled | `RateLimit` / `RateLimit-Policy` on 200 and 429; 2 tests |
| Secure matches replayable | A match created in the default secure mode can be replayed from its log | Seed falls back to `matches.seed`; `test_rehydrate_works_when_seed_is_not_in_the_event_log` |
| All 12 games run end to end | Every game reaches a terminal state with commentary, cues, recap and highlights | 12/12 external run; each asserts narration count, cue count, empty `problems`, bilingual one-liner, export/import roundtrip |
| Leaderboard query is indexed | Home page does not degrade as the event table grows | `EXPLAIN QUERY PLAN` test; 4.84ms → 0.24ms |

### 1.8.4 — 2026-11-06

| Item | Acceptance | Result |
|---|---|---|
| External acceptance suite | Every promise verified by HTTP from outside | `scripts/acceptance.py`, 30 checks (35 as of 1.9.0) |
| Codenames never declares a non-participant the winner | `winner` is always an entrant | 40 games, 0 violations |
| Manual cue reason is localised | English UI shows English cue text | `cue.manual` message key; `triggerKey`-based downstream |

### 1.8.0 — 2026-11-04

| Item | Acceptance | Result |
|---|---|---|
| CLI + exe | One binary drives serve/query/match/season/MCP; portable zip installs and runs on a clean machine | `dist/melee-portable-win64.zip`; exe verified: health/games/12 games incl. TextArena othello 60-turn match/export-import roundtrip |
| Admin console | Health, queue, quota, scheduler visible and actionable at a glance | `admin.html` bilingual; frozen-route + i18n-audit coverage |
| Agent harness | MCP tools, Agent Card, signed webhooks | `melee mcp` 7 tools; `/.well-known/agent-card.json`; HMAC webhook 4 tests |
| Portable match file | Export/import single file, replay-only, fingerprinted | `portable.py`, 5 tests, CLI roundtrip verified in dev + exe |
| Scheduler auto-discovery | startAt seasons fire without env config | e2e: 2 fixtures auto-played in 45s; 4 tests |
| Registration-time probe | Broken TextArena installs cannot accept doomed matches | `env_buildable()` per env; catalogue degrades honestly |

### 1.7.0 — 2026-11-02

| Item | Acceptance | Result |
|---|---|---|
| Bilingual interface (English default, Chinese switch) | Every page renders both languages; a language-neutral message key lives in the event stream so a recorded match re-reads in either language | `scripts/audit_i18n.py` asserts 17 checks across 5 pages × 2 languages + 2 mobile views, 0 failures |
| Language-neutral narration and recaps | Commentary, recap one-liners, highlight titles, director cue triggers and end reasons all re-render per request language | `GET ...?lang=zh` and `Accept-Language` both work; events store `msg` + `params` with an English `text` fallback for old clients |
| Bilingual screenshot set | `docs/screenshots/{en,zh}/` both complete | 12 images per language, captured against a live service, script fails on any page error |
| Project-management documents | Roadmap has acceptance criteria per item; changelog follows Keep a Changelog | `docs/ROADMAP.md`, `CHANGELOG.md`, `docs/VERSIONING.md` |

### 1.6.0 — 2026-11-02

| Item | Acceptance | Result |
|---|---|---|
| Player capability surface | `ModelSpec` carries `systemPrompt`, `topP`, `seed`, `stop`, penalties, `stream`, `includeHistory`, `protocol`; `maxTokens` up to 32000 | `test_player_spec_fields.py`, `test_llm_sampling.py` |
| Turn wall clock | `config.turnTimeoutMs` (1–600s) enforced by the runner; timeout scores as a forfeit | `test_turn_timeout.py` |
| Credential references | `apiKey: {env:VAR}` resolved by the worker after unsealing; a missing variable forfeits by structured player id | `test_api_llm.py`, `test_llm_protocols.py` |
| Frontend advanced parameters | Quick-start modal configures protocol, sampling, prompt, self-memory, turn deadline | Manual + `audit_ui.py` |

### 1.5.0 — 2026-10-29

| Item | Acceptance | Result |
|---|---|---|
| Multi-team Codenames | `config: {teams, teamSize}`, 2–6 teams × 2–4 players, persisted in `match.created.config` | `test_codenames.py` |
| Fairness audit | Information isolation, first-move rotation, turn symmetry, independent resources, multi-team replay | `test_fairness.py` (59 checks), 40 games strictly 20/20 on first move |
| Leak fixes | Kuhn hand, GOPS hand, GOPS hidden card | `test_regressions.py` |
| Deadlock fixes | Othello pass, GOPS hand exhaustion, Connect Four column derivation | `test_resilience.py` |

### 1.4.0 — 2026-10-29

| Item | Acceptance | Result |
|---|---|---|
| Event `visibility` | At least one event carries `visibility: {players: [...]}`; SSE filters it for unauthorised viewers | Codenames captain thought marked private; `test_visibility.py` |
| Cross-replica viewer count | Redis mode reports a global `viewers` value | Redis counter + TTL; `scope` field on `/presence` |
| Game types to 12 | At least 3 new deterministic games with commentary/cuts/recap | Simple Tak / Wild Tic-tac-toe / Crusade; `test_games_parity.py` |
| Highlight templates | At least 3 layouts selectable by query parameter | `broadcast` / `spotlight` / `scorecard`; `test_render_templates.py` |
| Mobile directing | Select a match and cut at 390px | Hotkey block hidden, match list horizontally scrollable, cut bar pinned at 44px |
| Focus management | Tab cycles inside dialogs, focus returns to the trigger | `a11y.js` `trapFocus`, verified by `audit_ui.py` |

### 1.3.0 — 2026-10-27

| Item | Acceptance | Result |
|---|---|---|
| Event log as the single source of truth | Live and replay both derive from `reduce(events)` | `test_pipeline.py` |
| SSE with resume | Reconnect continues from the last `seq` | `test_streaming.py` |
| Recap fact-checking | Every number in a recap is counted from the event stream; mismatches are reported | `test_recap.py` |
| Share card and OG page | `/matches/{id}/card.png` and `/share/{id}` | CI smoke test asserts PNG magic bytes and `og:image` |

### 1.2.0 and earlier

See [CHANGELOG](../CHANGELOG.md) for 1.0–1.2.
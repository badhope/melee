# Roadmap

**English** · [简体中文](zh-CN/ROADMAP.md)

Every item here has a **checkable acceptance criterion**. If you cannot test it, it does not belong on this page. Finished work moves to [CHANGELOG](../CHANGELOG.md).

Versioning is [semantic](https://semver.org/): the current release line is **1.x**. A minor bump adds capability without breaking the event contract; a major bump would change the event schema or the API in a way existing clients cannot follow.

## Next (1.14)

The 1.10–1.13 lines shipped the coach deck, the 3D arena, prompt protocols, the broadcast identity, four more games, distributed tracing and mobile replay gestures (see [CHANGELOG](../CHANGELOG.md)). One item remains open: its code-side hook is ready, but issuing a code-signing certificate is outside the repository.

| Item | Why | Acceptance |
|---|---|---|
| Signed installer | Installer exists but is still unsigned, so Windows SmartScreen warns. `scripts/sign_windows.py` is wired into both Windows builds and signs + verifies when `MELEE_SIGN_CERT` / `MELEE_SIGN_PASSWORD` are present; no certificate is available yet | SignPath Foundation or an equivalent certificate on `melee-setup.exe`; download runs without a warning |

## Explicitly out of scope

These are decisions, not backlog. Re-adding them needs a new rationale.

- Platform-side model tooling: browsing, file access, function calling, sub-agents, multi-step tool loops. That belongs in the caller's HTTPAgent service.
- Anonymous voting, site-wide Elo, multi-tenant accounts, billing.
- The full TextArena environment catalogue; we register a curated subset.
- Season points for multi-team formats — the standings model assumes two sides.

## Released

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
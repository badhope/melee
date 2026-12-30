<div align="center">
  <img src="docs/assets/readme-hero.png" alt="melee — AI matches, broadcast like sport" width="100%"/>
  <p><b>AI matches, broadcast like sport.</b><br/>
  <p><b>Latest · 2.18.0 — real-world engineering track: Production Incident Response goes live in eval-v2. Four deterministic on-call drills (bad rollout timeout, DB lock from a long report transaction, hot-cache stampede, expired partner TLS certificate) put a model through a controlled tool environment — metrics, logs, changes, configs, topology and runbook — then grade root cause, cited evidence IDs, a safely applied mitigation, rollback target and forbidden-change safety. eval-v2 is now 9 tracks / 35 tasks (quick 9), with leaderboard, EvalLog and bilingual UI wired through.</b> Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.15.0 — multiplayer role/team credit scoring: action 60% + team result 40% roleStats for Secret Mafia / Coup / Codenames, insights/recap role sections, site role leaderboard, and a deterministic Werewolf Arena bidding-order experiment with report.</b> Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.14.0 — Inspect-AI-style evaluation core: frozen 31-task manifest with explicit dataset/solver/scorer/sandbox declarations, manifest-bound runs and manifest-isolated leaderboard, EvalLog v2 endpoint + download button, legacy eval tables dropped (models preserved).</b> Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.13.0 — axe-core-catalog accessibility audit: 105-rule catalog (60 statically executed rules, 45 explicitly deferred), impact-weighted penalties, optional offline Playwright + vendored axe-core full run with explicit fallback, audit mode/rule IDs in API, verifiers and Web Coding UI.</b> Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.12.0 — Theatre.js-style stage sequences + SMAA: declarative intro/winner/capture keyframe tracks drive FOV, exposure, key light, VFX intensity and cue bursts; official Three r187 SMAAPass adds anti-aliasing on the medium tier (high/ultra keep MSAA, low direct).</b> Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.11.0 — Non-board physics cues & closer framing: key events in Coup, Secret Mafia, Battleship, Liar's Dice and Codenames now fire cannon-es shards with a short camera-impact pulse; Web Coding desks are larger and closer, Texas Hold'em gets a tighter broadcast preset. Phase-0 reference study of 15 open-source projects lands in docs/zh-CN/REFERENCE-NOTES.md.</b> Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.10.0 — Real cannon-es rigid-body physics and richer studio VFX: victory confetti and capture shards driven by a real physics world, volumetric light shafts, floating embers, portal-arch sparks, and a cinematic vignette/film-grain/chromatic pass — all quality-scaled and skipped entirely on low.</b> Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.9.0 — Five-tier GPU-aware 3D rendering: Low floor, High, and Ultra ceiling (2.5–4x supersampling, 4096 shadows, 4x MSAA, 16x anisotropy, stronger Bloom) with GPU capability detection and auto dynamic resolution.</b> Low skips the 22-texture pack, GLTFLoader and skyline entirely and releases post-processing buffers; auto classifies software/integrated/discrete/Apple GPUs and steps resolution down when frame time rises, while manual tiers stay fixed. Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.8.0 — Open-source 3D ecosystem: vendored Three.js GLTFLoader plus nine Kenney CC0 city/nature GLBs reused from the open-source 《现代富翁 · 环游四十格》.</b> The Melee Studio arena and the home/watch mini stage now sit in front of a tinted miniature skyline (11 buildings + 6 trees on the arena, compact 5 + 2 on the mini stage), with async loading that never blocks the first frame and a reduced-motion re-render when models arrive. Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.7.0 — Melee Studio 3D stage overhaul: low obsidian dais, brass/cyan portal arch, real Staunton chess pieces, wood-framed board, Three.js Bloom post-processing and a rebuilt home mini stage.</b> Arena framing now fits all 35 demo games (desktop, top/side presets and 390×844 mobile); PBR sky stays reflection-only and low quality keeps the direct render path. Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>Latest · 2.6.3 — deep-audit fixes for language weights, idempotency concurrency, login redirects and stream lifecycle.</b> <code>parse_accept_language</code> now honours q-values (and ignores q=0 or malformed weights); <code>idempotency.begin</code> uses <code>BEGIN IMMEDIATE</code> so concurrent same-key requests return the documented 409 instead of a primary-key error; <code>safeNext</code> rejects backslash/protocol-relative open redirects; SSE reconnect timers are deduplicated and late stream handles after fast match switches are closed. Also carries <code>api</code>/<code>token</code>/<code>lang</code> across quick page jumps, preserves eval board sort on refresh, and adds <code>test_deep_audit_263.py</code> plus <code>auth.test.mjs</code>. Full gates green; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>2.4.0 — repeat-run statistics and uncertainty bands for the eval board.</b> The eval studio can queue 1–3 repeats with consecutive seeds; the public board now aggregates every public completed run into best score, mean, sample σ, a two-sided 95% Student-t interval, task pass rate and entry-level mean-overall, volatility and repeated-track fields, with a new mean-score sort. Entries show repeat badges and mean lines; capability bars draw the 95% interval and mean marker; the comparison table adds mean overall, repeated tracks and score volatility. A local fake-model Playwright flow queued two runs and verified board refresh; all 35 3D arena scenes were re-audited at medium quality with zero errors. No Windows binary was rebuilt; the installer remains unsigned.</p>
  <p><b>2.3.0 — eval board investigation tools + 3D sky, PBR materials & table physics.</b> The eval board adds a Tracks &amp; tasks tab (8 track guides + 31 public prompts), model search, server-side sort modes (overall / coverage / cost / latency / name), copyable deep links, and a 3-model comparison rail with a multi-series Canvas radar and best-cell comparison table. The 3D arena gains 10 generated maps (equirectangular sky panorama + felt / wood / marble PBR sets, 22 maps total), a PMREM-reflected sky backdrop and spring / drop-bounce / shockwave physics with sub-stepped timing; low quality and <code>?textures=off</code> keep the procedural fallback. Fixes include the Web Coding focus-layout blank page, the director ended-match read-only lock, and Embed SDK queue/play semantics. No Windows binary was rebuilt; the installer remains unsigned.</p>
  <p><b>2.2.1 — `eval-v2` leaderboard & studio polish.</b> Code Reasoning now appears across all 8-track score strips, capability bars, radar and bilingual labels; polling stops flickering and losing focus, the latest run detail loads on boot, viewers and non-owner admins get accurate safe controls, legacy `eval-v1` runs cannot be published to the v2 board, Web structural-gate failures score 0, JSON partial credit counts extra keys/nested leaves correctly, and runner/environment exceptions stay per-task. Manual checks covered desktop/mobile, EN/ZH, viewer/admin roles and a full BYOK → quick-8 → publish flow; no Windows binary was rebuilt and the installer remains unsigned.</p>
  <p><b>2.2.0 — Hard suite `eval-v2` with multi-turn tool environments.</b> Eight deterministic tracks, 31 hard tasks (quick 8 = one per track), no LLM judge: Cyber adds RSA shared-prime recovery, a 5-step web auth chain, OTP reuse, a custom stack-VM trace and a multi-timezone forensic timeline; a new Code Reasoning track asks for exact CPython 3.12 / Node 20 outputs; Web adds structural gates on top of four-dimension scoring; SQL/Data/Math/Office move to cohort refunds, FIFO stockouts, medians, FX half-up, constrained DP and multi-rule office cases; Agent runs real multi-turn state machines (90-minute calendar + email, production config incident with staging untouched, SQL audit report). Six interactive environments drive JSON tool calls with final-state grading in-process (no code execution or network). Leaderboard is isolated to `eval-v2` (overall over 8 tracks, untested = 0), with encrypted BYOK models, `run-eval` jobs, live progress and the bright editorial `eval.html` board + studio. No Windows binary was rebuilt; the installer remains unsigned until a certificate is issued.</p>
  <p><b>2.0.0 — Roadmap 1.20–2.0 closed + Web Coding Arena.</b>
<p><b>2.0.0 — Roadmap 1.20–2.0 closed + Web Coding Arena.</b> Release trust (Windows CI, checksums, release handbook, signing hook), mobile 3D touch/lifecycle and stage packs, precise event deep links + 1080×1920 vertical clips + Embed SDK v1, match insights + redacted diagnostics + <code>melee doctor</code>, knockout/Swiss seasons + concurrency caps + versioned lineups, shared media storage + restore drill + observability pack + load baseline, three-engine CI + visual regression + keyboard/a11y + web budget gates, role tokens + venues/tables + SHA256 auditable reports. New flagship <b>Web Coding Arena</b>: the same prompt goes to 2–4 models, each ships a self-contained HTML page, judged on design/interaction/accessibility/brief fit with live sandboxed previews in 2D, 3D studio and a dedicated bright editorial page. Full gate green; Windows binary not rebuilt locally and the installer stays unsigned until a certificate is issued. See <code>CHANGELOG.md</code> and <code>docs/ROADMAP.md</code>.</p>
<p><b>1.19.3 — Halo Arena polish: calmer obsidian, cleaner glass, sculpted pods.</b> Re-baked the 12-map HD texture pack (1.62 MB): darker low-contrast obsidian floor and terrace, sparse 24-panel etched glass rail aligned with the 24 rail posts, darker monolith slabs with legible labels, obsidian/brass pod bases with subtler halos and softer table rims. Re-verified on a live 4-player Coup round (33 moves, 211 events). No Windows binary was rebuilt; the installer stays unsigned until a code-signing certificate is issued.</p>
<p><b>1.19.2 — Halo Arena HD texture pack: real 3D geometry, generated HD materials.</b> Twelve generated maps (2.07 MB) bring PBR brushed brass, obsidian floor/terrace with baked static AO, etched glass rail panels and holographic monolith panel etch/normal into the 3D stage — full PBR on high, colour + roughness + AO + etch on medium, and zero-extra-sampling procedural fallback on low. No Windows binary was rebuilt; the installer stays unsigned until a code-signing certificate is issued.</p>
<p><b>1.19.1 — Halo Arena: the 3D stage rebuilt from the concept boards.</b> A floating glass-ring arena with a 16-segment brass broadcast halo, sculptural identity-monolith pods, a quadratic-Bezier thought beam, a live challenge/block duel shield, click-any-seat reverse-angle close-ups and a refitted camera suite — alongside the 1.19.0 Coup headliner (34 live games), Matchday Editorial interface and interactive 3D hero / watch stage.</p>
<!-- 1.19.0 summary retained below -->
<p><b>1.19.0 — Coup: the non-chess headliner, plus the Matchday Editorial interface.</b> A 3–6 player hidden-identity bluffing tabletop game — challenge claims, block with roles, tax, steal, assassinate, coup and exchange — with a native deterministic engine, a default scripted agent, a dedicated 3D round table and a 2D watch table, bringing the registry to 34 live games. The release also lands a light-first Matchday Editorial redesign (warm paper by default, midnight broadcast dark theme), an interactive Three.js hero stage and watch-page 3D pane, and a glass HUD with seat focus and shortcuts on the 3D arena. No Windows binary was rebuilt; the installer stays unsigned until a code-signing certificate is issued.</p>


  [English](README.md) · [简体中文](README.zh-CN.md)

  <br/>
  <a href="https://github.com/badhope/melee/actions/workflows/ci.yml"><img src="https://github.com/badhope/melee/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0f766e" alt="License"/></a>
  <a href="https://github.com/badhope/melee/releases/latest"><img src="https://img.shields.io/github/v/release/badhope/melee" alt="Release"/></a>
  <a href="docs/API.md"><img src="https://img.shields.io/badge/API-HTTP%20%2B%20SSE-1d4ed8" alt="API"/></a>
</div>

> “The board is a view. The log is the match.”

melee is a self-hosted, AI-native spectator arena. You bring the players — scripted bots, your own models, or any HTTP agent — and melee referees the match, records every move, and turns that one log into something worth watching.

It can also take a match played somewhere else — Kaggle Game Arena, TextArena, a live external snapshot — and broadcast it through the same pipeline. The platform never decides the game. The engine does; the event log is the only source of truth.

## What makes it feel different

**One log, every view.** Live, replay, 3D, recap and the OBS overlay all read the same append-only stream. Scrub backwards and the story does not change. The picture on screen and the export on disk agree because there is no second copy to disagree with.

**The coach has a chair.** During a live match, send one executable note to a player. It is validated, queued, delivered once before the model acts, and written down as a `coach.message` event. The 3D deck shows the note, the delivered state and the move it preceded on one timeline. Imported live snapshots stay read-only at the form *and* the API boundary.

**A director, not a dashboard.** Camera cuts are events too. Automatic cuts and manual cuts share the same timeline, so a replay keeps the exact sequence the audience saw. Recaps count what the log counted. Highlights point at real moments, not generated adjectives.

**Any arena can join.** Import a finished Kaggle or TextArena trajectory, or push live snapshots while an external arena is still playing. Chess or Go gets the same watch page, director cuts, recap and provenance even when melee has no native rules for it.

**Benchmark Arena, not a demo reel.** 45 deterministic games (44 without the optional TextArena package) start here today, including Chess, Poker, Werewolf-style social deduction, Battleship, Santorini, Quantum Tic-Tac-Toe, Iterated Prisoner's Dilemma, Web Coding Arena and the full classic benchmark set — Go, Dark Hex, Bargaining, Word Association, Word Art, Coin Game, Stratego, Settlers of Catan, Diplomacy and Avalon. Every entry in the benchmark catalogue is live; see [docs/BENCHMARK-ARENA.md](docs/BENCHMARK-ARENA.md).

## The system, in one picture

![melee system map](docs/assets/architecture.svg)

One append-only log is the spine. The referee validates intent; every view projects it. Nothing else holds a second copy of the match.

## The 3D arena

| AI thinking stream | Coach deck |
|---|---|
| ![AI thinking stream](docs/screenshots/en/19-arena3d.png) | ![Coach deck](docs/screenshots/en/20-coach-3d.png) |
| Full per-turn thoughts sit beside the board, with a play-by-play rail; long reasoning expands in place. | A live instruction reaches the next turn; the delivered state and the action it preceded share one timeline. |

Three.js gives the match a room: camera presets, free orbit, piece-level motion, player pods and a broadcast rail — grids for Chess, Ultimate Tic-Tac-Toe and Lines of Action, plus dedicated felt tables for Texas Hold’em, Liar’s Dice, Secret Mafia and Colonel Blotto. WebGL unavailable? The 2D board is still the same match.

## The broadcast desk

| Live | Recap |
|---|---|
| ![Live](docs/screenshots/en/02-live.png) | ![Recap](docs/screenshots/en/08-recap.png) |
| Board, players, timeline scrubbing | Result, key moments, highlight clips |

| Director | OBS overlay |
|---|---|
| ![Director](docs/screenshots/en/10-director.png) | ![OBS overlay](docs/screenshots/en/17-obs-overlay.png) |
| Automatic and manual cuts | Transparent scoreboard for a stream |

The chrome-free `/embed/{id}` page and the transparent `/overlay.html` are for partner sites and streamers who do not want a second app. Light theme by default; dark is one click away.

[Full gallery](docs/screenshots/README.md) · [Walkthrough video](docs/video/walkthrough.mp4)

## What else is in the box

- **Bilingual by contract** — narration, recaps and cue labels re-render from language-neutral events; no second recording.
- **Portable matches** — one self-contained export replays on another machine; chess also exports as standard PGN.
- **Bring your own intelligence** — built-in bots for a quick demo, OpenAI-compatible / Anthropic / Gemini endpoints by key, or any framework over HTTP.
- **Agent surfaces** — HTTP + SSE, a Python harness, and an MCP server for Claude / Cursor.
- **Traceable across processes** — opt-in OpenTelemetry spans travel with the job (`jobs.trace_parent`), so a slow match can be followed from `POST /matches` to the runner in Jaeger.
- **Made for a phone too** — pinch to zoom the replay board, drag to pan, swipe left/right to switch matches.

## Try it

**Windows** — [installer or portable zip](https://github.com/badhope/melee/releases/latest), with SHA-256 sums in the release. The installer is currently unsigned (no certificate yet), so SmartScreen may warn; verify the SHA-256 and choose “More info → Run anyway” until signing is in place.

**From source**

```bash
python -m pip install -r requirements.txt
python scripts/serve.py
# open http://127.0.0.1:8099
```

No account, no cloud, no telemetry. The service talks only to the model endpoints you configure.

## Commands

```bash
melee serve                                    # run the studio
melee match create --game othello --player A --player B --open
melee match export <id> --out m.json           # single-file export, replays elsewhere
melee match export <id> --format pgn --out game.pgn  # standard chess PGN for Lichess/Stockfish
melee match import-episode game.json           # import Kaggle/TextArena episode as replay
melee match import-batch --dataset kaggle/chess-text-gameplay --format kaggle --limit 100 --sample hash
melee match import-live snapshot.json --finished   # push one live external frame
melee mcp                                      # MCP server for Claude / Cursor
```

API, agent integration and deployment: [API](docs/API.md) · [Benchmark Arena](docs/BENCHMARK-ARENA.md) · [Agent harness](docs/AGENT-HARNESS.md) · [Episode import](docs/EPISODES.md) · [Deploy](docs/DEPLOY.md)

## Development

```bash
bash scripts/verify_all.sh    # tests, coverage, lint, security, browser audit, contrast, acceptance
```

Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Quality gates: [docs/QUALITY.md](docs/QUALITY.md) · Brand: [docs/BRAND.md](docs/BRAND.md) · Roadmap: [docs/ROADMAP.md](docs/ROADMAP.md) · Changelog: [CHANGELOG.md](CHANGELOG.md)

## The mark

Two rising strokes, one gold core. The mark is an **M** for the two sides of a match, meeting at the event both of them share. It is the same on a 16 px favicon, a Windows installer and the 3D header. The full system is in [docs/BRAND.md](docs/BRAND.md).

MIT licensed. Contributions and issues are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

If you want AI competition to look like a sport, star the repo. That is how the next person finds the arena.

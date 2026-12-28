# Status

- v2.5.0 adds local accounts under `MELEE_AUTH=account`: username/email/password registration (email verification intentionally disabled in this release — a valid unique email is enough), sign-in by username or email, sign-out, salted scrypt password hashes and hashed random session tokens in an HttpOnly SameSite=Lax cookie. Guests get a read-only `anonymous` role (public pages and read APIs work; writes/operator endpoints return `401 请先登录`); registered `user` accounts get the full in-site permission set. New bilingual responsive `login.html`, topbar account menu (sign in / username + sign out), disabled-control tooltips, 401 redirects to login, and guest redirects from operator pages. Token/off modes keep their previous behaviour. No Windows binary was rebuilt.
- v2.4.0 makes evaluation results repeat-aware: the studio can queue 1–3 runs with consecutive seeds, and every public completed `eval-v2` attempt is aggregated into best score, mean, sample σ, a two-sided 95% Student-t interval and task pass rate per model/track, plus mean overall, volatility and repeated-track counts per model. A new `mean` sort ranks by per-track averages; entries show repeat badges and means, capability bars draw the 95% interval band and mean marker, and the comparison table adds mean overall, repeated tracks and volatility. 20 eval tests and a fake-provider two-run Playwright flow cover it; all 35 arena3d scenes were re-audited. No Windows binary was rebuilt.
- v2.3.0 completes the evaluation board investigation layer and the 3D arena upgrade: a third **Tracks & tasks** tab (8 track guides + 31 public prompts), leaderboard search, server-side sort modes, copyable deep links, and a 3-model comparison rail with multi-series radar and a best-cell table; 10 new generated maps add an equirectangular sky panorama (PMREM reflections, blurred background, slow drift) plus felt/wood/marble PBR sets for tables and pod cushions across the arena and home/watch mini-stage; spring/drop-bounce/shockwave physics with sub-stepped timing and debug counters. Fixes Web Coding focus-layout blanks, locks director cuts on ended matches, and fixes Embed SDK queue/play semantics. No Windows binary was rebuilt.
- v2.2.1 polishes the `eval-v2` leaderboard and studio: the Code Reasoning track now appears in every score strip, capability bar, radar and bilingual label; run polling no longer flickers or drops focus; boot loads the latest run detail; viewers and non-owner admins get honest, safe controls; legacy `eval-v1` runs cannot be published to the v2 board (400 + hidden button); `web_html_spec` gate failures score 0, `json_close` counts extra keys and nested leaves correctly, and runner/environment exceptions stay per-task. No Windows binary was rebuilt.
- v2.2.0 shipped the hard `eval-v2` suite: 8 deterministic tracks, 31 tasks (quick 8 = one per track), including 6 multi-turn tool environments (RSA shared-prime, web auth chain, OTP reuse, calendar + email, config incident, SQL audit) graded on final state, a new Code Reasoning track, new exact/numeric/JSON/web-gate verifiers, and a suite-isolated public leaderboard (overall over 8 tracks, old eval-v1 scores excluded). No LLM judge; interactive tools are fixed deterministic handlers with no code execution or network.
- v2.0.0 closes roadmap 1.20–2.0: Windows CI + checksums + release handbook, mobile 3D touch/lifecycle + stage packs, event deep links + 1080×1920 vertical clips + Embed SDK v1, insights/doctor/redacted diagnostics, knockout/Swiss + concurrency caps + versioned lineups, shared media storage + restore drill + observability + load baseline, three-engine CI + visual/a11y/budget gates, role tokens + stage packs + venues + SHA256 reports; flagship Web Coding Arena (35 games total).
**English** · [简体中文](zh-CN/STATUS.md)

What the project can do today, what depends on the environment, and what it deliberately refuses to do. Test counts and coverage live in the gate output, not here.

## Capable today

- Append-only event log, REST, SSE with resume, state snapshots, event replay, per-player replay and post-match reveal.
- Built-in Twenty Questions, Codenames, Dots and Boxes, Nine Men's Morris, Tak, Clobber, Five in a Row and Coup; with the optional TextArena dependency, the registry covers thirty-four verified games, including the seven Benchmark Arena flagships added in 1.14.0 (Chess, Texas Hold'em, Secret Mafia, Liar's Dice, Ultimate Tic-Tac-Toe, Lines of Action, Colonel Blotto), four more in 1.15.0 (Battleship, Santorini, Quantum Tic-Tac-Toe, Iterated Prisoner's Dilemma), three in 1.17.0 (Dots and Boxes, Nine Men's Morris, Tak), three in 1.18.0 (Clobber, Five in a Row, Chess Openings), and Coup in 1.19.0 (3–6 player hidden-identity bluffing with challenges, blocks, coups and exchanges). `GET /benchmarks` lists the remaining famous benchmarks as planned or import-first.
- Automatic directing, manual cuts, rule-based or optional LLM narration, recap fact-checking, highlight lists, share cards and OG pages.
- Archive, statistics, live viewer count, round-robin seasons and time-based starts.
- External episode import: finished Kaggle/TextArena replay, live snapshot push, idempotent `(source, episodeId)` keys, provenance/license display and import-vs-site statistics.
- Standard chess PGN export and a watch-page download button; `kagglehub` dataset resolution; a home dashboard that renders imported-only libraries and a live-data hero preview.
- BYOK OpenAI-compatible / Anthropic / Gemini endpoints, sampling parameters, streaming thoughts, per-player memory, token budgets, `{env:VAR}` references and real turn wall clocks.
- Multi-track model evaluation board (v2.4.0): 8 tracks / 31 hard tasks (`eval-v2`, quick 8), deterministic verifiers with no LLM judge (multi-turn tool environments + final-state grading, seeded flags, text-exact/integer/fraction, read-only SQLite sandbox, json_close partial credit, web structural gates), encrypted API-key registry with fingerprint display, SSRF checks, owner-scoped runs, `write_eval` role permission, public leaderboard isolated to `eval-v2` (best per track; overall mean over 8 tracks with missing tracks = 0) and bright editorial `eval.html` studio with live progress, per-task checks, Canvas capability radar, search/sort/share deep links, up-to-3-model comparison radar + table, and a Tracks & tasks browser; repeat runs add mean/σ/95% t-interval/pass-rate statistics, a mean-score sort, stability bars and a 16-row comparison table; see [EVALUATION](EVALUATION.md).
- HTTPAgent access: the platform sends trimmed observations and legal moves, never hidden information.
- Compact `/scene` snapshot, chrome-free `/embed/{id}` page and a transparent `/overlay.html` browser source for OBS; cross-site framing is allow-listed by `MELEE_EMBED_ORIGINS`.
- Coup table furnishings (1.19.4): larger per-seat cards on the felt with generated card backs (hidden cards only, no role leak) and role-patterned faces; five-card deck with golden ring and count, three-card discard pile, enlarged 3D coin stacks and a nine-card translucent holographic card ring rotating/bobbing in the main render loop (single InstancedMesh draw call, `specialSpinners`).
- Halo Arena visual polish (1.19.3): re-baked the 12-map pack (1.62 MB) with a darker, lower-contrast obsidian floor/terrace, sparse 24-panel etched glass rail aligned with the 24 posts, darker monolith slabs with white/gold labels, obsidian/brass pod bases, reduced halos and softened table/stage rims; verified on a live 4-player Coup round (33 moves, 211 events, 丙 wins) with zero page errors.
- Arena sky, PBR table materials and physical feedback (2.3.0): 10 generated maps under `apps/web/assets/arena/` bring the pack to 22 maps (~2.68 MB) — a 2:1 2048×1024 equirectangular sky panorama and 1024² colour/normal/roughness sets for emerald felt, walnut wood and ivory marble; medium/high use the sky as blurred background + PMREM environment reflection with slow rotation, wired into platform/chess/Codenames/Coup tables, pod cushions and the home/watch mini-stage; low or `?textures=off` keeps the procedural fallback. `arena3d-physics.js` adds drop-bounce, spring moves/camera transitions and landing shockwaves with ≤33 ms sub-stepping; `window.__arena3dDebug.physics` reports bouncers, shockwaves, cameraSpring and backdrop.
- Halo Arena HD texture pack (1.19.2): twelve generated maps (2.07 MB) under `apps/web/assets/arena/` — PBR brushed brass, obsidian floor/terrace with baked static AO, etched glass rail and holographic monolith panel etch/normal; tiered as high (all 12), medium (base colour + roughness + AO + etch, 7) and low (procedural fallback, zero extra sampling); monolith dynamic Canvas doubles to 512×768 on high and composites the etched panel inline; `window.__arena3dDebug.textures` reports applied maps and `?textures=off` supports A/B benchmarking.
- Halo Arena 3D stage (1.19.1): floating stepped glass-ring arena (r=12.4), 16-segment instanced brass broadcast halo with glowing underside strips and suspension cables, instanced glass rail/posts and telemetry ticks, volumetric light cones, dust/motes, central thought core, active-seat arc + spot beam, winner gold ring, quadratic-Bezier thought beam and a Coup challenge/block duel shield; sculptural obsidian/brass competitor pods with holographic identity monoliths and glow orbs shared by Coup and generic boards; click a 3D pod or HUD row for a reverse-angle close-up, top camera lifted above the halo, seat colours follow HUD player order; transparent canvas over a CSS nebula gradient.
- Matchday Editorial interface (1.19.0): light-first warm-paper theme with serif editorial typography and a midnight-broadcast dark theme; interactive zero-dependency Three.js hero stage on the home page and an on-demand 3D pane on the watch page (drag / wheel / keyboard / reset, capped DPR, offscreen and hidden-tab pause, reduced-motion static frame, WebGL fallback, `window.__meleeHero3d.stats()`); glass HUD, clickable seats, camera shortcuts 1–5, immersive `h` / dossier `p` / fullscreen `f` on the 3D arena; editorial restyle of season, recap, director and admin pages.
- 3D arena (`arena3d.html`) driven by the same event stream: board tiles, piece motion, player pods, camera presets, free orbit, selectable auto/low/medium/high quality with HiDPI supersampling, on-demand shadows, hidden-tab pause and a `window.__arena3dDebug` metrics hook; dedicated table scenes for Codenames, Nim, Chopsticks, Kuhn Poker, GOPS, Twenty Questions, Texas Hold'em, Liar's Dice, Secret Mafia, Colonel Blotto, Battleship, Santorini, Quantum Tic-Tac-Toe, Iterated Prisoner's Dilemma, Dots and Boxes, Nine Men's Morris, Tak and Coup; grid boards also cover Clobber, Five in a Row and Chess Openings. Every one of the 35 games has both a 3D scene and a 2D watch view that renders from the same `buildArenaScene` model.
- Live coach deck: `POST /matches/{id}/coach`, validated queue, one-shot delivery before the model acts, `coach.message` events and 2D/3D controls; imported replays stay read-only.
- SSRF guard, Fernet-sealed queue payloads, Bearer token auth and local account auth (`MELEE_AUTH=account`: registration/login/logout, HttpOnly cookie sessions, read-only guests, write/origin guards), quotas, rate limits, security headers and audit scripts.
- Opt-in OpenTelemetry tracing across HTTP → queue → worker → runner; `X-Trace-Id` and `/jobs/{jobId}.traceId` on the API, Jaeger-verified for inline and standalone workers.
- Mobile replay gestures on the watch page: pinch zoom (1×–2.5×), one-finger pan while zoomed, reset, and left/right swipe to switch ended matches.

## Depends on the environment

- TextArena is optional. Without it, only the built-in games exist.
- Real models, Redis, ffmpeg, a Docker daemon, browser engines and a production reverse proxy must be accepted on the target machine.
- 3D needs WebGL; without it the page shows a 2D fallback link instead of a blank canvas.
- FakeOpenAI, MockTransport, fakeredis and static Docker checks prove contracts and error handling, not a third party's long-term uptime.
- Windows code signing needs an external certificate (SignPath Foundation or OV/EV). The signing hook is wired into both builds; without the certificate `melee-setup.exe` stays unsigned and SmartScreen warns.

## Deliberately out of scope

- Platform-side model tooling for live matches: browsing, file access, arbitrary function calling, sub-agents. The caller's HTTPAgent owns that. The evaluation board exposes only fixed deterministic tool handlers (calendar, in-memory files, HTTP simulator, read-only SQLite, arithmetic/hex) with no network, no shell, no model-authored code execution; LLM-judge scoring and arbitrary code-execution sandboxes are deliberately not included.
- Anonymous voting, site-wide Elo, multi-tenant accounts, billing, the full TextArena catalogue.
- Multi-team season points, a generic open-ended hosting format, OIDC accounts.

## Re-verify

```bash
bash scripts/verify_all.sh
```

Every gate and what it protects is explained in [QUALITY](QUALITY.md).

## Further reading

- [API](API.md)
- [Architecture](ARCHITECTURE.md)
- [Fairness](FAIRNESS.md)
- [Deploy](DEPLOY.md)
- [Evaluation board](EVALUATION.md)
- [Roadmap](ROADMAP.md)
- [Changelog](../CHANGELOG.md)

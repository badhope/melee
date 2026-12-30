# Benchmark Arena

**English** · [简体中文](zh-CN/BENCHMARK-ARENA.md)

All 45 live games (44 if the optional TextArena package is absent) ship with a 2D watch table and an arena scene from the same `buildArenaScene` model (dedicated where available, generic grid otherwise); 3D supports automatic, low, medium and high quality tiers.

melee now treats well-known AI-vs-AI game benchmarks as a first-class part of the product. A benchmark entry is useful here only when a visitor can do one of two things: **start a real match and watch it**, or **import an external episode and watch it on the same event stream**. The catalogue is exposed by `GET /benchmarks`; `/games` carries `benchmark` and `family` on every game.

## What "live" means

A benchmark game is registered as `live` only after passing all six checks:

1. **Deterministic rules** — `ta.make` / reset / step never calls an LLM moderator or the network.
2. **Verified legal moves** — every action offered to a model is accepted by the engine; the tests enumerate and apply them.
3. **Hidden-information boundary** — public state and each player's `observe()` are clipped separately. Tests inspect every declared hidden key before and after moves and after JSON round-trips.
4. **Terminal & outcome** — every registered game finishes with a default scripted agent inside its turn budget, including multiplayer ranking and team winners.
5. **Broadcast surface** — 2D and 3D scenes, bilingual narration, director cues, recap fact-check and frame rendering all pass parameterised contract tests.
6. **Live smoke** — the 3D page loads at 1440×900 and 390×844 with zero console/page errors for the scene.

## Batch 1 — shipped in 1.14.0

| Game | id | Players | Provenance | What it tests |
|---|---|---|---|---|
| Chess | `chess` | 2 | Kaggle Game Arena / TextArena | long-horizon planning under perfect information |
| Texas Hold'em | `texas-holdem` | 2–4 | Kaggle Game Arena / TextArena Poker | probabilistic reasoning with private cards |
| Secret Mafia / Werewolf proxy | `secret-mafia` | 6–8 | Kaggle Game Arena (Werewolf) / MindGames | hidden roles, day discussion, voting, night actions |
| Liar's Dice | `liars-dice` | 2–4 | TextArena / classic bluffing | bidding under private rolls |
| Ultimate Tic-Tac-Toe | `ultimate-tictactoe` | 2 | Kaggle Game Arena | nested tactical planning |
| Lines of Action | `lines-of-action` | 2 | Kaggle Game Arena | connection game with forced move lengths |
| Colonel Blotto | `colonel-blotto` | 2 | MindGames (NeurIPS 2025) | repeated resource allocation against an adaptive opponent |

Secret Mafia uses TextArena's deterministic `SecretMafia-v0` state machine, not Kaggle's original Werewolf code: night actions and votes are rule-checked, while the day discussion phase accepts free-form text through a dedicated `freeText` channel. It is labelled as a Werewolf proxy rather than claiming bit-for-bit parity.

### Hidden-information fixes that came with batch 1

- **Chess**: `Chess-v0`'s `game_state["valid_moves"]` is a reset-time snapshot; the adapter reads `board.legal_moves` instead, otherwise move two offers the first player's moves. The board is serialised to an 8×8 Unicode grid plus FEN.
- **Poker**: hole cards stay own-only, the five-card deck order is never public, and `set` fields become sorted arrays. Showdown reveals hands.
- **Liar's Dice**: only the current seat sees its `dice_rolls`; public state shows the bid and dice counts.
- **Secret Mafia**: `player_roles` is own-seat only, `votes` and `pending_elimination` stay internal, and team victory travels as the `mafia` / `village` winner id (matching Codenames' team-winner convention).
- **Colonel Blotto**: `fields` and `player_states` are clipped so the second player cannot read the first allocation before committing.
- **JSON safety**: enums, sets, `defaultdict`, and chess board objects are converted before entering public state or the append-only event log.

## Batch 2 (shipped in 1.15.0)

| Game | id | Players | Source | What it tests |
|---|---|---|---|---|
| Battleship | `battleship` | 2 | TextArena `Battleship-v0` (standard 10×10) | Search and information management under hidden fleets |
| Santorini | `santorini` | 2 | TextArena `SantoriniBaseFixed-v0` | 5×5 spatial movement, building and blocking |
| Quantum Tic-Tac-Toe | `quantum-tictactoe` | 2 | TextArena `QuantumTicTacToe-v0` | Entangled spooky marks, cycle collapse and three-in-a-row |
| Iterated Prisoner's Dilemma | `iterated-prisoners-dilemma` | 2 | TextArena / MindGames | Ten rounds of talk and simultaneous choices, cooperation vs defection |

### Fairness and rule-boundary fixes in this batch

- **Battleship**: upstream places fleets with module-level `random` instead of `state.seed`; the adapter seeds it for the reset and restores the global RNG, so the same seed reproduces the same board. Public state exposes only shell marks plus afloat/sunk counts; fleets are revealed only at the end, and each player's view keeps only their own `board` / `tracking_board` / `ship_placements`.
- **Quantum Tic-Tac-Toe**: upstream never settles a board with fewer than two open cells, so several seeds spun to the 25-turn cap; the adapter declares a draw when the player to move has no legal pair. Same-cell, out-of-range and occupied-cell moves are rejected twice — by our exact enumerator and by upstream.
- **Iterated Prisoner's Dilemma**: `decisions` remains private to its owner; pending choices are hidden from the opponent's view, public history, `action.proposed` / `action.applied`, narration and `thought.delta` (`[hidden]` / `secret_action` / private thoughts), and revealed together by `lastRound` once both sides submit. Runner now honours an optional game-defined `public_move_value` so redaction happens at the event layer, not by frontend convention.
- **Santorini**: legal moves come from upstream `valid_moves`, with an equivalent recomputation as fallback (tests assert the two sets match); the board is serialised into 25 height/worker cells shared by 2D and 3D views.
- **Long 3D labels**: text sprites now shrink their font to fit `maxWidth` instead of clipping long titles; four dedicated scenes and 2D table views share the same `buildArenaScene` model.

## Batch 3 (shipped in 1.17.0)

| Game | id | Players | Source | What it tests |
|---|---|---|---|---|
| Dots and Boxes | `dots-and-boxes` | 2 | Kaggle Game Arena / classic combinatorial game (native engine) | Local box completion, extra turns and avoiding third edges |
| Nine Men's Morris | `nine-mens-morris` | 2 | Kaggle Game Arena (native engine) | Long-horizon planning across placing, moving, flying and mill captures |
| Tak | `tak` | 2 | TextArena `Tak-v0` parameters (native engine) | 4×4 stacking, multi-step carries, walls/capstone flattening and roads |

These three games do not depend on TextArena: `dots_and_boxes.py`, `nine_mens_morris.py` and `tak.py` are pure deterministic engines built into melee with JSON-serializable public states and seed-determined first seats. Tak matches TextArena `Tak-v0`'s 4×4 / 15 flats + 1 capstone parameters, but fixes the upstream `set_winner(player_ids=…)` signature error and movement-validation gaps (straight lines, carry limit 4, stack limit 4, wall/capstone blocking, capstone flattening). All three participate in default-agent heuristics and narration/director/recap/frame-render parity tests, and ship dedicated 3D scenes and 2D watch tables.

## Batch 4 (shipped in 1.18.0)

| Game | id | Players | Source | What it tests |
|---|---|---|---|---|
| Clobber | `clobber` | 2 | Kaggle Game Arena (native 5×6 engine) | Capture-only mobility, recaptures and leaving the opponent with no move |
| Five in a Row | `five-in-a-row` | 2 | Kaggle Game Arena (native 10×9 engine) | Five-in-a-row threats and forks on a 90-cell board |
| Chess Openings | `chess-openings` | 2 | Kaggle Game Arena (TextArena Chess-v0 + 20 openings) | Calculation after one of 20 popular two-ply human openings |

Clobber and Five in a Row are pure deterministic engines built into melee. Chess Openings reuses TextArena Chess-v0 rules and legal moves, deterministically plays one of 20 popular two-ply openings chosen by seed, and then lets White move. All three join default-agent, narration, director, recap and frame-render parity tests and reuse the grid 3D board and 2D watch view.

## Batch 5 (shipped in 1.19.0)

| Game | id | Players | Provenance | What it tests |
|---|---|---|---|---|
| Coup | `coup` | 3–6 | Classic tabletop (native engine) | hidden-identity bluffing, challenge and block decisions, coin pressure (coup / assassinate / steal) and card exchange |

Coup is a native pure-function deterministic engine: 15 cards (three copies each of Duke, Assassin, Captain, Ambassador and Contessa), two coins and two hidden influence cards per seat. Public state masks unrevealed roles until the final showdown, `observe()` exposes only the viewer's hand, and the default `CoupAgent` finishes 3–6 seat tables without illegal moves.  It ships with a dedicated 3D round table, a 2D watch table and bilingual phase copy. The same release adds the light-first Matchday Editorial interface, an interactive 3D hero / watch pane and a glass HUD with seat focus and camera shortcuts on the 3D arena. 1.19.1 then rebuilds the 3D stage as the Halo Arena: a floating glass-ring terrace, a 16-segment brass broadcast halo, sculptural identity-monolith pods, a live thought beam and a Coup challenge/block duel shield. 1.19.2 adds an HD texture pack on top of that geometry: twelve generated maps (PBR brushed brass, obsidian floor with baked static AO, etched glass rail, holographic monolith panel) tiered across high / medium / low, with dynamic names, team colours and glow still driven by live 3D state. 1.19.3 polishes that look after a live-round review: darker low-contrast obsidian floor, sparse 24-panel etched glass aligned with the rail posts, darker monolith slabs with higher-contrast labels and subtler pod halos. 1.19.4 furnishes the Coup table: generated card backs for hidden cards, role-patterned faces for revealed cards, a five-card deck, discard pile, enlarged chip stacks and a nine-card floating holo-card ring animated in the main loop.

## Batch 6 (shipped in 2.0.0)

| Game | id | Players | Provenance | What it tests |
|---|---|---|---|---|
| Web Coding Arena | `web-coding` | 2–4 | melee flagship (native deterministic scoring) | same prompt, self-contained HTML; design, interaction, accessibility and brief-fit scoring without executing submitted markup |

## Batch 7 (shipped in 2.17.0) — every planned benchmark title goes native live

The last ten catalogue entries are no longer `planned`: each has a pure-function deterministic engine, default-agent strategy, bilingual prompts/narration, 2D + 3D broadcast surface and contract tests. No TextArena dependency is required for any of them.

| Game | id | Players | Source | What it tests |
|---|---|---|---|---|
| Go | `go` | 2 | Kaggle Game Arena / classic (native 9×9 engine) | capture, suicide ban, simple ko, pass-pass and Chinese area scoring with 5.5 komi |
| Dark Hex | `dark-hex` | 2 | Kaggle Game Arena (native 7×7 engine) | hex connection under hidden stones; probing an enemy stone reveals it and hands over the turn |
| Bargaining | `bargaining` | 2 | Kaggle Game Arena (native engine) | four private-value items, alternating offers/accept/reject, six-offer draw |
| Word Association | `word-association` | 4 (2 teams) | Kaggle Game Arena (native engine) | clue category → six candidates, 3/2/1 points, rotating clue-giver/guesser over four rounds |
| Coin Game | `coin-game` | 4 (2v2) | Kaggle Game Arena (native engine) | two private 6×6 boards, teammate colour preferences, +1/−1 coins, strict inter-team alternation |
| Word Art | `word-art` | 4 (2 teams) | Kaggle Game Arena (native engine) | ASCII artist picks 1 of 10 prebuilt motifs; guesser picks from four candidates, 3/2/1 points |
| Stratego | `stratego` | 2 | TextArena / classic (native 10×10 engine) | hidden 40-piece deployment, scout slides, engineer-defuses-bomb, spy-takes-marshal, flag capture |
| Settlers of Catan | `catan` | 2–4 | TextArena / classic (native engine) | 19-hex island, snake setup, deterministic dice, robber, roads/settlements/cities, 4:1 bank, first to 10 VP |
| Diplomacy | `diplomacy` | 2–4 | Classic tabletop (native engine) | compact 12-territory simultaneous orders: hold/move/support, cut support, bounce, dislodge, majority of centres |
| Avalon / The Resistance | `avalon` | 5–6 | Classic tabletop (native engine) | hidden good/evil roles, team proposals, 5-vote track, 3 missions, Merlin assassination |

Coverage and boundary notes: each engine keeps `observe()` clipped to the viewer (Dark Hex hidden stones, Stratego unrevealed ranks, private Catan nothing extra, Diplomacy pending orders, Avalon roles, Bargaining private values, Word/Art target words, Coin Game opponent board) and all enter `test_games_parity.py` plus `test_benchmark_games_batch5.py` for legality, hidden keys, JSON round-trip, determinism and error branches. The `/benchmarks` catalogue now reports **zero planned entries** and `liveGames == 45` when TextArena is installed (44 otherwise).

## Current library (45 games)

- **Built-in (native, 19)**: `twenty-questions`, `codenames`, `dots-and-boxes`, `nine-mens-morris`, `tak`, `clobber`, `five-in-a-row`, `coup`, `web-coding`, `go`, `dark-hex`, `bargaining`, `word-association`, `word-art`, `coin-game`, `stratego`, `catan`, `diplomacy`, `avalon`.
- **Kaggle Game Arena core**: `chess`, `texas-holdem`, `secret-mafia`, `connect-four`, `checkers`, `othello`, `ultimate-tictactoe`, `lines-of-action`.
- **TextArena (verified deterministic subset)**: `tic-tac-toe`, `connect-four`, `othello`, `nim`, `reverse-tic-tac-toe`, `kuhn-poker`, `game-of-pure-strategy`, `simple-tak`, `wild-tic-tac-toe`, `crusade`, `checkers`, `breakthrough`, `chopsticks`, `alquerque`, `liars-dice`, `ultimate-tictactoe`, `lines-of-action`, `chess`, `texas-holdem`, `secret-mafia`, `battleship`, `santorini`, `quantum-tictactoe`, `iterated-prisoners-dilemma`, `chess-openings`.
- **MindGames**: `colonel-blotto`, `codenames`, `secret-mafia`, `iterated-prisoners-dilemma`.


- **Built-in**: `twenty-questions`, `codenames`, `dots-and-boxes`, `nine-mens-morris`, `tak`, `clobber`, `five-in-a-row`, `coup`, `web-coding`.
- **Kaggle Game Arena core**: `chess`, `texas-holdem`, `secret-mafia`, `connect-four`, `checkers`, `othello`, `ultimate-tictactoe`, `lines-of-action`.
- **TextArena (verified deterministic subset)**: `tic-tac-toe`, `connect-four`, `othello`, `nim`, `reverse-tic-tac-toe`, `kuhn-poker`, `game-of-pure-strategy`, `simple-tak`, `wild-tic-tac-toe`, `crusade`, `checkers`, `breakthrough`, `chopsticks`, `alquerque`, `liars-dice`, `ultimate-tictactoe`, `lines-of-action`, `chess`, `texas-holdem`, `secret-mafia`, `battleship`, `santorini`, `quantum-tictactoe`, `iterated-prisoners-dilemma`, `chess-openings`.
- **MindGames**: `colonel-blotto`, `codenames`, `secret-mafia`, `iterated-prisoners-dilemma`.

## Planned / import-first

None. Every entry in the catalogue is `live` as of 2.17.0; external episode import and the replay viewer remain available for matches played elsewhere.

## API

```http
GET /games        # 45 live games (44 without TextArena); each item has source, benchmark, family
GET /benchmarks   # sources → games (all live), liveCount and totalCount
```

Example item from `/games`:

```json
{"gameId":"chess","label":"国际象棋","players":[2,2],"source":"textarena",
 "benchmark":"Kaggle Game Arena","family":"perfect-info"}
```

`liveBenchmarkEntries` counts entries per benchmark source that are currently playable; the same game can appear under more than one source. `liveGames` is the number of registered games.

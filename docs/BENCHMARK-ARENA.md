# Benchmark Arena

**English** · [简体中文](zh-CN/BENCHMARK-ARENA.md)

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

## Full live library (23 games)

- **Built-in**: `twenty-questions`, `codenames`.
- **Kaggle Game Arena core**: `chess`, `texas-holdem`, `secret-mafia`, `connect-four`, `checkers`, `othello`, `ultimate-tictactoe`, `lines-of-action`.
- **TextArena (verified deterministic subset)**: `tic-tac-toe`, `connect-four`, `othello`, `nim`, `reverse-tic-tac-toe`, `kuhn-poker`, `game-of-pure-strategy`, `simple-tak`, `wild-tic-tac-toe`, `crusade`, `checkers`, `breakthrough`, `chopsticks`, `alquerque`, `liars-dice`, `ultimate-tictactoe`, `lines-of-action`, `chess`, `texas-holdem`, `secret-mafia`.
- **MindGames**: `colonel-blotto`, `codenames`, `secret-mafia`.

## Planned / import-first

The `/benchmarks` catalogue marks everything else `planned` and keeps the gap visible:

- **Go** — full capture, ko, komi and area scoring; external Kaggle replays already fit the episode import path.
- **Stratego** — hidden deployment and battle resolution need their own visibility rules and move enumerator.
- **Settlers of Catan** — four-player resource/trade/build state machine plus a board view and trade-confirmation flow.
- **Battleship, Santorini, Tak, Quantum Tic-Tac-Toe** — candidate TextArena environments awaiting verified legal enumeration, hidden-info tests and scenes.
- **Diplomacy, Avalon / The Resistance, Coup, Iterated Prisoner's Dilemma** — negotiation or communication-heavy designs; replay import first, native play only after a deterministic state machine is verified.
- **Remaining Kaggle Game Arena titles** — Nine Men's Morris, Clobber, Dots and Boxes, Dark Hex, Bargaining, Word Association, Five in a Row, Chess Openings, Coin Game, Word Art.

## API

```http
GET /games        # 23 live games; each item has source, benchmark, family
GET /benchmarks   # sources → games with status live/planned, liveCount and totalCount
```

Example item from `/games`:

```json
{"gameId":"chess","label":"国际象棋","players":[2,2],"source":"textarena",
 "benchmark":"Kaggle Game Arena","family":"perfect-info"}
```

`liveBenchmarkEntries` counts entries per benchmark source that are currently playable; the same game can appear under more than one source. `liveGames` is the number of registered games.

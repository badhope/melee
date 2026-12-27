# Tournaments, Concurrency and Lineups (1.24)

## Season formats
`POST /seasons` accepts `format: "round_robin" | "knockout" | "swiss"`.
- **knockout**: adjacent seeds pair; odd rosters give the last seed a bye (`__bye__`); winners advance automatically after each round (8 players → 7 matches).
- **swiss**: configurable `swissRounds` (default 3); pairings sort by score and never repeat an opponent; the lowest-scoring player without a previous bye receives the bye.
- Swapping `format` is limited to two-player seasons (the standard fixture shape).

## Concurrency and queueing
- `concurrentLimit` (1–8, default 1) is respected by the season runner (worker pool per round) and visible in `GET /seasons/{id}`.
- `priority` (-100–100) controls due-season ordering (higher first, FIFO within same priority); `GET /scheduler` returns `maxConcurrent` plus `queue: {queued, running, seasons}`.
- Interrupted runs resume without duplicating fixtures or results.

## Versioned lineups
- `POST /lineups` `{name, game, specs}` creates version 1; posting the same name/game adds a new version.
- `GET /lineups/{id}?version=N`, `GET /lineups`, `DELETE /lineups/{id}`.
- `POST /matches` accepts `lineupId` (+ optional `lineupVersion`); the created match stores an immutable snapshot at `GET /matches/{id}/lineup`, so editing the lineup never rewrites finished matches.
- `{env:VAR}` references in specs stay unresolved until the worker seals/handles them.

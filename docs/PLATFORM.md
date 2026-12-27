# Platform Guide (2.0)

## Role tokens
Set `MELEE_AUTH=token`, `MELEE_API_TOKENS=name:token,...`, and optionally `MELEE_TOKEN_ROLE_MAP=name:role,...`.
Roles: `admin` (everything), `director` (read, seasons, render, director, lineups, stages, venues, ops), `coach` (read, coach, lineups), `viewer` (read).
- `GET /me` returns the principal, role and permission list.
- Unauthorized actions return HTTP 403 JSON. The web UI calls `/me` and disables controls whose `data-perm` the role lacks, with an explanatory tooltip.
- Legacy single tokens without a map remain `admin`.

## Stage packs
- `POST /stages` validates JSON: `id`, `name`, `brandName`, `colors` (hex hooks: gold/cyan/cyanSoft/space/ambient/accent/accentB/bg/panel), `camera` subset of broadcast/top/side/free, `labels`, `layout` (`arena|studio|broadcast`).
- Invalid packs return 422. Unknown IDs on `arena3d.html?stage=<id>` fall back safely to the default pack.
- `GET /stages`, `GET /stages/{id}`.

## Venues & tables
`POST /venues`, `POST /venues/{venueId}/tables`, `GET /venues/overview`; `venues.html` shows every table as a live mini-player and links each table to its 3D focus view with the venue stage.

## Auditable report bundle
- `GET /matches/{id}/report?format=json|html` includes events, config, insights, localized recap and a SHA256 manifest (per-section + root).
- `POST /reports/verify` and `melee verify-report <file>` recompute hashes and report tampering.
- `GET /matches/{id}/diagnostic?format=json|zip` and `melee diagnose <id>` output redacted diagnostics.
- `melee doctor`, `melee report`, `melee media-gc` complete the CLI surface.

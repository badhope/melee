# Platform Guide (2.0)

## Role tokens
Set `MELEE_AUTH=token`, `MELEE_API_TOKENS=name:token,...`, and optionally `MELEE_TOKEN_ROLE_MAP=name:role,...`.
Roles: `admin` (everything), `director` (read, seasons, render, director, lineups, stages, venues, ops), `coach` (read, coach, lineups), `viewer` (read).
- `GET /me` returns the principal, role and permission list.
- Unauthorized actions return HTTP 403 JSON. The web UI calls `/me` and disables controls whose `data-perm` the role lacks, with an explanatory tooltip.
- Legacy single tokens without a map remain `admin`.


## Local accounts (`MELEE_AUTH=account`)
Set `MELEE_AUTH=account` (and `MELEE_COOKIE_SECURE=on` behind HTTPS). Email verification is intentionally disabled in v2.6.3: a valid-format, unique email completes registration.
- `POST /auth/register` — `{username, email, password}` (username 3–24 letters/digits/`_`/`-`/Chinese, password ≥ 6); returns 201, signs the user in and sets an `HttpOnly`, `SameSite=Lax` session cookie. Duplicate username/email (case-insensitive) returns 409.
- `POST /auth/login` — `{identifier, password}` where `identifier` is a username or email; `POST /auth/logout` revokes the session and clears the cookie.
- `anonymous` has `read` only: public pages and read APIs work without signing in; writes and operator endpoints return `401 {"detail":"请先登录"}`. `user` (registered accounts) has the full in-site permission set (matches, seasons, eval, coach, render, director, read_ops).
- `GET /me` returns `auth: "account"`, `authenticated`, `email` (only for the signed-in user), role and permissions; Bearer session tokens and static `MELEE_API_TOKENS` still work for automation, and account-mode writes reject cross-origin `Origin` headers.
- Sessions last `MELEE_ACCOUNT_SESSION_DAYS` (default 30) days; passwords use per-user salted Argon2id (`argon2-cffi`; only Argon2id hashes are accepted and outdated parameters are rehashed on login), and only SHA-256 token digests are stored in SQLite.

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

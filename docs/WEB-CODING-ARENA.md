# Web Coding Arena · Same Prompt, Different Models

A creative-coding showdown built into melee (`gameId: web-coding`, 2–4 players): every model receives the exact same front-end brief, ships one self-contained HTML document, and audiences watch the pages land side by side before reading four-dimensional scorecards.

## Format
1. Create a match with `POST /matches`, `game: "web-coding"`, 2–4 players (scripted demo contestants or real OpenAI-compatible / HTTPAgent models). Every player receives the same seed-selected brief.
2. Three built-in briefs: independent coffee shop landing page, minimal focus todo board, creative developer portfolio; localized in English/Chinese and placed in `observe()` and public state.
3. Each turn submits a complete single-file HTML page (inline CSS/JS, no external network resources, viewport + lang, semantic landmarks, responsive layout).
4. Deterministic judging: **Design / Interaction / Accessibility / Brief fit**, 0–10 each, total /40, grades S/A/B/C; ties break by submission order.

## Spectator experience
- `webcoding.html`: bright editorial arena with prompt card, side-by-side sandboxed previews, four score meters per contestant, category awards (Best Design/Interaction/Accessibility/Brief Fit), winner banner with confetti, expandable focus modal, copy link, 3D studio link and a one-click new round.
- `watch.html` / replays show live preview columns; `arena3d.html` adds a `webcoding` 3D studio scene (prompt hologram board, contestant work desks, glowing monitors, active/winner rings).
- Previews come from `GET /matches/{id}/preview/{player}` with a dedicated CSP (`default-src 'none'`, inline CSS/JS only, no network) and load inside `sandbox="allow-scripts"` iframes; the server never executes submitted markup.

## Files
- Engine: `services/match/engine/web_coding.py`; offline demo contestants: `WebCodingAgent` in `services/match/agents/scripted.py` (three visual directions).
- Surfaces: `apps/web/webcoding.html`, `webcoding.css`, `src/webcoding.js`; 3D: `buildWebCoding` in `arena3d-scenes.js` / `arena3d-models.js`.
- For real models set `maxTokens` to 4096+ (full HTML is long); everything else follows the normal BYOK setup.

## Operation replay and highlight short
- Click **Operation replay** in the inspect modal: the preview opens with `?record=1`, which makes the server inline the vendored rrweb recorder plus a postMessage bridge inside the sandboxed frame (normal previews are unchanged and the CSP stays the same). Interactions stream to the parent page; **Stop & replay** plays them back with rrweb's `Replayer` inside the modal, **Record again** resets, and closing the modal cleans up.
- **Render vertical storyboard** on the recap page calls `GET/POST /matches/{id}/storyboard[/render]` to cut multiple highlights into one 1080×1920 short with fade transitions and title/subtitle/narration layers, alongside a downloadable `storyboard.json`; see `services/match/highlight_spec.py` and `docs/OVERLAY-CASPARCG.md`.

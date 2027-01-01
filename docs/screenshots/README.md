# Screenshots and motion

Every image here is captured by Playwright against a locally running instance at the current version, with real matches, a real season, real evaluation runs and a real joint consultation. Nothing is a mock-up and no number is typed by hand.

Two sets of twelve, one per UI language:

| # | File | What it shows |
|---|---|---|
| 01 | `01-home.png` | Home: hero, live matches, match library, 14-day activity and leaderboard |
| 02 | `02-watch.png` | Broadcast watch page: board, inner monologue, commentary and event timeline |
| 03 | `03-arena3d-chess.jpg` | 3D arena, chess, high quality: camera rail, pieces, confetti and commentary |
| 04 | `04-arena3d-poker.jpg` | 3D arena, Texas Hold'em: dedicated felt table, cards, chips, player pods |
| 05 | `05-consult3d.jpg` | 3D joint consultation stage: pods, scorecards, progress arches |
| 06 | `06-eval-board.png` | Evaluation board: leaderboard, radar profile and nine hard tracks |
| 07 | `07-webcoding.png` | Web Coding Arena: same brief, three models side by side |
| 08 | `08-recap.png` | Match recap: key moments, player data and per-role contribution |
| 09 | `09-season.png` | Season standings, fixtures and cross-season archive |
| 10 | `10-director.png` | Director console: live events, camera presets and a pushed manual cut |
| 11 | `11-mobile-home.png` | Mobile home at 390×844 |
| 12 | `12-mobile-watch.png` | Mobile replay: pinch to zoom, drag to pan |

Folders: `en/` (English UI) and `zh/` (Simplified Chinese UI).

## Motion tour

`../video/demo-en.gif` and `../video/demo-zh.gif` are the animated README tours (≈24 s, 900 px wide, 10 fps), each with a matching `demo-*.mp4` (1280×720, H.264). They are recorded from a real browser session: home → chess replay scrub → 3D arena auto-orbit → 3D joint consultation auto-orbit → evaluation board → Web Coding Arena.

## Reproduce

One isolated instance per language keeps live cards, seasons and player names from crossing languages. In account mode, register a throwaway user and export its session cookie as `MELEE_COOKIE` (never commit it):

```bash
MELEE_DB=/tmp/melee-en.db MELEE_AUTH=account MELEE_COOKIE_SECURE=off \
  MELEE_SECRET_KEY=... MELEE_ALLOW_PRIVATE_ENDPOINTS=1 \
  python scripts/serve.py --port 8123

# register via POST /auth/register, then:
export MELEE_COOKIE="melee_session=..."
python scripts/seed_demo.py --api http://127.0.0.1:8123 --season demo-2027 --lang en
python scripts/seed_eval_demo.py --api http://127.0.0.1:8123     # prints consultationId
python scripts/capture_gallery.py --api http://127.0.0.1:8123 --lang en \
  --season demo-2027 --consultation con_xxx
python scripts/record_walkthrough.py --api http://127.0.0.1:8123 --lang en \
  --consultation con_xxx
```

Use `--lang zh` against a separate database for the Chinese set. Both capture scripts fail if any page logs a console or page error. `record_walkthrough.py` needs Playwright Chromium and ffmpeg; `capture_gallery.py` fails loudly when a 3D page cannot start WebGL. `scripts/make_brand_assets.py` then renders the hero and social cards from `03-arena3d-chess.jpg`.

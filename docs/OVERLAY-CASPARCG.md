# OBS / CasparCG overlay template contract

`/overlay.html` is melee's transparent broadcast overlay. It works as an OBS Browser Source and as a CasparCG HTML Producer template. It only reads the event stream; the visual semantics come from the shared `view.js` reducer used by the watch page.

## URL

```
/overlay.html?match=<matchId>&lang=zh&preview=1
```

| Param | Meaning |
| --- | --- |
| `match` | Match ID; defaults to the last match watched on this device |
| `lang` | `zh` / `en`; defaults to the browser language |
| `preview` | `1` adds an opaque dark backdrop for browser preview; transparent by default |
| `token` | Media/read token when auth is enabled |

The DOM surface stays stable (`.ob-panel`, `.ob-board`, `.ob-last`, `.ob-narr`) so OBS custom CSS or external scripts can keep targeting it.

## Lifecycle (CasparCG HTML template contract)

After load the page exposes `window.meleeOverlay`; for compatibility with the default CasparCG template convention, `window.update`, `window.play` and `window.stop` alias the same functions.

```js
window.meleeOverlay.update({ matchId: 'm_123', lang: 'zh' }, false)
window.meleeOverlay.play()
window.meleeOverlay.stop()
window.meleeOverlay.getState()
// => { ok, version: 1, playing, matchId, lang, status, seq, events, connected }
```

### `update(data, debug)` fields

| Field | Type | Behaviour |
| --- | --- | --- |
| `matchId` | string | Switch match, clear the view and refetch the event stream (`stop()` state only updates the waiting frame) |
| `lang` | `'zh' \| 'en'` | Switch language and redraw |
| `preview` | boolean | Toggle `body.preview` |
| `visible` | boolean | Hide the panels while keeping state when `false` |
| `view` | object | Replace the view snapshot directly (offline/control-room push mode) |
| `event` | object | Merge one event through `reduce(view, event)` |

Invalid `data` (non-object/array) never throws; it returns `{ ok: false, error: 'invalid-data', ...getState() }`.

### Events (optional)

- `meleeoverlay:update` — `detail = { keys, debug, matchChanged }`
- `meleeoverlay:play` — `detail = { resumed }`
- `meleeoverlay:stop` — `detail = { wasPlaying }`

## State semantics

- `play()` resumes the SSE stream (re-fetching the latest 320 events after `stop()`).
- `stop()` disconnects SSE and clears reconnect timers but keeps the last rendered frame so OBS/CasparCG never cuts to black.
- Reconnect timers are suppressed while stopped; `play()` restores them.
- Repeated `play()` / `stop()` calls are idempotent; unload cleans up the connection.

See `docs/zh-CN/OVERLAY-CASPARCG.md` for the Chinese version.
# Embed SDK v1

`embed-sdk.js` mounts a whitelisted-origin iframe of `/watch.html?match=…&embed=1&sdk=1` and speaks a versioned `postMessage` protocol.

```html
<script src="https://melee.example/embed-sdk.js"></script>
<div id="host"></div>
<script>
  const embed = MeleeEmbed.mount(document.getElementById('host'), {
    origin: 'https://melee.example',
    matchId: 'm_123',
    onReady: () => embed.pause(),
    onEvent: (event) => console.log(event.seq, event.type),
    onEnded: ({ winner }) => console.log('winner', winner),
    onRejected: (origin) => console.warn('blocked origin', origin),
  })
</script>
```

## Parent → iframe (`source: "melee-parent"`, `version: 1`)
`play`, `pause`, `seek` (`eventSeq`), `setLang` (`lang: "en" | "zh"`).

- Controls sent before the iframe emits `ready` are queued FIFO and flushed once on `ready` (no dropped or reordered messages).
- `play` and `pause` are explicit, non-toggle controls: `play` resumes playback, `pause` enters the paused/replay state; `seek(eventSeq)` jumps and pauses; `setLang` also updates the iframe document's `<html lang>`.

## iframe → parent (`source: "melee-embed"`, `version: 1`)
`ready`, `event` (full event payload), `ended` (`{ matchId, winner }`).

## Security
- The parent accepts messages only from its own iframe window and the configured `origin`/`allowOrigins`; other origins trigger `onRejected` and are ignored.
- The child accepts control messages only from `window.parent` and pins the first handshake origin.
- Unknown versions or mismatched `matchId` are dropped.
- See `apps/web/embed-demo.html` for a live third-party host example (embed, control playback and open the audit report); `apps/web/test/player.test.mjs` covers the player-side explicit play/pause state transitions.

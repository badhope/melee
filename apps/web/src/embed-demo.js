import { el } from './api.js'

const params = new URLSearchParams(location.search)
const matchId = params.get('match') || params.get('matchId') || ''
const origin = params.get('origin') || location.origin
const log = el('embedLog')
const status = el('embedStatus')
let embed = null

function note(message) {
  log.textContent = `${message}\n${log.textContent}`.slice(0, 4000)
}

if (!matchId) {
  status.textContent = 'Add ?match=<matchId> to embed a match; trying the latest archived match…'
  fetch(`${origin}/archive?limit=1`).then((r) => r.json()).then((data) => {
    const first = data.items && data.items[0]
    if (first) location.replace(`?match=${encodeURIComponent(first.matchId)}`)
  }).catch(() => {})
} else if (window.MeleeEmbed) {
  embed = window.MeleeEmbed.mount(el('embedHost'), {
    origin,
    matchId,
    onReady: () => { status.textContent = `SDK ready · match ${matchId}`; note('ready') },
    onEvent: (event) => note(`event #${event && event.seq} ${event && event.type}`),
    onEnded: (payload) => { status.textContent = `Match ended · winner ${payload.winner || '—'}`; note('ended') },
    onRejected: (badOrigin) => note(`rejected message from unexpected origin: ${badOrigin}`),
  })
  el('embedPlay').onclick = () => embed.play()
  el('embedPause').onclick = () => embed.pause()
  el('embedSeek').onclick = () => embed.seek(5)
  el('embedLang').onclick = () => embed.setLang('zh')
  el('embedReport').href = `${origin}/matches/${encodeURIComponent(matchId)}/report?format=html`
  status.textContent = `Embedding match ${matchId}`
} else {
  status.textContent = 'embed-sdk.js failed to load'
}

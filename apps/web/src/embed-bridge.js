// In-page half of the embed SDK v1 postMessage contract.
// The child only accepts messages whose event.source is its parent window,
// and only accepts the parent origin announced by the first handshake (if any).
export const EMBED_SDK_VERSION = 1

export function initEmbedBridge({ getMatchId, onControl } = {}) {
  const params = new URLSearchParams(location.search)
  if (params.get('embed') !== '1') return null
  const parentWindow = window.parent
  if (!parentWindow || parentWindow === window) return null
  let active = true
  let parentOrigin = null

  const post = (type, payload = {}) => {
    if (!active || !parentWindow || !parentWindow.postMessage) return
    const matchId = typeof getMatchId === 'function' ? getMatchId() : ''
    parentWindow.postMessage(
      { source: 'melee-embed', version: EMBED_SDK_VERSION, type, matchId, payload },
      parentOrigin || '*',
    )
  }

  const onMessage = (event) => {
    if (!active || event.source !== parentWindow) return
    const data = event.data
    if (!data || data.source !== 'melee-parent' || data.version !== EMBED_SDK_VERSION) return
    const matchId = typeof getMatchId === 'function' ? getMatchId() : ''
    if (data.matchId && matchId && data.matchId !== matchId) return
    if (!parentOrigin && event.origin && event.origin !== 'null') parentOrigin = event.origin
    const handler = onControl && onControl[data.type]
    if (typeof handler === 'function') handler(data)
  }

  window.addEventListener('message', onMessage)
  post('ready', { sdk: EMBED_SDK_VERSION })
  return {
    emitEvent: (event) => post('event', { event }),
    emitEnded: (payload) => post('ended', payload || {}),
    dispose: () => {
      active = false
      window.removeEventListener('message', onMessage)
    },
  }
}
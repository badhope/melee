/* melee embed SDK v1 — dependency-free UMD build.
 * Usage: MeleeEmbed.mount(container, { origin, matchId, lang, onEvent, onEnded, onRejected })
 * Protocol: versioned postMessage contract (source: melee-embed <-> melee-parent).
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory()
  else root.MeleeEmbed = factory()
})(typeof window !== 'undefined' ? window : globalThis, function () {
  const VERSION = 1
  const ALLOWED_CONTROL = ['play', 'pause', 'seek', 'setLang']

  function normalizeOrigin(value) {
    if (!value) return ''
    try {
      return new URL(value).origin
    } catch {
      return ''
    }
  }

  function mount(container, options) {
    const opts = options || {}
    const origin = normalizeOrigin(opts.origin || '')
    if (!container || !opts.matchId || !origin) throw new Error('MeleeEmbed.mount needs container, matchId and a valid origin')
    const allowedOrigins = [origin].concat(
      Array.isArray(opts.allowOrigins) ? opts.allowOrigins.map(normalizeOrigin).filter(Boolean) : []
    )
    const iframe = document.createElement('iframe')
    iframe.title = opts.title || 'melee match embed'
    iframe.setAttribute('allow', 'fullscreen; autoplay')
    iframe.style.width = '100%'
    iframe.style.height = (opts.height || '620px')
    iframe.style.border = '0'
    const params = new URLSearchParams({ match: opts.matchId, embed: '1', sdk: '1' })
    if (opts.lang) params.set('lang', opts.lang)
    if (opts.theme) params.set('theme', opts.theme)
    if (opts.token) params.set('token', opts.token)
    iframe.src = origin + '/watch.html?' + params.toString()
    container.appendChild(iframe)

    let ready = false
    const pending = []

    function send(type, payload) {
      if (!ALLOWED_CONTROL.includes(type)) return false
      const message = { source: 'melee-parent', version: VERSION, type: type, matchId: opts.matchId }
      if (payload && typeof payload === 'object') Object.assign(message, payload)
      if (!ready) {
        pending.push(message)
        return true
      }
      iframe.contentWindow.postMessage(message, origin)
      return true
    }

    function onMessage(event) {
      if (!event || event.source !== iframe.contentWindow) return
      if (allowedOrigins.indexOf(event.origin) === -1) {
        if (typeof opts.onRejected === 'function') opts.onRejected(event.origin)
        return
      }
      const data = event.data
      if (!data || data.source !== 'melee-embed') return
      if (data.version !== VERSION) return
      if (data.matchId && data.matchId !== opts.matchId) return
      if (data.type === 'ready') {
        ready = true
        while (pending.length) {
          var queued = pending.shift()
          iframe.contentWindow.postMessage(queued, origin)
        }
        if (typeof opts.onReady === 'function') opts.onReady(data.payload || {})
      } else if (data.type === 'event') {
        if (typeof opts.onEvent === 'function') opts.onEvent(data.payload && data.payload.event)
      } else if (data.type === 'ended') {
        if (typeof opts.onEnded === 'function') opts.onEnded(data.payload || {})
      }
    }

    window.addEventListener('message', onMessage)
    const controls = {
      ready: function () { return ready },
      iframe: iframe,
      play: function () { return send('play') },
      pause: function () { return send('pause') },
      seek: function (eventSeq) { return send('seek', { eventSeq: Number(eventSeq) }) },
      setLang: function (lang) { return send('setLang', { lang: lang }) },
      destroy: function () {
        window.removeEventListener('message', onMessage)
        if (iframe.parentNode) iframe.parentNode.removeChild(iframe)
      },
    }
    return controls
  }

  return { version: VERSION, mount: mount, normalizeOrigin: normalizeOrigin }
})
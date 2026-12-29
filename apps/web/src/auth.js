// Account UI helpers: login links, topbar account menu and guest/member state.
import { apiBase, authHeaders } from './api.js'
import { t } from './i18n.js'

export function isAccountMode(me) {
  return Boolean(me && me.auth === 'account')
}

export function isAnonymousAccount(me) {
  return isAccountMode(me) && !me.authenticated
}

export function loginUrl(next = '') {
  const url = new URL('login.html', location.href)
  const target = String(next || (location.pathname + location.search)).trim()
  if (target && !target.startsWith('/login.html')) url.searchParams.set('next', target)
  const lang = new URLSearchParams(location.search).get('lang')
  if (lang) url.searchParams.set('lang', lang)
  return `${url.pathname}${url.search}`
}

export function safeNext(raw) {
  const value = String(raw || '').trim()
  // Only same-origin absolute paths are allowed. Checking startsWith('/') is
  // not enough: browsers normalise `/\\evil.com` (backslash) to a
  // protocol-relative URL, which would turn login into an open redirect.
  if (!value || !value.startsWith('/') || value.startsWith('//') || /[\\\u0000-\u001f\u007f]/.test(value)) {
    return 'index.html'
  }
  try {
    const base = 'https://melee.invalid'
    const target = new URL(value, base)
    if (target.origin !== base) return 'index.html'
    if (target.pathname === '/login.html' || target.pathname.endsWith('/login.html')) return 'index.html'
    return `${target.pathname}${target.search}${target.hash}`
  } catch {
    return 'index.html'
  }
}

export function mountAccountMenu(me) {
  if (!isAccountMode(me)) return
  let box = document.getElementById('accountBox')
  if (!box) {
    box = document.createElement('span')
    box.id = 'accountBox'
    box.className = 'account-box'
    const topbar = document.querySelector('.topbar') || document.getElementById('topbar')
    if (topbar) {
      const anchor = topbar.querySelector('.langbox') || topbar.querySelector('#themeSwitch')
      if (anchor) topbar.insertBefore(box, anchor)
      else topbar.appendChild(box)
    } else if (document.querySelector('header')) {
      document.querySelector('header').appendChild(box)
    }
  }
  box.replaceChildren()
  if (me.authenticated) {
    const name = document.createElement('span')
    name.className = 'account-name'
    name.textContent = me.name || ''
    name.title = me.email || me.name || ''
    const logout = document.createElement('button')
    logout.type = 'button'
    logout.className = 'btn sm ghost account-logout'
    logout.textContent = t('auth.logout')
    logout.onclick = async () => {
      logout.disabled = true
      try {
        await fetch(`${apiBase()}/auth/logout`, {
          method: 'POST',
          headers: authHeaders(),
          credentials: 'same-origin',
        })
      } catch {
        /* 网络失败也刷新，服务端会清掉可清理的会话 */
      }
      location.reload()
    }
    box.append(name, logout)
  } else {
    const link = document.createElement('a')
    link.className = 'btn sm account-login'
    link.href = loginUrl()
    link.textContent = t('auth.loginCta')
    box.appendChild(link)
  }
}

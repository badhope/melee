// Client-side role guard: fetch /me and disable actions the current role cannot use.
// The server remains the source of truth; this only hides/disables impossible UI.
import { apiBase, authHeaders, setAuthMode } from './api.js'
import { isAnonymousAccount, loginUrl, mountAccountMenu } from './auth.js'
import { t } from './i18n.js'

export const ROLE_LABELS = {
  admin: 'Admin',
  director: 'Director',
  coach: 'Coach',
  viewer: 'Viewer',
  user: 'Member',
  anonymous: 'Guest',
}

let cached = null

export async function loadMe() {
  if (cached) return cached
  try {
    const response = await fetch(`${apiBase()}/me`, {
      headers: authHeaders(),
      credentials: 'same-origin',
    })
    if (!response.ok) return null
    cached = await response.json()
    if (cached?.auth) setAuthMode(cached.auth)
    return cached
  } catch {
    return null
  }
}

export function can(me, permission) {
  if (!me) return true
  const permissions = Array.isArray(me.permissions) ? me.permissions : []
  return permissions.includes('*') || permissions.includes(permission)
}

export function applyRoleGuard(me) {
  if (!me) return
  const anonymous = isAnonymousAccount(me)
  document.documentElement.dataset.role = me.role || 'anonymous'
  document.querySelectorAll('[data-perm]').forEach((element) => {
    const allowed = can(me, element.dataset.perm)
    if (allowed) return
    if ('disabled' in element) element.disabled = true
    element.setAttribute('aria-disabled', 'true')
    element.dataset.permissionDenied = element.dataset.perm
    element.title = anonymous
      ? t('auth.loginToUse')
      : t('auth.roleDenied', { role: me.role, perm: element.dataset.perm })
    element.classList.add('perm-denied')
    if (anonymous && element.tagName === 'A' && !element.dataset.authBound) {
      element.dataset.authBound = '1'
      element.addEventListener('click', (event) => {
        event.preventDefault()
        location.href = loginUrl()
      })
    }
  })
  const badge = document.getElementById('roleBadge')
  if (badge) {
    if (me.role === 'user') badge.textContent = t('auth.memberBadge')
    else if (me.role === 'anonymous') badge.textContent = t('auth.guestBadge')
    else badge.textContent = ROLE_LABELS[me.role] || me.role
  }
}

export async function initRoleGuard({ account = true } = {}) {
  const me = await loadMe()
  applyRoleGuard(me)
  if (account) mountAccountMenu(me)
  return me
}

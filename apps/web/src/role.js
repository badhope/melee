// Client-side role guard: fetch /me and disable actions the current role cannot use.
// The server remains the source of truth; this only hides/disables impossible UI.
import { api, authHeaders, apiBase } from './api.js'

export const ROLE_LABELS = {
  admin: 'Admin',
  director: 'Director',
  coach: 'Coach',
  viewer: 'Viewer',
}

let cached = null

export async function loadMe() {
  if (cached) return cached
  try {
    const response = await fetch(`${apiBase()}/me`, { headers: authHeaders() })
    if (!response.ok) return null
    cached = await response.json()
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
  document.documentElement.dataset.role = me.role || 'admin'
  document.querySelectorAll('[data-perm]').forEach((element) => {
    const allowed = can(me, element.dataset.perm)
    if (allowed) return
    if ('disabled' in element) element.disabled = true
    element.setAttribute('aria-disabled', 'true')
    element.dataset.permissionDenied = element.dataset.perm
    element.title = `Role ${me.role} cannot use ${element.dataset.perm}`
  })
  const badge = document.getElementById('roleBadge')
  if (badge) badge.textContent = ROLE_LABELS[me.role] || me.role
}

export async function initRoleGuard() {
  const me = await loadMe()
  applyRoleGuard(me)
  return me
}
// Stage packs: validated colour hooks, brand label and camera presets.
// Shared by the 3D arena and the OBS overlay so both read one operator config.
import { apiBase, authHeaders } from './api.js'

const COLOR_VARS = {
  gold: '--a3-gold',
  cyan: '--a3-cyan',
  cyanSoft: '--a3-cyan-soft',
  space: '--a3-space',
  ambient: '--a3-ambient',
  accent: '--a',
  accentB: '--b',
  bg: '--bg',
  panel: '--panel',
}

export async function fetchStagePack(stageId) {
  if (!stageId) return null
  const response = await fetch(`${apiBase()}/stages/${encodeURIComponent(stageId)}`, { headers: authHeaders() })
  if (!response.ok) throw new Error(`stage ${stageId} unavailable (${response.status})`)
  return response.json()
}

export function applyStagePack(stage) {
  if (!stage || typeof stage !== 'object') return null
  const root = document.documentElement
  root.dataset.stage = String(stage.id || 'default')
  const colors = stage.colors && typeof stage.colors === 'object' ? stage.colors : {}
  for (const [key, cssVar] of Object.entries(COLOR_VARS)) {
    if (typeof colors[key] === 'string') root.style.setProperty(cssVar, colors[key])
  }
  if (stage.brandName) {
    const brand = document.querySelector('.a3-brand span')
    if (brand) brand.textContent = stage.brandName
  }
  const cameras = Array.isArray(stage.camera) && stage.camera.length ? new Set(stage.camera) : null
  document.querySelectorAll('.a3-cam[data-camera]').forEach((button) => {
    const camera = button.dataset.camera
    const visible = !cameras || cameras.has(camera)
    button.hidden = !visible
    button.disabled = !visible
  })
  return stage
}

export function stageFromQuery() {
  try {
    return new URLSearchParams(location.search).get('stage') || ''
  } catch {
    return ''
  }
}
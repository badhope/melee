// Safe localStorage access: privacy modes, sandboxed iframes and disabled
// storage all throw on access; page boot must degrade, never blank out.
export function readStored(key) {
  try {
    const storage = globalThis.localStorage
    return storage ? storage.getItem(key) : null
  } catch {
    return null
  }
}

export function writeStored(key, value) {
  try {
    const storage = globalThis.localStorage
    if (!storage) return false
    storage.setItem(key, String(value))
    return true
  } catch {
    return false
  }
}

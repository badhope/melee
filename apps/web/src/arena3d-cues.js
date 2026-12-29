// 非棋类专用场景的「关键事件 → 舞台特效 cue」纯函数层。
// 场景模型只负责摆盘；这里只对比前后两份公开状态快照，找出淘汰/命中/翻牌/
// 掉骰等瞬间，输出与 Three.js 无关的 cue 描述，由 arena3d.js 解析成世界坐标、
// cannon-es 刚体碎屑与镜头冲击。纯函数可在 Node 里直接测试。

const TOKEN_RED = '--a3-red'
const TOKEN_CYAN = '--a3-cyan'
const TOKEN_GOLD = '--a3-gold'
const TOKEN_WHITE = '--a3-white-soft'

function seatNumber(value) {
  const n = Number(value)
  return Number.isFinite(n) ? n : null
}

function sortedNumericKeys(object) {
  if (!object || typeof object !== 'object') return []
  return Object.keys(object)
    .filter((key) => Number.isFinite(Number(key)))
    .sort((a, b) => Number(a) - Number(b))
}

function gridToRows(grid) {
  if (!Array.isArray(grid)) return []
  const size = grid.length
  const rows = new Array(size)
  for (let r = 0; r < size; r += 1) {
    const row = Array.isArray(grid[r]) ? grid[r] : []
    let text = ''
    for (let c = 0; c < row.length; c += 1) {
      const mark = row[c] === 'X' ? 'X' : row[c] === 'O' ? 'O' : '~'
      text += mark
    }
    rows[r] = text
  }
  return rows
}

/** 从当前观战 view 抽出该赛制与特效有关的紧凑状态；无该状态时返回 null。 */
export function cueSnapshot(view, kind) {
  if (!view || !kind) return null
  const gs = view.gameState || {}
  const status = String(view.status || '')
  switch (kind) {
    case 'coup': {
      if (!Array.isArray(gs.alive) || !gs.alive.length) return null
      const hands = Array.isArray(gs.hands) ? gs.hands : []
      const revealed = hands.map((seat) => (
        Array.isArray(seat) ? seat.filter((card) => card && card.revealed).length : 0
      ))
      return { status, alive: gs.alive.map(Boolean), revealed }
    }
    case 'mafia': {
      if (!Array.isArray(gs.alive_players)) return null
      const alive = gs.alive_players
        .map(seatNumber)
        .filter((n) => n !== null)
        .sort((a, b) => a - b)
      return { status, phase: String(gs.phase || ''), alive }
    }
    case 'battleship': {
      if (!Array.isArray(gs.waters) || gs.waters.length < 2) return null
      return {
        status,
        size: Math.max(2, Number(gs.size) || 10),
        waters: gs.waters.map(gridToRows),
        sunk: Array.isArray(gs.sunk) ? gs.sunk.map((list) => (Array.isArray(list) ? list.length : 0)) : [0, 0],
      }
    }
    case 'liars': {
      if (!gs.remaining_dice || typeof gs.remaining_dice !== 'object') return null
      const keys = sortedNumericKeys(gs.remaining_dice)
      if (!keys.length) return null
      return { status, dice: keys.map((key) => Number(gs.remaining_dice[key]) || 0) }
    }
    case 'codenames': {
      const board = gs.board || (Array.isArray(view.board) ? view.board : null)
      if (!Array.isArray(board) || !board.length) return null
      const cols = Math.max(1, Math.round(Math.sqrt(board.length)))
      const cells = board.map((cell) => (
        cell && cell.revealed ? String(cell.color || 'neutral') : ''
      ))
      return { status, cols, cells }
    }
    default:
      return null
  }
}

function coupCues(prev, next) {
  const cues = []
  const seats = Math.max(prev.alive.length, next.alive.length)
  for (let seat = 0; seat < seats; seat += 1) {
    const wasAlive = Boolean(prev.alive[seat])
    const isAlive = Boolean(next.alive[seat])
    if (wasAlive && !isAlive) {
      cues.push({
        reason: 'eliminated',
        target: { seat },
        colorToken: TOKEN_RED,
        count: 8,
        scale: 1.18,
        spread: 0.34,
        up: 3.0,
        ttl: 2.6,
        impact: 0.82,
      })
      continue
    }
    const before = Number(prev.revealed?.[seat]) || 0
    const after = Number(next.revealed?.[seat]) || 0
    if (after > before) {
      cues.push({
        reason: 'reveal',
        target: { seat },
        colorToken: TOKEN_GOLD,
        count: 6,
        scale: 0.98,
        spread: 0.26,
        up: 2.7,
        ttl: 2.2,
        impact: 0.32,
      })
    }
  }
  return cues
}

function mafiaCues(prev, next) {
  const cues = []
  const alive = new Set(next.alive)
  const night = /night/i.test(next.phase)
  for (const seat of prev.alive) {
    if (alive.has(seat)) continue
    cues.push({
      reason: 'eliminated',
      target: { seat },
      colorToken: night ? TOKEN_CYAN : TOKEN_RED,
      count: 8,
      scale: 1.18,
      spread: 0.34,
      up: 3.0,
      ttl: 2.6,
      impact: 0.78,
    })
  }
  return cues
}

function battleshipPoint(seat, row, col, size) {
  const spacing = Math.min(0.29, 2.65 / Math.max(1, size - 1))
  const centerX = seat === 0 ? -1.55 : 1.55
  const centerZ = 0.16
  return {
    x: centerX + (col - (size - 1) / 2) * spacing,
    z: centerZ + (row - (size - 1) / 2) * spacing,
  }
}

function battleshipCues(prev, next) {
  const cues = []
  const size = next.size || 10
  for (let seat = 0; seat < 2; seat += 1) {
    const beforeRows = prev.waters?.[seat] || []
    const afterRows = next.waters?.[seat] || []
    for (let r = 0; r < afterRows.length; r += 1) {
      const beforeRow = beforeRows[r] || ''
      const afterRow = afterRows[r] || ''
      for (let c = 0; c < afterRow.length; c += 1) {
        if (beforeRow[c] === 'X' || afterRow[c] !== 'X') continue
        const point = battleshipPoint(seat, r, c, size)
        cues.push({
          reason: 'hit',
          target: { local: [point.x, point.z] },
          colorToken: TOKEN_RED,
          count: 6,
          scale: 0.92,
          spread: 0.2,
          up: 2.4,
          ttl: 2.0,
          impact: 0.44,
        })
      }
    }
    const sunkBefore = Number(prev.sunk?.[seat]) || 0
    const sunkAfter = Number(next.sunk?.[seat]) || 0
    if (sunkAfter > sunkBefore) {
      const point = battleshipPoint(seat, (size - 1) / 2, (size - 1) / 2, size)
      cues.push({
        reason: 'sunk',
        target: { local: [point.x, point.z] },
        colorToken: TOKEN_GOLD,
        count: 9,
        scale: 1.24,
        spread: 0.42,
        up: 3.1,
        ttl: 2.8,
        impact: 0.9,
      })
    }
  }
  return cues
}

function liarsCues(prev, next) {
  const cues = []
  const seats = Math.max(prev.dice.length, next.dice.length)
  for (let seat = 0; seat < seats; seat += 1) {
    const before = Number(prev.dice[seat]) || 0
    const after = Number(next.dice[seat]) || 0
    if (after < before) {
      cues.push({
        reason: 'lost-die',
        target: { seat },
        colorToken: TOKEN_GOLD,
        count: 7,
        scale: 1.08,
        spread: 0.3,
        up: 2.8,
        ttl: 2.4,
        impact: 0.56,
      })
    }
  }
  return cues
}

function codenamesCues(prev, next) {
  const cues = []
  const cols = Math.max(1, Number(next.cols) || 5)
  const cells = next.cells || []
  for (let index = 0; index < cells.length; index += 1) {
    const before = prev.cells?.[index] || ''
    const after = cells[index] || ''
    if (before || !after) continue
    const row = Math.floor(index / cols)
    const col = index % cols
    const rows = Math.ceil(cells.length / cols)
    const x = (col - (cols - 1) / 2) * 1.3
    const z = (row - (rows - 1) / 2) * 1.3
    const assassin = after === 'dark' || after === 'assassin'
    const colorToken = after === 'red' ? TOKEN_RED
      : after === 'blue' ? TOKEN_CYAN
        : assassin ? TOKEN_RED : TOKEN_WHITE
    cues.push({
      reason: assassin ? 'assassin' : 'reveal',
      target: { local: [x, z] },
      colorToken,
      count: assassin ? 10 : 6,
      scale: assassin ? 1.22 : 0.88,
      spread: 0.3,
      up: assassin ? 3.0 : 2.4,
      ttl: assassin ? 2.8 : 2.1,
      impact: assassin ? 0.95 : 0.3,
    })
  }
  return cues
}

/**
 * 对比前后快照，输出本步应播放的舞台 cue 列表（最多 4 条）。
 * 首次进入、切换赛制、上一状态不是 live（快照重置）时不触发。
 */
export function specialCues(prev, next, kind) {
  if (!prev || !next) return []
  if (prev.status !== 'live') return []
  let cues = []
  switch (kind) {
    case 'coup':
      cues = coupCues(prev, next)
      break
    case 'mafia':
      cues = mafiaCues(prev, next)
      break
    case 'battleship':
      cues = battleshipCues(prev, next)
      break
    case 'liars':
      cues = liarsCues(prev, next)
      break
    case 'codenames':
      cues = codenamesCues(prev, next)
      break
    default:
      return []
  }
  return cues.slice(0, 4)
}

/** 将 cue 的局部坐标按场景根节点朝向旋转到世界坐标（与 arena3d-models CAMERA_YAW 一致）。 */
export function rotateStagePoint(x, z, yaw) {
  const cos = Math.cos(yaw)
  const sin = Math.sin(yaw)
  return { x: x * cos + z * sin, z: -x * sin + z * cos }
}
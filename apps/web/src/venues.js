import { api, apiBase, authHeaders, configure, propagateQuery, el } from './api.js'
import { initRoleGuard } from './role.js'

configure()
propagateQuery()
initRoleGuard()

async function loadVenues() {
  const status = el('venuesStatus')
  const list = el('venuesList')
  status.textContent = 'Loading venues…'
  try {
    const response = await fetch(`${apiBase()}/venues/overview`, { headers: authHeaders() })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    list.textContent = ''
    if (!data.venues || !data.venues.length) {
      status.textContent = 'No venues configured yet. Create one through POST /venues.'
      return
    }
    status.textContent = `${data.venueCount ?? data.count} venues · ${data.tableCount} tables`
    data.venues.forEach((venue) => {
      const section = document.createElement('section')
      section.className = 'venue'
      const title = document.createElement('h2')
      title.textContent = `${venue.name} · ${venue.stageId}`
      section.appendChild(title)
      const grid = document.createElement('div')
      grid.className = 'tables'
      ;(venue.tables || []).forEach((table) => {
        const card = document.createElement('article')
        card.className = 'table'
        const frame = document.createElement('iframe')
        frame.title = `${venue.name} ${table.tableId} live view`
        frame.src = table.watchUrl
        frame.loading = 'lazy'
        const bar = document.createElement('div')
        bar.className = 'bar'
        const label = document.createElement('strong')
        label.textContent = `${table.tableId} · ${table.matchId}`
        const link = document.createElement('a')
        link.className = 'btn'
        link.href = `${table.arenaUrl}&stage=${encodeURIComponent(venue.stageId || 'default')}`
        link.textContent = '3D focus'
        bar.appendChild(label)
        bar.appendChild(link)
        card.appendChild(frame)
        card.appendChild(bar)
        grid.appendChild(card)
      })
      section.appendChild(grid)
      list.appendChild(section)
    })
  } catch (error) {
    status.textContent = `Failed to load venues: ${String(error.message || error)}`
  }
}

el('venuesRefresh').addEventListener('click', loadVenues)
loadVenues()

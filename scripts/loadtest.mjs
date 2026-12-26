#!/usr/bin/env node
// WebSocket load test: N clients watch one match, then we report the worst ball delay and any missed seq.
//
//   node scripts/loadtest.mjs wss://krikbuzz-live.opik.net/ws?matchId=demo --clients 50 --seconds 30
//
// Needs Node 22+ (built-in WebSocket and fetch), no npm install.
//
// How it measures:
// - Every client connects with since=<latest seq>, so it only gets live balls (no big replay).
// - Delay   = time the client got the ball - the ball's created_at (server clock). If this machine's clock
//             is off from the server's, this number is off by the same amount, so we also report:
// - Spread  = for each ball, last client to get it - first client to get it. Same clock, so always exact.
// - Missed  = any seq between the first and last seq seen (by any client) that a client never got.
// Exit code 1 if a client failed, no ball arrived, a seq was missed or out of order, or worst delay > 1 s.
import { pathToFileURL } from 'node:url'

export const LIMIT_MS = 1000 // CLAUDE.md M3: fan-out within 1 s

// Pure function (unit-tested in loadtest.test.mjs): per-client results -> numbers for the report.
// clients:   [{ id, seqs: [seq in arrival order], delays: [ms], error }]
// recvTimes: Map seq -> [receive time on each client that got it]
export function analyse(clients, recvTimes) {
  const allSeqs = [...recvTimes.keys()].sort((a, b) => a - b)
  const first = allSeqs[0]
  const last = allSeqs[allSeqs.length - 1]
  const failed = clients.filter((c) => c.error)
  const missed = []
  let outOfOrder = 0
  let duplicates = 0
  for (const c of clients) {
    if (c.error) continue
    const got = new Set(c.seqs)
    for (let s = first; s <= last; s++) if (!got.has(s)) missed.push({ client: c.id, seq: s })
    for (let i = 1; i < c.seqs.length; i++) {
      if (c.seqs[i] === c.seqs[i - 1]) duplicates++
      else if (c.seqs[i] < c.seqs[i - 1]) outOfOrder++
    }
  }
  const delays = clients.flatMap((c) => c.delays)
  const worstDelay = delays.length ? Math.max(...delays) : null
  const avgDelay = delays.length ? Math.round(delays.reduce((a, b) => a + b, 0) / delays.length) : null
  let worstSpread = 0
  for (const t of recvTimes.values()) worstSpread = Math.max(worstSpread, Math.max(...t) - Math.min(...t))
  const ok =
    failed.length === 0 &&
    allSeqs.length > 0 &&
    missed.length === 0 &&
    outOfOrder === 0 &&
    (worstDelay === null || worstDelay <= LIMIT_MS)
  return { allSeqs, first, last, failed, missed, outOfOrder, duplicates, worstDelay, avgDelay, worstSpread, ok }
}

async function latestSeq(wsUrl, matchId) {
  const http = new URL('/api/matches', wsUrl)
  http.protocol = wsUrl.protocol === 'wss:' ? 'https:' : 'http:'
  const r = await fetch(http)
  if (!r.ok) throw new Error(`GET ${http} -> ${r.status}`)
  const m = (await r.json()).matches.find((x) => x.id === matchId)
  return m ? m.last_seq : 0
}

function runClient(id, url, recvTimes, state) {
  return new Promise((resolve) => {
    const c = { id, seqs: [], delays: [], error: null }
    const ws = new WebSocket(url)
    state.sockets.push(ws)
    ws.onmessage = (ev) => {
      const now = Date.now()
      let msg
      try {
        msg = JSON.parse(ev.data)
      } catch {
        return
      }
      if (msg.type !== 'ball') return
      c.seqs.push(msg.seq)
      if (msg.created_at) c.delays.push(now - Date.parse(msg.created_at))
      if (!recvTimes.has(msg.seq)) recvTimes.set(msg.seq, [])
      recvTimes.get(msg.seq).push(now)
    }
    ws.onerror = () => {
      c.error = c.error || 'connection error'
    }
    ws.onclose = (ev) => {
      if (!state.stopping) c.error = c.error || `closed early (code ${ev.code})`
      resolve(c)
    }
  })
}

function report(clients, r) {
  console.log('')
  console.log(`clients ok:   ${clients.length - r.failed.length}/${clients.length}`)
  for (const c of r.failed.slice(0, 5)) console.log(`  client ${c.id}: ${c.error}`)
  console.log(`balls seen:   ${r.allSeqs.length ? `${r.allSeqs.length} (seq ${r.first}..${r.last})` : 'none'}`)
  console.log(`worst delay:  ${r.worstDelay === null ? 'n/a' : `${r.worstDelay} ms (avg ${r.avgDelay} ms)`}`)
  console.log(`worst spread: ${r.worstSpread} ms (first to last client, same ball)`)
  console.log(`missed seq:   ${r.missed.length}`)
  for (const m of r.missed.slice(0, 10)) console.log(`  client ${m.client} missed seq ${m.seq}`)
  console.log(`out of order: ${r.outOfOrder}`)
  console.log(`duplicates:   ${r.duplicates}`)
  console.log(r.ok ? '\nPASS' : '\nFAIL')
  if (r.worstDelay > LIMIT_MS && r.worstSpread <= LIMIT_MS)
    console.log("note: spread is fine, so the high delay may be this machine's clock differing from the server's")
}

async function main() {
  const args = process.argv.slice(2)
  const flag = (name, dflt) => {
    const i = args.indexOf(`--${name}`)
    return i >= 0 ? Number(args[i + 1]) : dflt
  }
  const target = args.find((a) => a.startsWith('ws://') || a.startsWith('wss://'))
  if (!target) {
    console.error('usage: node scripts/loadtest.mjs <ws(s)://host/ws?matchId=demo> [--clients 50] [--seconds 30]')
    process.exit(2)
  }
  const clientsN = flag('clients', 50)
  const seconds = flag('seconds', 30)
  const url = new URL(target)
  const matchId = url.searchParams.get('matchId') || 'demo'
  url.searchParams.set('matchId', matchId)
  if (!url.searchParams.has('since')) url.searchParams.set('since', String(await latestSeq(url, matchId)))
  console.log(`${clientsN} clients -> ${url} for ${seconds}s`)

  const recvTimes = new Map()
  const state = { stopping: false, sockets: [] }
  const running = Array.from({ length: clientsN }, (_, i) => runClient(i, url.toString(), recvTimes, state))
  await new Promise((r) => setTimeout(r, seconds * 1000))
  state.stopping = true
  for (const ws of state.sockets) ws.close()
  const clients = await Promise.all(running)
  const r = analyse(clients, recvTimes)
  report(clients, r)
  process.exit(r.ok ? 0 : 1)
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main()

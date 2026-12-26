// Live ball feed for one match over WebSocket.
// - First connect asks for the last ~150 balls (replay), then live balls follow. One loop of the
//   demo match is 127 balls, so the whole current loop arrives and the scorecard can be built.
// - Remembers the last seq it saw; on reconnect it sends since=<last seq>, so the server
//   replays exactly the missed balls, in order, before live ones.
// - Drops any ball with seq <= last seen (no duplicates), retries with backoff (1s, 2s, 4s … 10s).
import { useEffect, useRef, useState } from 'react'
import { api } from './api'

const FEED_SIZE = 300
const FIRST_REPLAY = 150

export function wsUrl(matchId, since) {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${window.location.host}/ws?matchId=${encodeURIComponent(matchId)}&since=${since}`
}

export default function useMatchFeed(matchId) {
  const [balls, setBalls] = useState([]) // newest first
  const [status, setStatus] = useState('connecting') // connecting | live | reconnecting | error
  const [error, setError] = useState('')
  const [match, setMatch] = useState(null) // summary: team_a, team_b, overs_per_innings …
  const lastSeq = useRef(null)

  useEffect(() => {
    let ws = null
    let timer = null
    let attempt = 0
    let stopped = false

    function onBall(ball) {
      if (lastSeq.current !== null && ball.seq <= lastSeq.current) return
      lastSeq.current = ball.seq
      setBalls((prev) => [ball, ...prev].slice(0, FEED_SIZE))
    }

    function connect(since) {
      ws = new WebSocket(wsUrl(matchId, since))
      ws.onopen = () => {
        attempt = 0
        setStatus('live')
        setError('')
      }
      ws.onmessage = (e) => {
        let msg
        try {
          msg = JSON.parse(e.data)
        } catch {
          return
        }
        if (msg.type === 'ball') onBall(msg)
      }
      ws.onclose = () => {
        if (stopped) return
        setStatus('reconnecting')
        const delay = Math.min(10000, 1000 * 2 ** attempt++)
        timer = setTimeout(() => connect(lastSeq.current ?? 0), delay)
      }
    }

    // Start from shortly before the latest ball so the feed is not empty on load.
    api(`/api/matches/${encodeURIComponent(matchId)}`)
      .then((m) => {
        if (stopped) return
        setMatch(m)
        const since = Math.max(0, (m.last_seq ?? 0) - FIRST_REPLAY)
        if (lastSeq.current === null) lastSeq.current = since
        connect(lastSeq.current)
      })
      .catch((err) => {
        if (stopped) return
        setStatus('error')
        setError(err.message)
      })

    return () => {
      stopped = true
      clearTimeout(timer)
      if (ws) ws.close()
    }
  }, [matchId])

  return { match, balls, latest: balls[0] ?? null, status, error }
}

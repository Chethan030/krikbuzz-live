// AI commentary for one match over its own socket, /ws/commentary.
// - The ball feed (/ws) stays balls-only, as the contract says; commentary arrives later as a
//   separate message {type:"commentary", seq, text, source}.
// - We keep a map seq -> text; the feed shows the AI line when it exists, else the template line.
// - Best effort: if this socket is down the feed still works, it just shows template lines.
import { useEffect, useState } from 'react'

const KEEP = 200

export function commentaryUrl(matchId) {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${window.location.host}/ws/commentary?matchId=${encodeURIComponent(matchId)}`
}

export default function useCommentary(matchId) {
  const [lines, setLines] = useState({}) // seq -> text

  useEffect(() => {
    let ws = null
    let timer = null
    let attempt = 0
    let stopped = false

    function connect() {
      ws = new WebSocket(commentaryUrl(matchId))
      ws.onopen = () => {
        attempt = 0
      }
      ws.onmessage = (e) => {
        let msg
        try {
          msg = JSON.parse(e.data)
        } catch {
          return
        }
        if (msg.type !== 'commentary' || typeof msg.text !== 'string') return
        setLines((cur) => {
          const next = { ...cur, [msg.seq]: msg.text }
          const keys = Object.keys(next)
          if (keys.length > KEEP) {
            keys
              .map(Number)
              .sort((a, b) => a - b)
              .slice(0, keys.length - KEEP)
              .forEach((k) => delete next[k])
          }
          return next
        })
      }
      ws.onclose = (e) => {
        if (stopped || e.code === 4004) return // 4004 = unknown match, retrying won't help
        timer = setTimeout(connect, Math.min(10000, 1000 * 2 ** attempt++))
      }
    }

    connect()
    return () => {
      stopped = true
      clearTimeout(timer)
      if (ws) ws.close()
    }
  }, [matchId])

  return lines
}

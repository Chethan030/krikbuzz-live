// Live match chat.
// - Loads the last 50 messages over HTTP, then listens on /ws/chat for new ones.
// - Sending is a normal POST; the server checks rate limit (429) and moderation (422)
//   and only then broadcasts, so the sender sees their own message arrive over the socket too.
// - Messages are deduped by id, so history + socket overlap never shows a message twice.
// - On reconnect we refetch history to fill any gap while the socket was down.
import { useEffect, useRef, useState } from 'react'
import { api } from './api'

const MAX_LEN = 280
const KEEP = 100

function chatUrl(matchId) {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${window.location.host}/ws/chat?matchId=${encodeURIComponent(matchId)}`
}

function merge(list, incoming) {
  const byId = new Map(list.map((m) => [m.id, m]))
  for (const m of incoming) byId.set(m.id, m)
  return [...byId.values()].sort((a, b) => a.id - b.id).slice(-KEEP)
}

function errorText(err) {
  if (err.status === 429) return 'Slow down: max 5 messages in 10 seconds.'
  if (err.status === 422) return 'Message blocked by moderation. Keep it friendly.'
  if (err.status === 401) return 'Please log in again to chat.'
  return err.message || 'Could not send message.'
}

export default function Chat({ matchId, user }) {
  const [messages, setMessages] = useState([]) // oldest first
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [online, setOnline] = useState(false)
  const listRef = useRef(null)

  useEffect(() => {
    let ws = null
    let timer = null
    let attempt = 0
    let stopped = false

    function loadHistory() {
      api(`/api/matches/${matchId}/chat`)
        .then((d) => !stopped && setMessages((cur) => merge(cur, d.messages)))
        .catch(() => {}) // the socket still works; history is best effort
    }

    function connect() {
      ws = new WebSocket(chatUrl(matchId))
      ws.onopen = () => {
        attempt = 0
        setOnline(true)
        loadHistory() // fills anything missed while disconnected
      }
      ws.onmessage = (e) => {
        try {
          const msg = JSON.parse(e.data)
          if (msg.type === 'chat') setMessages((cur) => merge(cur, [msg]))
        } catch {
          // ignore malformed frames
        }
      }
      ws.onclose = () => {
        setOnline(false)
        if (!stopped) timer = setTimeout(connect, Math.min(10000, 1000 * 2 ** attempt++))
      }
    }

    connect()
    return () => {
      stopped = true
      clearTimeout(timer)
      if (ws) ws.close()
    }
  }, [matchId])

  useEffect(() => {
    const el = listRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [messages])

  async function send(e) {
    e.preventDefault()
    const clean = text.trim()
    if (!clean) return
    setBusy(true)
    setError('')
    try {
      const d = await api(`/api/matches/${matchId}/chat`, { method: 'POST', body: { text: clean } })
      setMessages((cur) => merge(cur, [d.message]))
      setText('')
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card chat" aria-labelledby="chat-title">
      <div className="live-head">
        <h2 id="chat-title">Match chat</h2>
        <span className={`status ${online ? 'live' : 'reconnecting'}`}>{online ? 'Live' : 'Connecting…'}</span>
      </div>
      <ul className="chat-list" ref={listRef} aria-live="polite">
        {messages.length === 0 && <li className="muted small">No messages yet. Say hi!</li>}
        {messages.map((m) => (
          <li key={m.id} className={user && m.user_id === user.id ? 'mine-msg' : ''}>
            <strong>{m.name}</strong> <span>{m.text}</span>
          </li>
        ))}
      </ul>
      {user ? (
        <form className="chat-form" onSubmit={send}>
          <label htmlFor="chat-input" className="sr-only">
            Message
          </label>
          <input
            id="chat-input"
            value={text}
            maxLength={MAX_LEN}
            placeholder="Say something about the match…"
            onChange={(e) => setText(e.target.value)}
            autoComplete="off"
          />
          <button type="submit" disabled={busy || !text.trim()}>
            Send
          </button>
          <span className="muted small counter">
            {text.length}/{MAX_LEN}
          </span>
        </form>
      ) : (
        <p className="muted small">
          <a href="#/login">Log in</a> to chat.
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  )
}

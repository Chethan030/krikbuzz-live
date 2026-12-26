// Next-over prediction game + live leaderboard.
// The server decides which over is open; we just show it and post the fan's pick.
// "Live": LiveMatch passes a refreshKey that changes when an over starts or ends,
// and we refetch both lists then (no extra WebSocket messages needed).
import { useEffect, useState } from 'react'
import { api } from './api'
import Loader from './Loader'

const BUCKETS = ['0-5', '6-10', '11+']

function overName(innings, over) {
  return `Innings ${innings}, over ${over + 1}` // server overs are 0-based
}

function resultText(p) {
  if (p.points === null) return 'waiting…'
  return `${p.over_runs} runs · +${p.points}`
}

export default function Predictions({ matchId, user, refreshKey }) {
  const [open, setOpen] = useState(null)
  const [mine, setMine] = useState([])
  const [board, setBoard] = useState([])
  const [me, setMe] = useState(null)
  const [msg, setMsg] = useState({ text: '', bad: false })
  const [busy, setBusy] = useState(false)

  const [reload, setReload] = useState(0) // bump after posting a pick

  useEffect(() => {
    let cancelled = false // ignore a slow response if a newer fetch started
    Promise.all([api(`/api/matches/${matchId}/predictions`), api(`/api/matches/${matchId}/leaderboard`)])
      .then(([p, l]) => {
        if (cancelled) return
        setOpen(p.open)
        setMine(p.predictions)
        setBoard(l.leaderboard)
        setMe(l.me)
      })
      .catch(
        (err) =>
          !cancelled &&
          setMsg({
            text: `Could not load predictions: ${err.message}`,
            bad: true,
          }),
      )
    return () => {
      cancelled = true
    }
  }, [matchId, refreshKey, user?.id, reload])

  async function predict(bucket) {
    setBusy(true)
    setMsg({ text: '', bad: false })
    try {
      await api(`/api/matches/${matchId}/predictions`, {
        method: 'POST',
        body: { innings: open.innings, over: open.over, bucket },
      })
      setMsg({ text: `Locked in ${bucket} runs.`, bad: false })
    } catch (err) {
      setMsg({ text: err.message, bad: true })
    } finally {
      setBusy(false)
      setReload((n) => n + 1)
    }
  }

  const picked = open && mine.find((p) => p.cycle === open.cycle && p.innings === open.innings && p.over === open.over)

  return (
    <>
      <section className="card game" aria-labelledby="predict-title">
        <h2 id="predict-title">Predict the next over</h2>
        {!open ? (
          <Loader size="small" />
        ) : (
          <>
            <p className="small">
              <strong>{overName(open.innings, open.over)}</strong>{' '}
              <span className="muted">(loop {open.cycle}) · locks when its first ball is bowled</span>
            </p>
            <p className="muted small">Right range = 10 points, next range = 3 points.</p>
            <div className="buckets" role="group" aria-label="Runs in the next over">
              {BUCKETS.map((b) => (
                <button
                  key={b}
                  className={picked?.bucket === b ? 'bucket picked' : 'bucket'}
                  disabled={!user || busy || Boolean(picked)}
                  aria-pressed={picked?.bucket === b}
                  onClick={() => predict(b)}
                >
                  {b} runs
                </button>
              ))}
            </div>
            {!user && (
              <p className="muted small">
                <a href="#/login">Log in</a> to play.
              </p>
            )}
            {picked && !msg.text && <p className="muted small">You picked {picked.bucket}. Good luck!</p>}
          </>
        )}
        {msg.text && (
          <p className={msg.bad ? 'error' : 'ok-text'} role={msg.bad ? 'alert' : 'status'}>
            {msg.text}
          </p>
        )}
        {mine.length > 0 && (
          <>
            <h3 className="feed-title">My predictions</h3>
            <ul className="mine">
              {mine.map((p) => (
                <li key={p.id}>
                  <span>
                    {overName(p.innings, p.over)} <span className="muted small">(loop {p.cycle})</span>
                  </span>
                  <span>{p.bucket}</span>
                  <span className={p.points ? 'ok-text' : 'muted'}>{resultText(p)}</span>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>

      <section className="card game" aria-labelledby="board-title">
        <h2 id="board-title">Leaderboard</h2>
        {me && (
          <p className="small">
            You: <strong>#{me.rank}</strong> · {me.points} pts
          </p>
        )}
        {board.length === 0 ? (
          <p className="muted small">No points yet. Predict an over to get on the board.</p>
        ) : (
          <table className="board">
            <thead>
              <tr>
                <th scope="col">#</th>
                <th scope="col">Fan</th>
                <th scope="col">Pts</th>
                <th scope="col">Exact</th>
                <th scope="col">Played</th>
              </tr>
            </thead>
            <tbody>
              {board.map((r) => (
                <tr key={r.user_id} className={r.user_id === user?.id ? 'me' : undefined}>
                  <td>{r.rank}</td>
                  <td>{r.name}</td>
                  <td>{r.points}</td>
                  <td>{r.exact}</td>
                  <td>{r.predictions}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  )
}

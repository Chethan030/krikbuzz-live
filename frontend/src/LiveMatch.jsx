import { useState } from 'react'
import { api } from './api'
import AskMatch from './AskMatch'
import Chat from './Chat'
import Predictions from './Predictions'
import useCommentary from './useCommentary'
import useMatchFeed from './useMatchFeed'

// Short label for a ball chip: W, Wd, Nb+4, 6, • (dot) …
function ballLabel(b) {
  if (b.is_wicket) return 'W'
  if (b.extra_type === 'wide') return 'Wd'
  if (b.extra_type === 'noball') return b.runs ? `Nb+${b.runs}` : 'Nb'
  return b.runs === 0 ? '•' : String(b.runs)
}

function chipClass(b) {
  if (b.is_wicket) return 'chip wkt'
  if (b.extra_type) return 'chip extra'
  if (b.runs >= 4) return 'chip boundary'
  return 'chip'
}

const STATUS_TEXT = {
  connecting: 'Connecting…',
  live: 'Live',
  reconnecting: 'Reconnecting…',
  error: 'Offline',
}

export default function LiveMatch({ matchId = 'demo', user }) {
  const { balls, latest, status, error } = useMatchFeed(matchId)
  const aiLines = useCommentary(matchId) // seq -> AI line, arrives a moment after the ball
  const [simError, setSimError] = useState('')
  const [busy, setBusy] = useState(false)

  async function simulate() {
    setBusy(true)
    setSimError('')
    try {
      await api(`/api/matches/${matchId}/simulate`, {
        method: 'POST',
        body: { count: 1 },
      })
    } catch (err) {
      setSimError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const s = latest?.score
  const thisOver = latest
    ? balls.filter((b) => b.cycle === latest.cycle && b.innings === latest.innings && b.over === latest.over).reverse()
    : []
  const need = s?.target ? s.target - s.runs : null
  // Changes when an over starts or ends -> the prediction panel and leaderboard refetch.
  const refreshKey = latest ? `${latest.cycle}-${latest.innings}-${latest.over}-${latest.ends_over}` : 'none'

  return (
    <>
      <section className="card live" aria-labelledby="score-title">
        <div className="live-head">
          <h2 id="score-title">{latest ? `${latest.batting} batting` : 'Demo match'}</h2>
          <span className={`status ${status}`} role="status">
            {STATUS_TEXT[status]}
          </span>
        </div>

        {status === 'error' ? (
          <p className="error" role="alert">
            Could not load the match: {error}
          </p>
        ) : !latest ? (
          <p className="muted" aria-busy={status === 'connecting'}>
            {status === 'connecting' ? 'Loading match…' : 'Waiting for the first ball…'}
          </p>
        ) : (
          <>
            <p className="score" aria-live="polite">
              <strong>
                {s.runs}/{s.wickets}
              </strong>{' '}
              <span className="muted">
                ({s.overs} ov) · RR {s.run_rate.toFixed(2)}
              </span>
            </p>
            <p className="muted small">
              Innings {latest.innings} · Loop {latest.cycle}
              {s.target ? ` · Target ${s.target}` : ''}
              {need !== null && need > 0 ? ` · Need ${need}` : ''}
              {' · '}
              {latest.batter} facing {latest.bowler}
            </p>
            <div className="over" aria-label="This over">
              <span className="muted small">This over:</span>
              {thisOver.map((b) => (
                <span key={b.seq} className={chipClass(b)}>
                  {ballLabel(b)}
                </span>
              ))}
            </div>
          </>
        )}

        {user?.role === 'admin' && (
          <div className="admin-row">
            <button onClick={simulate} disabled={busy}>
              {busy ? 'Bowling…' : 'Simulate ball'}
            </button>
            {simError && (
              <p className="error" role="alert">
                {simError}
              </p>
            )}
          </div>
        )}

        <h3 className="feed-title">Ball by ball</h3>
        {balls.length === 0 ? (
          <p className="muted small">No balls yet.</p>
        ) : (
          <ol className="feed">
            {balls.map((b) => (
              <li key={b.seq}>
                <span className="overno">
                  {b.over}.{b.ball_in_over}
                </span>
                <span className={chipClass(b)}>{ballLabel(b)}</span>
                <span className="comm">{aiLines[b.seq] ?? b.commentary}</span>
              </li>
            ))}
          </ol>
        )}
      </section>
      <Predictions matchId={matchId} user={user} refreshKey={refreshKey} />
      <AskMatch matchId={matchId} user={user} />
      <Chat key={matchId} matchId={matchId} user={user} />
    </>
  )
}

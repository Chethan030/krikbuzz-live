// The match page: a score band on top, "Live" / "Scorecard" tabs below it, and a side column
// with the prediction game, Ask the match and chat. Every number on the page is worked out in
// the browser from the ball messages (see scorecard.js), so the server API did not change.
import { useRef, useState } from 'react'
import { api } from './api'
import AskMatch from './AskMatch'
import Chat from './Chat'
import LivePanel from './LivePanel'
import Predictions from './Predictions'
import Scoreboard from './Scoreboard'
import ScorecardPanel from './ScorecardPanel'
import { cycleBalls, inningsCard, matchResult } from './scorecard'
import useCommentary from './useCommentary'
import useMatchFeed from './useMatchFeed'

const TABS = [
  { id: 'live', label: 'Live' },
  { id: 'scorecard', label: 'Scorecard' },
]

export default function LiveMatch({ matchId = 'demo', user, children }) {
  const { match, balls, latest, status, error } = useMatchFeed(matchId)
  const aiLines = useCommentary(matchId) // seq -> AI line, arrives a moment after the ball
  const [simError, setSimError] = useState('')
  const [busy, setBusy] = useState(false)
  const [tab, setTab] = useState('live')
  const tabRefs = useRef({})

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

  // Left/right arrows move between tabs (the usual keyboard pattern for a tab list).
  function onTabKey(e) {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return
    const i = TABS.findIndex((t) => t.id === tab)
    const next = TABS[(i + (e.key === 'ArrowRight' ? 1 : TABS.length - 1)) % TABS.length].id
    setTab(next)
    tabRefs.current[next]?.focus()
  }

  // Only the current loop of the demo match counts towards the scorecard.
  const cycle = latest ? cycleBalls(balls, latest.cycle) : []
  const cards = [inningsCard(cycle, 1), inningsCard(cycle, 2)]
  const liveCard = latest ? cards[latest.innings - 1] : null
  const bowling = match && latest ? [match.team_a, match.team_b].find((t) => t !== latest.batting) : ''
  const finished = latest
    ? Boolean(matchResult(latest.score, match?.overs_per_innings, latest.batting, bowling))
    : false
  // Changes when an over starts or ends -> the prediction panel and leaderboard refetch.
  const refreshKey = latest ? `${latest.cycle}-${latest.innings}-${latest.over}-${latest.ends_over}` : 'none'

  return (
    <div className="match-layout">
      <div className="match-main">
        <Scoreboard match={match} latest={latest} cards={cards} cycle={cycle} status={status}>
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
        </Scoreboard>

        <section className="card match-body">
          {status === 'error' ? (
            <p className="error" role="alert">
              Could not load the match: {error}
            </p>
          ) : !latest || !liveCard ? (
            <p className="muted" aria-busy={status === 'connecting'}>
              {status === 'connecting' ? 'Loading match…' : 'Waiting for the first ball…'}
            </p>
          ) : (
            <>
              <div className="tabs" role="tablist" aria-label="Match views">
                {TABS.map((t) => (
                  <button
                    key={t.id}
                    id={`tab-${t.id}`}
                    ref={(el) => {
                      tabRefs.current[t.id] = el
                    }}
                    role="tab"
                    aria-selected={tab === t.id}
                    aria-controls={`panel-${t.id}`}
                    tabIndex={tab === t.id ? 0 : -1}
                    onClick={() => setTab(t.id)}
                    onKeyDown={onTabKey}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
              <div id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`}>
                {tab === 'live' ? (
                  <LivePanel latest={latest} card={liveCard} cycle={cycle} aiLines={aiLines} />
                ) : (
                  <ScorecardPanel cards={cards} liveInnings={finished ? null : latest.innings} />
                )}
              </div>
            </>
          )}
        </section>
      </div>

      <aside className="match-side" aria-label="Play and chat">
        <Predictions matchId={matchId} user={user} refreshKey={refreshKey} />
        <AskMatch matchId={matchId} user={user} />
        <Chat key={matchId} matchId={matchId} user={user} />
        {children}
      </aside>
    </div>
  )
}

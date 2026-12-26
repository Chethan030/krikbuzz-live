// The dark score band at the top: both teams, the chase equation and a strip of key numbers.
import { chase, matchResult, partnership } from './scorecard'

const STATUS_TEXT = {
  connecting: 'Connecting…',
  live: 'Live',
  reconnecting: 'Reconnecting…',
  error: 'Offline',
}

function TeamRow({ name, card, batting }) {
  return (
    <div className={`team-row${batting ? ' batting' : ''}`}>
      <span className="team-name">
        {name}
        {batting && <span className="sr-only"> (batting)</span>}
      </span>
      {card ? (
        <span className="team-score">
          <strong>
            {card.total.runs}/{card.total.wickets}
          </strong>
          <span className="team-overs">({card.total.overs} ov)</span>
        </span>
      ) : (
        <span className="team-score yet">Yet to bat</span>
      )}
    </div>
  )
}

export default function Scoreboard({ match, latest, cards, cycle, status, children }) {
  const teams = match ? [match.team_a, match.team_b] : latest ? [latest.batting] : []
  const oversPerInnings = match?.overs_per_innings ?? null
  const s = latest?.score
  const batting = latest?.batting
  const bowling = teams.find((t) => t !== batting) ?? 'Bowling side'
  const c = s ? chase(s, oversPerInnings) : null
  const result = s ? matchResult(s, oversPerInnings, batting, bowling) : null
  const pship = latest ? partnership(cycle, latest.innings) : null
  const cardFor = (team) => cards.find((x) => x?.batting === team) ?? null

  let equation = ''
  if (result) equation = result
  else if (c) equation = `${batting} need ${c.need} run${c.need === 1 ? '' : 's'} from ${c.ballsLeft ?? '?'} balls`
  else if (latest) equation = `${batting} batting first · ${bowling} bowling`

  // 1st innings: "projected" is just the current rate over the full overs, labelled as such.
  const projected = s && !c && oversPerInnings ? Math.round(s.run_rate * oversPerInnings) : null

  return (
    <section className="band" aria-labelledby="band-title">
      <div className="band-top">
        <h2 id="band-title">
          {match ? `${match.team_a} v ${match.team_b}` : 'Demo match'}
          <span className="band-meta">
            {oversPerInnings ? ` · ${oversPerInnings} overs a side` : ''}
            {latest ? ` · Loop ${latest.cycle}` : ''}
          </span>
        </h2>
        <span className={`status ${status}`} role="status">
          {STATUS_TEXT[status]}
        </span>
      </div>

      {teams.map((t) => (
        <TeamRow key={t} name={t} card={cardFor(t)} batting={t === batting && !result} />
      ))}

      {equation && (
        <p className={`equation${result ? ' result' : ''}`} aria-live="polite">
          {equation}
        </p>
      )}

      {s && (
        <dl className="stats">
          <div>
            <dt>CRR</dt>
            <dd>{s.run_rate.toFixed(2)}</dd>
          </div>
          {c ? (
            <>
              {!result && (
                <div>
                  <dt>RRR</dt>
                  <dd>{c.rrr ?? '-'}</dd>
                </div>
              )}
              <div>
                <dt>Target</dt>
                <dd>{c.target}</dd>
              </div>
            </>
          ) : (
            <div>
              <dt>Projected</dt>
              <dd>{projected ?? '-'}</dd>
            </div>
          )}
          <div>
            <dt>Partnership</dt>
            <dd>
              {pship.runs} <span className="band-meta">({pship.balls})</span>
            </dd>
          </div>
        </dl>
      )}
      {children}
    </section>
  )
}

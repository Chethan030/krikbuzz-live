// "Live" tab: batters at the crease, current bowler, this over, recent overs and commentary.
import { ballKind, ballLabel, notOutBatters, overSummaries } from './scorecard'

// "4.3" style label. A wide or no-ball does not count as a ball, so it takes the number of the
// ball that will replace it (ball_in_over only counts the legal balls bowled so far).
function ballNumber(b) {
  return `${b.over}.${b.ball_in_over + (b.is_legal ? 0 : 1)}`
}

export function Chip({ ball }) {
  return <span className={`chip ${ballKind(ball)}`}>{ballLabel(ball)}</span>
}

export default function LivePanel({ latest, card, cycle, aiLines }) {
  const atCrease = notOutBatters(card)
  const bowler = card.bowlers.find((p) => p.name === latest.bowler)
  const overs = overSummaries(cycle, latest.innings)
  const [thisOver, ...earlier] = overs
  const striker = latest.is_wicket ? null : latest.batter

  // Commentary: newest over first, both innings of this loop, with an "end of over" line on top.
  const blocks = [2, 1].flatMap((inn) => {
    if (inn > latest.innings) return []
    const list = overSummaries(cycle, inn)
    return inn === 1 && latest.innings === 2 ? [{ inningsBreak: true }, ...list] : list
  })

  return (
    <div className="live-panel">
      <div className="table-scroll">
        <table className="sc">
          <caption className="sr-only">Batters at the crease</caption>
          <thead>
            <tr>
              <th scope="col">Batter</th>
              <th scope="col">R</th>
              <th scope="col">B</th>
              <th scope="col">4s</th>
              <th scope="col">6s</th>
              <th scope="col">SR</th>
            </tr>
          </thead>
          <tbody>
            {atCrease.map((p) => (
              <tr key={p.name}>
                <th scope="row">
                  {p.name}
                  {p.name === striker && <span aria-label="faced the latest ball"> *</span>}
                </th>
                <td className="strong">{p.runs}</td>
                <td>{p.balls}</td>
                <td>{p.fours}</td>
                <td>{p.sixes}</td>
                <td>{p.sr}</td>
              </tr>
            ))}
            {latest.is_wicket && (
              <tr>
                <th scope="row" className="muted">
                  New batter
                </th>
                <td colSpan="5" className="muted">
                  walking in…
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {bowler && (
        <div className="table-scroll">
          <table className="sc">
            <caption className="sr-only">Current bowler</caption>
            <thead>
              <tr>
                <th scope="col">Bowler</th>
                <th scope="col">O</th>
                <th scope="col">M</th>
                <th scope="col">R</th>
                <th scope="col">W</th>
                <th scope="col">Econ</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">{bowler.name}</th>
                <td>{bowler.overs}</td>
                <td>{bowler.maidens}</td>
                <td>{bowler.runs}</td>
                <td className="strong">{bowler.wickets}</td>
                <td>{bowler.econ}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
      <p className="muted small">* faced the latest ball</p>

      <div className="this-over" aria-label={`Over ${thisOver.over + 1}`}>
        <span className="label">Over {thisOver.over + 1}</span>
        <span className="chips">
          {thisOver.balls.map((b) => (
            <Chip key={b.seq} ball={b} />
          ))}
        </span>
        <span className="over-total">= {thisOver.runs}</span>
      </div>

      {earlier.length > 0 && (
        <ol className="recent-overs" aria-label="Recent overs">
          {earlier.slice(0, 4).map((o) => (
            <li key={o.over}>
              <span className="label">Ov {o.over + 1}</span>
              <span className="chips">
                {o.balls.map((b) => (
                  <Chip key={b.seq} ball={b} />
                ))}
              </span>
              <span className="over-total">= {o.runs}</span>
            </li>
          ))}
        </ol>
      )}

      <h3 className="feed-title">Commentary</h3>
      <ol className="feed">
        {blocks.flatMap((o) => [
          o.inningsBreak && (
            <li key="break" className="over-end break">
              <strong>Innings break</strong>
            </li>
          ),
          o.complete && (
            <li key={`end-${o.balls[0].seq}`} className="over-end">
              <strong>End of over {o.over + 1}</strong>
              <span>
                {o.runs} run{o.runs === 1 ? '' : 's'}
                {o.wickets ? `, ${o.wickets} wkt` : ''}
              </span>
              <span>
                {o.balls[0].batting} {o.score.runs}/{o.score.wickets}
              </span>
            </li>
          ),
          ...[...(o.balls ?? [])].reverse().map((b) => (
            <li key={b.seq}>
              <span className="overno">{ballNumber(b)}</span>
              <Chip ball={b} />
              <span className="comm">{aiLines[b.seq] ?? b.commentary}</span>
            </li>
          )),
        ])}
      </ol>
    </div>
  )
}

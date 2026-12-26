// "Scorecard" tab: full batting and bowling tables for one innings, with extras, total and
// fall of wickets. The feed does not say how a batter got out, so we show only the bowler.
import { useState } from 'react'

export default function ScorecardPanel({ cards, liveInnings }) {
  const [picked, setPicked] = useState(null) // null = follow the live innings
  const started = cards.filter(Boolean)
  const card = started.find((c) => c.innings === (picked ?? liveInnings)) ?? started[started.length - 1]

  return (
    <div className="scorecard-panel">
      <div className="inn-switch" role="group" aria-label="Choose innings">
        {started.map((c) => (
          <button
            key={c.innings}
            className={c.innings === card.innings ? 'on' : ''}
            aria-pressed={c.innings === card.innings}
            onClick={() => setPicked(c.innings)}
          >
            {c.batting} <span className="small">{c.innings === 1 ? '1st inns' : '2nd inns'}</span>
          </button>
        ))}
      </div>

      <div className="table-scroll">
        <table className="sc full">
          <caption className="sr-only">Batting, {card.batting}</caption>
          <thead>
            <tr>
              <th scope="col">Batter</th>
              <th scope="col" className="how">
                <span className="sr-only">Status</span>
              </th>
              <th scope="col">R</th>
              <th scope="col">B</th>
              <th scope="col">4s</th>
              <th scope="col">6s</th>
              <th scope="col">SR</th>
            </tr>
          </thead>
          <tbody>
            {card.batters.map((p) => (
              <tr key={p.name}>
                <th scope="row">{p.name}</th>
                <td className="how">
                  {p.out ? `out · bowler ${p.outBowler}` : card.innings === liveInnings ? 'batting' : 'not out'}
                </td>
                <td className="strong">{p.runs}</td>
                <td>{p.balls}</td>
                <td>{p.fours}</td>
                <td>{p.sixes}</td>
                <td>{p.sr}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">Extras</th>
              <td className="how">
                wd {card.extras.wides}, nb {card.extras.noballs}
              </td>
              <td className="strong">{card.extras.total}</td>
              <td colSpan="4" />
            </tr>
            <tr className="total">
              <th scope="row">Total</th>
              <td className="how">
                {card.total.overs} ov · RR {card.total.runRate.toFixed(2)}
              </td>
              <td colSpan="5">
                {card.total.runs}/{card.total.wickets}
              </td>
            </tr>
          </tfoot>
        </table>
      </div>

      {card.fow.length > 0 && (
        <p className="fow">
          <strong>Fall of wickets: </strong>
          {card.fow.map((f) => `${f.runs}-${f.wicket} (${f.batter}, ${f.overs} ov)`).join(' · ')}
        </p>
      )}

      <div className="table-scroll">
        <table className="sc full">
          <caption className="sr-only">Bowling against {card.batting}</caption>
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
            {card.bowlers.map((p) => (
              <tr key={p.name}>
                <th scope="row">{p.name}</th>
                <td>{p.overs}</td>
                <td>{p.maidens}</td>
                <td>{p.runs}</td>
                <td className="strong">{p.wickets}</td>
                <td>{p.econ}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// Pure scorecard maths: turns the list of ball messages into batting and bowling figures.
// No React and no network here, so every rule can be unit-tested (see scorecard.test.js).
//
// Rules (same as backend/matches/scoring.py):
// - A wide or no-ball is not a legal ball and gives 1 extra run. Both are charged to the bowler.
// - A wide is not a ball faced by the batter; a no-ball is (runs off it count for the batter).
// - Overs are "X.Y": X full overs and Y legal balls. 6 legal balls make an over.
// - The ball message does not say how a batter got out, so the card shows the bowler only
//   and never invents "bowled" or "caught".

export const BALLS_PER_OVER = 6

export function oversText(legalBalls) {
  return `${Math.floor(legalBalls / BALLS_PER_OVER)}.${legalBalls % BALLS_PER_OVER}`
}

// Strike rate: runs per 100 balls, one decimal. "-" before the first ball.
export function strikeRate(runs, balls) {
  return balls ? ((runs * 100) / balls).toFixed(1) : '-'
}

// Economy: runs given per over, two decimals. "-" before the first legal ball.
export function economy(runs, legalBalls) {
  return legalBalls ? ((runs * BALLS_PER_OVER) / legalBalls).toFixed(2) : '-'
}

// Short label for a ball chip: W, Wd, Nb, Nb+4, 6, • (dot) …
export function ballLabel(b) {
  if (b.is_wicket) return 'W'
  if (b.extra_type === 'wide') return 'Wd'
  if (b.extra_type === 'noball') return b.runs ? `Nb+${b.runs}` : 'Nb'
  return b.runs === 0 ? '•' : String(b.runs)
}

// What colour a chip gets: wicket, extra, six, four, dot or plain runs.
export function ballKind(b) {
  if (b.is_wicket) return 'wkt'
  if (b.extra_type) return 'extra'
  if (b.runs === 6) return 'six'
  if (b.runs === 4) return 'four'
  if (b.runs === 0) return 'dot'
  return 'run'
}

// Balls of one loop of the demo match, oldest first (the feed keeps them newest first).
export function cycleBalls(balls, cycle) {
  return balls.filter((b) => b.cycle === cycle).sort((a, b) => a.seq - b.seq)
}

// Full card for one innings. `balls` must be one cycle, oldest first.
// Returns null if that innings has not started.
export function inningsCard(balls, innings) {
  const list = balls.filter((b) => b.innings === innings)
  if (list.length === 0) return null

  const batters = new Map() // name -> figures, in the order they first faced
  const bowlers = new Map()
  const overRuns = new Map() // "over|bowler" -> {runs, legal}, for maidens
  const extras = { wides: 0, noballs: 0, total: 0 }
  const fow = []

  for (const b of list) {
    if (!batters.has(b.batter)) {
      batters.set(b.batter, { name: b.batter, runs: 0, balls: 0, fours: 0, sixes: 0, out: false, outBowler: '' })
    }
    if (!bowlers.has(b.bowler)) {
      bowlers.set(b.bowler, { name: b.bowler, legalBalls: 0, runs: 0, wickets: 0, maidens: 0 })
    }
    const bat = batters.get(b.batter)
    const bowl = bowlers.get(b.bowler)
    const conceded = b.runs + b.extras

    if (b.extra_type !== 'wide') bat.balls += 1
    bat.runs += b.runs
    if (b.runs === 4) bat.fours += 1
    if (b.runs === 6) bat.sixes += 1

    bowl.runs += conceded
    if (b.is_legal) bowl.legalBalls += 1

    if (b.extra_type === 'wide') extras.wides += b.extras
    if (b.extra_type === 'noball') extras.noballs += b.extras
    extras.total += b.extras

    const key = `${b.over}|${b.bowler}`
    const o = overRuns.get(key) ?? { runs: 0, legal: 0, bowler: b.bowler }
    o.runs += conceded
    if (b.is_legal) o.legal += 1
    overRuns.set(key, o)

    if (b.is_wicket) {
      bat.out = true
      bat.outBowler = b.bowler
      bowl.wickets += 1
      fow.push({
        wicket: b.score.wickets,
        runs: b.score.runs,
        batter: b.batter,
        overs: oversText(b.score.legal_balls),
      })
    }
  }

  // A maiden is a full over (6 legal balls) with nothing conceded.
  for (const o of overRuns.values()) {
    if (o.legal === BALLS_PER_OVER && o.runs === 0) bowlers.get(o.bowler).maidens += 1
  }

  const last = list[list.length - 1]
  return {
    innings,
    batting: last.batting,
    total: {
      runs: last.score.runs,
      wickets: last.score.wickets,
      legalBalls: last.score.legal_balls,
      overs: last.score.overs,
      runRate: last.score.run_rate,
      target: last.score.target,
    },
    extras,
    fow,
    batters: [...batters.values()].map((p) => ({ ...p, sr: strikeRate(p.runs, p.balls) })),
    bowlers: [...bowlers.values()].map((p) => ({
      ...p,
      overs: oversText(p.legalBalls),
      econ: economy(p.runs, p.legalBalls),
    })),
  }
}

// Batters still in (seen in this innings and not out), at most the last two.
export function notOutBatters(card) {
  if (!card) return []
  return card.batters.filter((p) => !p.out).slice(-2)
}

// Runs and balls since the last wicket fell (or since the start of the innings).
export function partnership(balls, innings) {
  const list = balls.filter((b) => b.innings === innings)
  let runs = 0
  let faced = 0
  for (const b of list) {
    if (b.is_wicket) {
      runs = 0
      faced = 0
      continue
    }
    runs += b.runs + b.extras
    if (b.is_legal) faced += 1
  }
  return { runs, balls: faced }
}

// The chase equation in the 2nd innings: runs needed, balls left, required run rate.
// Returns null in the 1st innings (no target yet).
export function chase(score, oversPerInnings) {
  if (!score?.target) return null
  const need = Math.max(0, score.target - score.runs)
  const ballsLeft = oversPerInnings ? Math.max(0, oversPerInnings * BALLS_PER_OVER - score.legal_balls) : null
  const rrr = ballsLeft ? ((need * BALLS_PER_OVER) / ballsLeft).toFixed(2) : null
  return { target: score.target, need, ballsLeft, rrr }
}

// One entry per over of an innings, newest first: its balls (oldest first), runs and wickets in it,
// and the score at its end. `complete` is false for the over still being bowled.
export function overSummaries(balls, innings) {
  const overs = []
  for (const b of balls) {
    if (b.innings !== innings) continue
    let o = overs[overs.length - 1]
    if (!o || o.over !== b.over) {
      o = { over: b.over, bowler: b.bowler, balls: [], runs: 0, wickets: 0, complete: false, score: null }
      overs.push(o)
    }
    o.balls.push(b)
    o.runs += b.runs + b.extras
    if (b.is_wicket) o.wickets += 1
    if (b.ends_over) o.complete = true
    o.score = b.score
  }
  return overs.reverse()
}

// Result line once the 2nd innings is over, else null. Same end rules as the server script:
// the chase ends when the target is reached, at 10 wickets, or when the overs run out.
export function matchResult(score, oversPerInnings, batting, bowling) {
  const c = chase(score, oversPerInnings)
  if (!c) return null
  if (c.need === 0) {
    const left = 10 - score.wickets
    return `${batting} won by ${left} wicket${left === 1 ? '' : 's'}`
  }
  if (c.ballsLeft === 0 || score.wickets >= 10) {
    const margin = c.need - 1
    if (margin === 0) return 'Match tied'
    return `${bowling} won by ${margin} run${margin === 1 ? '' : 's'}`
  }
  return null
}

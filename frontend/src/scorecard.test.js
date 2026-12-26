// Run: node --test frontend/src/scorecard.test.js
import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  ballKind,
  ballLabel,
  chase,
  cycleBalls,
  economy,
  inningsCard,
  matchResult,
  notOutBatters,
  oversText,
  overSummaries,
  partnership,
  strikeRate,
} from './scorecard.js'

// Build a list of ball messages the same way the server would, keeping the running score.
function play(specs, { innings = 1, cycle = 1, batting = 'Krik Kings', target = null, startSeq = 1 } = {}) {
  let runs = 0
  let wickets = 0
  let legal = 0
  return specs.map((s, i) => {
    const extraType = s.extra ?? null
    const isLegal = !extraType
    const extras = extraType ? 1 : 0
    const over = Math.floor(legal / 6)
    runs += (s.runs ?? 0) + extras
    if (s.out) wickets += 1
    if (isLegal) legal += 1
    return {
      type: 'ball',
      seq: startSeq + i,
      cycle,
      innings,
      over,
      batting,
      batter: s.bat,
      bowler: s.bowl,
      runs: s.runs ?? 0,
      extras,
      extra_type: extraType,
      is_legal: isLegal,
      is_wicket: Boolean(s.out),
      ends_over: Boolean(s.end),
      score: { runs, wickets, legal_balls: legal, overs: oversText(legal), run_rate: 0, target },
    }
  })
}

test('overs text, strike rate and economy', () => {
  assert.equal(oversText(0), '0.0')
  assert.equal(oversText(14), '2.2')
  assert.equal(strikeRate(15, 10), '150.0')
  assert.equal(strikeRate(0, 0), '-')
  assert.equal(economy(9, 6), '9.00')
  assert.equal(economy(10, 8), '7.50')
  assert.equal(economy(5, 0), '-')
})

test('ball labels and kinds', () => {
  const [dot, four, six, wide, nb, nb4, out, two] = play([
    { bat: 'A', bowl: 'X' },
    { bat: 'A', bowl: 'X', runs: 4 },
    { bat: 'A', bowl: 'X', runs: 6 },
    { bat: 'A', bowl: 'X', extra: 'wide' },
    { bat: 'A', bowl: 'X', extra: 'noball' },
    { bat: 'A', bowl: 'X', extra: 'noball', runs: 4 },
    { bat: 'A', bowl: 'X', out: true },
    { bat: 'B', bowl: 'X', runs: 2 },
  ])
  assert.deepEqual([dot, four, six, wide, nb, nb4, out, two].map(ballLabel), [
    '•',
    '4',
    '6',
    'Wd',
    'Nb',
    'Nb+4',
    'W',
    '2',
  ])
  assert.deepEqual([dot, four, six, wide, nb4, out, two].map(ballKind), [
    'dot',
    'four',
    'six',
    'extra',
    'extra',
    'wkt',
    'run',
  ])
})

test('batting figures: wides are not balls faced, no-balls are', () => {
  const balls = play([
    { bat: 'A', bowl: 'X', runs: 4 },
    { bat: 'A', bowl: 'X', extra: 'wide' },
    { bat: 'A', bowl: 'X', extra: 'noball', runs: 6 },
    { bat: 'A', bowl: 'X', runs: 1 },
    { bat: 'B', bowl: 'X', out: true },
    { bat: 'C', bowl: 'X', runs: 2 },
  ])
  const card = inningsCard(balls, 1)
  const [a, b, c] = card.batters
  assert.deepEqual([a.name, a.runs, a.balls, a.fours, a.sixes, a.sr], ['A', 11, 3, 1, 1, '366.7'])
  assert.deepEqual([b.name, b.runs, b.balls, b.out, b.outBowler], ['B', 0, 1, true, 'X'])
  assert.deepEqual([c.name, c.out], ['C', false])
  assert.deepEqual(card.extras, { wides: 1, noballs: 1, total: 2 })
  assert.deepEqual(card.total, {
    runs: 15,
    wickets: 1,
    legalBalls: 4,
    overs: '0.4',
    runRate: 0,
    target: null,
  })
  assert.deepEqual(card.fow, [{ wicket: 1, runs: 13, batter: 'B', overs: '0.3' }])
  assert.deepEqual(
    notOutBatters(card).map((p) => p.name),
    ['A', 'C'],
  )
})

test('bowling figures: extras charged to the bowler, maidens only for a clean full over', () => {
  const six = (bowl, extra = {}) => Array.from({ length: 6 }, (_, i) => ({ bat: 'A', bowl, ...extra, end: i === 5 }))
  const balls = play([
    ...six('X'), // maiden
    { bat: 'A', bowl: 'Y', extra: 'wide' },
    ...six('Y'), // 6 dots but a wide: not a maiden
    { bat: 'A', bowl: 'X', runs: 4 },
    { bat: 'A', bowl: 'X', out: true },
  ])
  const card = inningsCard(balls, 1)
  const x = card.bowlers.find((p) => p.name === 'X')
  const y = card.bowlers.find((p) => p.name === 'Y')
  assert.deepEqual([x.overs, x.maidens, x.runs, x.wickets, x.econ], ['1.2', 1, 4, 1, '3.00'])
  assert.deepEqual([y.overs, y.maidens, y.runs, y.wickets, y.econ], ['1.0', 0, 1, 0, '1.00'])
})

test('innings that has not started gives null; cycleBalls keeps one loop, oldest first', () => {
  const old = play([{ bat: 'A', bowl: 'X' }], { cycle: 1, startSeq: 1 })
  const now = play(
    [
      { bat: 'A', bowl: 'X' },
      { bat: 'A', bowl: 'X' },
    ],
    { cycle: 2, startSeq: 2 },
  )
  const mixed = [...now, ...old].reverse() // newest first, like the feed
  const cycle2 = cycleBalls(mixed, 2)
  assert.deepEqual(
    cycle2.map((b) => b.seq),
    [2, 3],
  )
  assert.equal(inningsCard(cycle2, 2), null)
})

test('partnership resets at each wicket', () => {
  const balls = play([
    { bat: 'A', bowl: 'X', runs: 4 },
    { bat: 'A', bowl: 'X', out: true },
    { bat: 'B', bowl: 'X', runs: 1 },
    { bat: 'C', bowl: 'X', extra: 'wide' },
    { bat: 'C', bowl: 'X', runs: 2 },
  ])
  assert.deepEqual(partnership(balls, 1), { runs: 4, balls: 2 })
})

test('chase: runs needed, balls left, required rate', () => {
  assert.equal(chase({ runs: 10, legal_balls: 6, target: null }, 10), null)
  assert.deepEqual(chase({ runs: 60, legal_balls: 30, target: 121 }, 10), {
    target: 121,
    need: 61,
    ballsLeft: 30,
    rrr: '12.20',
  })
  // target passed: need never goes negative; no balls left: no rate
  assert.deepEqual(chase({ runs: 125, legal_balls: 60, target: 121 }, 10), {
    target: 121,
    need: 0,
    ballsLeft: 0,
    rrr: null,
  })
})

test('over summaries: newest first, runs and wickets per over, last over can be incomplete', () => {
  const balls = play([
    { bat: 'A', bowl: 'X', runs: 1 },
    { bat: 'A', bowl: 'X', extra: 'wide' },
    { bat: 'A', bowl: 'X' },
    { bat: 'A', bowl: 'X', out: true },
    { bat: 'B', bowl: 'X', runs: 4 },
    { bat: 'B', bowl: 'X' },
    { bat: 'B', bowl: 'X', runs: 6, end: true },
    { bat: 'B', bowl: 'Y', runs: 2 },
  ])
  const [current, first] = overSummaries(balls, 1)
  assert.deepEqual([current.over, current.runs, current.complete, current.bowler], [1, 2, false, 'Y'])
  assert.deepEqual([first.over, first.runs, first.wickets, first.complete, first.balls.length], [0, 12, 1, true, 7])
  assert.equal(first.score.runs, 12)
})

test('match result: chased, defended, tied, or still going', () => {
  const s = (runs, wickets, legal) => ({ runs, wickets, legal_balls: legal, target: 121 })
  assert.equal(matchResult(s(122, 3, 50), 10, 'B', 'K'), 'B won by 7 wickets')
  assert.equal(matchResult(s(121, 9, 50), 10, 'B', 'K'), 'B won by 1 wicket')
  assert.equal(matchResult(s(100, 4, 60), 10, 'B', 'K'), 'K won by 20 runs')
  assert.equal(matchResult(s(119, 10, 40), 10, 'B', 'K'), 'K won by 1 run')
  assert.equal(matchResult(s(120, 6, 60), 10, 'B', 'K'), 'Match tied')
  assert.equal(matchResult(s(90, 2, 40), 10, 'B', 'K'), null)
  assert.equal(matchResult({ runs: 50, wickets: 1, legal_balls: 30, target: null }, 10, 'K', 'B'), null)
})

// node --test scripts/loadtest.test.mjs
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { analyse } from './loadtest.mjs'

// m(seq, recv, delay) -> one received ball
const m = (seq, recv, delay = null) => ({ seq, recv, delay })
const client = (id, msgs, error = null) => ({ id, msgs, error })

test('all clients got every ball in order -> ok', () => {
  const r = analyse([
    client(0, [m(5, 100, 20), m(6, 200, 30), m(7, 300, 40)]),
    client(1, [m(5, 105, 25), m(6, 210, 35), m(7, 301, 45)]),
  ])
  assert.equal(r.ok, true)
  assert.equal(r.worstDelay, 45)
  assert.equal(r.worstSpread, 10)
  assert.deepEqual(r.missed, [])
})

test('a gap in one client is reported as missed seq', () => {
  const r = analyse([client(0, [m(5, 1), m(6, 1), m(7, 1)]), client(1, [m(5, 1), m(7, 1)])])
  assert.equal(r.ok, false)
  assert.deepEqual(r.missed, [{ client: 1, seq: 6 }])
})

test('out of order and duplicates are counted; out of order fails', () => {
  const r = analyse([client(0, [m(5, 1), m(5, 1), m(7, 1), m(6, 1)])])
  assert.equal(r.duplicates, 1)
  assert.equal(r.outOfOrder, 1)
  assert.equal(r.ok, false)
})

test('slow delivery, failed client, or no balls at all -> not ok', () => {
  assert.equal(analyse([client(0, [m(1, 1, 1500)])]).ok, false)
  assert.equal(analyse([client(0, [], 'closed early (code 4004)')]).ok, false)
  assert.equal(analyse([client(0, [])]).ok, false)
})

test('warm-up balls (replayed to slow connectors) are not timed but still checked for gaps', () => {
  // Ball 5 came while client 1 was still connecting: it got it 4.6 s late as replay.
  const clients = [client(0, [m(5, 100, 40), m(6, 2600, 50)]), client(1, [m(5, 4700, 4640), m(6, 2610, 60)])]
  const timedAll = analyse(clients)
  assert.equal(timedAll.worstDelay, 4640) // what the old script reported
  const r = analyse(clients, 5)
  assert.equal(r.warmup, 1)
  assert.equal(r.worstDelay, 60)
  assert.equal(r.worstSpread, 10)
  // ...but a gap inside the warm-up is still a miss
  const gap = analyse([client(0, [m(4, 1), m(5, 1), m(6, 9, 30)]), client(1, [m(4, 1), m(6, 9, 30)])], 5)
  assert.deepEqual(gap.missed, [{ client: 1, seq: 5 }])
  // ...and if every ball was warm-up, nothing was timed -> not ok
  assert.equal(analyse([client(0, [m(5, 1, 10)])], 5).ok, false)
})

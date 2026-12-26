// node --test scripts/loadtest.test.mjs
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { analyse } from './loadtest.mjs'

const times = (entries) => new Map(entries)

test('all clients got every ball in order -> ok', () => {
  const clients = [
    { id: 0, seqs: [5, 6, 7], delays: [20, 30, 40], error: null },
    { id: 1, seqs: [5, 6, 7], delays: [25, 35, 45], error: null },
  ]
  const r = analyse(
    clients,
    times([
      [5, [100, 105]],
      [6, [200, 210]],
      [7, [300, 301]],
    ]),
  )
  assert.equal(r.ok, true)
  assert.equal(r.worstDelay, 45)
  assert.equal(r.worstSpread, 10)
  assert.deepEqual(r.missed, [])
})

test('a gap in one client is reported as missed seq', () => {
  const clients = [
    { id: 0, seqs: [5, 6, 7], delays: [], error: null },
    { id: 1, seqs: [5, 7], delays: [], error: null },
  ]
  const r = analyse(
    clients,
    times([
      [5, [1]],
      [6, [1]],
      [7, [1]],
    ]),
  )
  assert.equal(r.ok, false)
  assert.deepEqual(r.missed, [{ client: 1, seq: 6 }])
})

test('out of order and duplicates are counted; out of order fails', () => {
  const clients = [{ id: 0, seqs: [5, 5, 7, 6], delays: [], error: null }]
  const r = analyse(
    clients,
    times([
      [5, [1]],
      [6, [1]],
      [7, [1]],
    ]),
  )
  assert.equal(r.duplicates, 1)
  assert.equal(r.outOfOrder, 1)
  assert.equal(r.ok, false)
})

test('slow delivery, failed client, or no balls at all -> not ok', () => {
  const slow = analyse([{ id: 0, seqs: [1], delays: [1500], error: null }], times([[1, [1]]]))
  assert.equal(slow.ok, false)
  const failed = analyse([{ id: 0, seqs: [], delays: [], error: 'closed early (code 4004)' }], times([]))
  assert.equal(failed.ok, false)
  const silent = analyse([{ id: 0, seqs: [], delays: [], error: null }], times([]))
  assert.equal(silent.ok, false)
})

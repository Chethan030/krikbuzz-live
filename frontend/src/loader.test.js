import { test } from 'node:test'
import assert from 'node:assert/strict'
import { SCENES, SCENE_MS, nextScene } from './loader.js'

test('scenes alternate: swing -> stumps -> swing', () => {
  assert.equal(nextScene('swing'), 'stumps')
  assert.equal(nextScene('stumps'), 'swing')
})

test('unknown scene falls back to the first one', () => {
  assert.equal(nextScene('nope'), SCENES[0])
})

test('every scene has a loop length that matches its animation', () => {
  assert.deepEqual(SCENE_MS, { swing: 3200, stumps: 4000 })
  for (const s of SCENES) assert.ok(SCENE_MS[s] > 0)
})

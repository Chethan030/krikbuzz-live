import { test } from 'node:test'
import assert from 'node:assert/strict'
import { parseRoute, hrefFor } from './route.js'

test('empty or unknown hash is the match page', () => {
  for (const h of ['', '#', '#/', '#/nope', undefined, null]) assert.equal(parseRoute(h), 'match')
})

test('login hash variants', () => {
  for (const h of ['#/login', '#login', '#/login?next=x', '#/login/']) assert.equal(parseRoute(h), 'login')
})

test('hrefFor round-trips', () => {
  for (const r of ['match', 'login']) assert.equal(parseRoute(hrefFor(r)), r)
})

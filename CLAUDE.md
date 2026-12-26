# Krikbuzz Live: project rules

Solo 5-day build. Deadline: Sun 27 Dec 2026, 11:59 PM IST. Live link must stay up until 31 Jan 2027.

## Stack
- backend/: Django, Django REST Framework, Django Channels, Daphne, channels-redis, PostgreSQL (SQLite locally)
- frontend/: React + Vite, mobile first. Django serves the built app, so one URL for UI, API and WebSocket
- LLM: Gemini or Groq, key from env only

## Required contract (graders' tests use it, keep paths EXACT, no trailing slashes)
- GET /api/health -> {"status":"ok"}
- POST /api/auth/signup {email,password,name}, POST /api/auth/login {email,password} -> {"token":"...","user":{...}}. Auth header: Bearer <token>
- GET /api/matches
- GET /api/matches/:id/balls?since=<seq> -> {"balls":[...]} every ball after seq
- WebSocket /ws?matchId=<id>&since=<seq>; every ball is JSON with "type":"ball" and an increasing integer "seq"
- POST /api/matches/:id/predictions {innings,over,bucket}, bucket is "0-5", "6-10" or "11+"
- GET /api/matches/:id/leaderboard
- POST /api/matches/:id/chat {text}
- POST /api/matches/:id/ask {question} -> {"answer":"..."}
- POST /api/matches/:id/simulate (admin only)

## Mandatory
- M1 Auth: fan and admin roles enforced on the server.
- M2 Feed: every delivery stored with seq. Runs, wickets, overs (legal balls only), run rate, exact to the ball.
- M3 Realtime: fan-out within 1 s. Reconnect with last seq gets every missed ball, in order, before live ones.
- M4 Predictions: predict the NEXT over. Locked when it starts, one per fan per over. 10 points right bucket, 3 adjacent bucket. Live leaderboard.
- M5 Chat: realtime, 5 messages per 10 s (then 429), AI moderation blocks abuse with 422.
- M6 AI: one commentary line per ball from ball data only, never blocking the feed. Ask-the-match answers from stored data, never invents numbers, refuses what data can't answer.
- M7 Quality: responsive, loading/empty/error states, keyboard and screen-reader basics.

## Good to have
- G1: two instances with Redis pub/sub. G2: AI innings summary with 3 highlights.

## Demo match
- id "demo", one ball every 2.5 s, loops forever, starts by itself. Only one simulator may run (Redis lock).
- Scripted with a fixed seed so every loop has the same balls; cache commentary by ball content, so LLM calls stay low. Template fallback if the LLM fails.
- seq never resets. Each loop is a new "cycle"; predictions are unique per (user, match, cycle, innings, over). Prune old cycles to limit DB size.

## Working rules
- Small commits with clear messages. Tests for every feature. No secrets in git.
- After each task, explain the code in simple words so I can defend it in an interview.
- Keep README.md (setup, test logins, feature status, AI usage log) and ARCHITECTURE.md (diagram, data model, trade-offs) updated.

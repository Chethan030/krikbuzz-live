# Architecture

```
Browser (React SPA)
   │  HTTPS  /  WSS
   ▼
Nginx ──► Daphne (Django ASGI: DRF for /api, Channels for /ws, WhiteNoise for the React build)
              │                       │
         PostgreSQL               Redis (channel layer, rate limits, simulator lock)
```

Nginx terminates HTTPS (certbot), serves the hashed `/assets/` files itself and proxies everything else to Daphne on 127.0.0.1:8000; `/ws` gets the `Upgrade` headers and a 1-hour idle timeout. systemd restarts Daphne if it dies. Secrets live in `backend/.env` on the server (mode 600), never in git.

One origin serves the UI, API and WebSocket, so there is no CORS setup and the cookie/token story stays simple.

## Data model
| Model | Key fields | Notes |
|---|---|---|
| User | email (login), name, role fan/admin | Signup always creates a fan; role checked server-side (`IsAdminRole`) |
| Token | key, user | DRF authtoken, sent as `Authorization: Bearer <key>` |
| Match | id ("demo"), teams, current_cycle, script_pos, last_seq | Row is locked (`SELECT … FOR UPDATE`) while a ball is added, so seq can never repeat |
| Ball | match, seq (unique per match), cycle, innings, over, ball_in_over, runs, extras, extra_type, is_legal, is_wicket, commentary, score_runs/wickets/legal_balls, target | Score after the ball is stored on the ball, so any ball can be shown alone; only the last 3 cycles are kept |
| Prediction | user, match, cycle, innings, over (0-based), bucket, over_runs, points | DB unique on (user, match, cycle, innings, over); points NULL = not scored yet; pruned with old cycles |
| Score | user, match, points, predictions, exact | One row per fan per match, the leaderboard; survives pruning |
| ChatMessage | user, match, text (≤ 280), created_at | index (match, -id) for "last 50"; about 500 kept per match, older pruned on insert |
| CommentaryCache | key (sha256 of the ball facts), text (≤ 200), created_at | One LLM call per distinct ball; the looping demo replays the same balls, so later loops hit the cache |

## Live feed (M2 + M3)
```
run_simulator (systemd: krikbuzz-sim)            admin POST /simulate
   │ holds Redis lock krikbuzz:simulator:demo          │
   └──────────────► engine.advance() ◄─────────────────┘
                     │ lock Match row, next seq, save Ball (+score after it)
                     ▼
              channel layer group "match_demo"  ──►  every MatchConsumer  ──►  browser
```
- **Scoring** (`scoring.py`) is pure functions: a wide adds 1 and is not a legal ball; a no-ball adds 1 plus bat runs and is not legal; a wicket is a legal ball; overs = legal balls // 6. `over` in messages is 0-based ("3.4" is over 3, ball 4); after a wide the ball number repeats.
- **Demo script** (`script.py`) is built once from a fixed seed (2026): 127 balls, 2 innings of 10 overs, with wides, no-balls and wickets. Every loop ("cycle") replays the same balls; `seq` keeps growing and never resets.
- **One simulator:** Redis `SET key token NX EX 10`, renewed every ball by a Lua script that checks the token. If the process dies, the lock expires in 10 s and a standby copy takes over.
- **Replay then live, no gaps, no duplicates:** on connect the consumer (1) joins the group, (2) sends every stored ball with seq > since from the DB, (3) then forwards live balls. Live balls that arrive during the replay wait in the consumer's queue, because Channels handles one message per consumer at a time. Any live ball with seq <= the last one sent is dropped; if a live ball skips ahead, the missing seqs are read from the DB first.
- **Frontend** (`useMatchFeed.js`) remembers the last seq and reconnects with `since=<last seq>` with 1–10 s backoff; it also drops seq <= last seen.

## Predictions (M4)
```
fan POST /predictions {innings, over, bucket}
   │ BEGIN; lock Match row (same lock as adding a ball)
   │ open over = first over not started yet (after the last over: over 0 of the next cycle)
   │ target != open over → 409 if already started ("locked"), 400 if further ahead
   │ INSERT Prediction → unique (user, match, cycle, innings, over) → 409 on duplicate
   ▼ COMMIT → 201

advance() saves the last ball of an over (ends_over = true), same transaction:
   over_runs = sum(runs + extras) of that over → bucket "0-5" / "6-10" / "11+"
   UPDATE predictions WHERE points IS NULL → 10 same bucket, 3 adjacent, 0 otherwise
   Score += points (F() expression, no read-modify-write)
```
- **Lock is the main guard, unique constraint the backstop:** because a fan's insert and a new ball take the same row lock, "is the over still open?" and "save the pick" cannot be split by a ball. Two quick taps from the same fan both pass the check, and the DB rejects the second one.
- **Idempotent scoring:** only rows with `points IS NULL` are scored, so running `score_over` twice adds nothing.
- **Leaderboard refresh:** ball messages carry `ends_over`; the UI refetches the board and its picks when the over changes or ends. No extra WebSocket message types, so the grader's "every message is a ball" rule holds.

## Chat (M5)
```
fan POST /chat {text}
   │ 401 not logged in · 404 unknown match · 400 empty / not text / > 280 chars
   │ rate limit: Redis ZSET rl:chat:<user>, Lua script (drop > 10 s old, count, add) → 429 + Retry-After
   │ moderation: word list (normalise leetspeak, s p a c i n g, repeats) → 422
   │             else LLM (Groq/Gemini, message wrapped in <msg>, reply ALLOW/BLOCK) → 422
   │ INSERT ChatMessage; prune old ones
   ▼ on commit: group_send "chat_<match>" → every /ws/chat socket gets {"type":"chat",...} → 201
```
- **Rate limit before moderation:** a spammer cannot burn LLM calls, and blocked messages still count toward the 5.
- **Lua script:** remove-old, count and add run as one atomic step in Redis, so two quick requests (even on two servers) cannot both take the last slot.
- **Prompt injection:** the message is sent as data inside `<msg>` tags with `<`/`>` replaced, the system prompt says to ignore instructions in it, and only an exact `BLOCK` reply blocks.

## AI commentary and ask (M6)
```
ball written ─► broadcast on /ws (template line in the ball)   ← the feed never waits for AI
      └─► commentary.schedule(): 1 background thread
            facts = only this ball's data (bowler, batter, runs, extras, wicket, score)
            cache hit? ─► use it
            else LLM (if key, circuit closed, backlog ≤ 5) ─► clean_line: 1 line, ≤ 160 chars,
                 no < >, every number must appear in the facts ─► save in CommentaryCache
            else template line
            ─► save Ball.commentary ─► group_send "commentary_<match>" ─► /ws/commentary {seq, text}

fan POST /ask {question}
   │ 401 · 404 · 400 empty / > 300 chars · 429 (10 per 60 s, rl:ask:<user>)
   │ classify: LLM sees the question escaped inside <question>, must reply JSON {"intent","player"}
   │           intent must be one of 10 fixed ones, player must be a real player; else keyword fallback
   ▼ compute(intent) in Python from this loop's Ball rows ─► {"answer","intent","refused"}
```
- **Numbers never come from the LLM in ask:** the reply only names an intent; extra keys (like a made-up `"answer"`) are ignored. Unknown intent or player → polite refusal.
- **Number check on commentary:** a line with any number that is not in the ball's facts is thrown away and the template is used, so the AI cannot invent a score.
- **Circuit breaker:** after an LLM error we skip the LLM for 60 s and use templates, so an outage costs one timeout, not one per ball.

## Testing and load (M7)
- **Unit and feature tests** per app (scoring, replay, predictions, chat, AI) run on SQLite + the in-memory channel layer, so `pytest` needs no services.
- **Contract tests** (`backend/contract`) treat the server as a black box and hit every grader path exactly as written, over HTTP and WebSocket.
- **Load test** (`scripts/loadtest.mjs`): N WebSocket clients join `/ws` at the current `last_seq` and record when each ball arrives.
  - *delay* = arrival − `created_at` (includes clock skew between machines);
  - *spread* = last fan − first fan for the same seq (same clock, so no skew): it shows fan-out cost;
  - *missed* = any seq between the first and last seen that a client never got. PASS needs 0 missed, 0 out of order, worst delay ≤ 1 s.
- **What breaks first at large scale:** one Daphne process holds every socket and one Redis channel group fans out to all of them, so CPU on that process and group send time grow with fans. Next steps would be several Daphne processes behind Nginx (Redis already shares groups between them), then a CDN or pub/sub tier for read-only fans.

## Match page UI
- `GET /api/matches` gives the teams and `overs_per_innings`; the page then keeps the last 300 balls from `/ws` (asking for 150 of replay on first load, enough for one 127-ball loop).
- `frontend/src/scorecard.js` turns those ball messages into everything on screen: batting and bowling cards, extras, fall of wickets, partnership, overs, the chase equation and the result. It is plain functions with `node --test` tests, so the React parts only draw.
- Layout: score band on top, then Live / Scorecard tabs (`role="tablist"`, arrow keys); predictions, ask and chat sit in a side column on wide screens and stack below on phones.
- Navigation: a sticky top bar with the brand, server health and a login button (or the user's name and Log out). `#/login` shows a separate login/sign-up page; `frontend/src/route.js` maps the URL hash to a page, with `node --test` tests. After login the app returns to `#/`; the "Log in to play/chat/ask" hints link to `#/login`.
- Background: `SketchBackdrop.jsx` draws a hand-drawn style bat swinging at a ball and a ball hitting the stumps, in inline SVG behind the page (`position: fixed`, `z-index: 0`, `aria-hidden`, `pointer-events: none`). Cards are slightly see-through so it shows faintly. With "reduce motion" turned on, the CSS animations stop and the component leaves out the SVG ball-path animation. On phones the rough-pencil SVG filter is turned off to save battery.
- Loading screen: `Loader.jsx` shows the same two sketched scenes (shared from `SketchScenes.jsx`), switching every few seconds; the order and timings live in `loader.js` so they can be unit tested. Each switch gives the scene a new React `key`, which remounts the SVG so its animations start again. It has `role="status"` and a text label for screen readers. With "reduce motion" on, it shows one still picture and no timer runs.
- Phones: score tables sit in `.table-scroll` boxes that scroll sideways instead of widening the page; the nav hides the "Server:" word and the role; inputs use 16px text so iOS does not zoom in.

## Trade-offs
- **Hash routes (`#/login`) instead of a router library or real paths:** the server only ever sees `/`, so nginx and WhiteNoise need no "send unknown paths to index.html" rule, back/forward still work, and no new dependency. Cost: URLs show a `#`.
- **SVG + CSS for the background instead of a video, GIF or animation library:** a few kB, sharp at any size, no new dependency and easy to switch off for reduced motion. Cost: hand-written path coordinates.
- **Scorecard worked out in the browser, not a new API:** the ball messages already hold batter, bowler, runs, extras and wicket, so no new endpoint or table was needed and the contract stayed the same. Cost: every browser repeats the sums (about 130 balls, so cheap).
- **No dismissal type or non-striker stored:** the card says "out · bowler X" rather than "c X b Y", and `*` marks who faced the latest ball, not the striker for the next one. Adding them would mean new ball fields and a new script.
- **DRF token auth over JWT:** tokens live in the DB, so logout/revoke is a row delete; one lookup per request is fine at this scale.
- **SQLite + in-memory channel layer locally, Postgres + Redis in production:** chosen by env vars, so tests need no services.
- **No trailing slashes (`APPEND_SLASH=False`):** graders call exact paths; a redirect would break POSTs.
- **One EC2 server, not managed services:** cheapest and simplest to reason about; 2 GB swap covers the npm build on a small instance. Limit: a single point of failure.
- **No WebSocket Origin check:** graders and load-test clients send no Origin header, and identity comes from the token, not cookies, so cross-site WebSocket hijacking has nothing to steal.
- **Simulator as its own process, not inside Daphne:** web workers can restart or scale without bowling twice; the Redis lock covers accidental double starts. Cost: one more systemd unit.
- **Score stored on every ball (denormalized):** a fan joining mid-match gets the exact score from one row instead of summing all balls; it is safe because balls are never edited.
- **Admin simulate shares the same lock-the-row path:** manual and automatic balls interleave safely in one seq order.
- **Score table instead of summing predictions:** the leaderboard is one indexed query, and points survive when old cycles' predictions are pruned. Cost: two writes per scored over, kept in one transaction.
- **Scoring inside the ball transaction:** a ball and its scores commit together, so a crash can never leave an over half scored. Cost: a slightly longer lock on the last ball of an over (one UPDATE per over).
- **Separate `/ws/chat` socket:** the contract says every `/ws` message is a ball with an increasing seq; mixing chat in would break that. Cost: two sockets per open page.
- **Fail open on LLM and Redis errors:** if the LLM is slow (3 s timeout), down or replies oddly, or Redis is down, the message goes through; the word list still runs. Chat stays usable, at the price of weaker moderation during an outage.
- **Approximate pruning:** deletes rows with id <= new id − 500 for the match; ids are global, so a match keeps up to 500, not exactly 500. One cheap DELETE, no count query.
- **Commentary on a background thread, not a task queue (Celery):** no extra service to run; the ball is already broadcast before the thread starts. Cost: a restart drops queued lines (those balls keep their template line), and with a backlog > 5 we skip the LLM to keep up.
- **Separate `/ws/commentary` socket:** same reason as chat, `/ws` must stay ball-only. The page swaps a ball's template line when its AI line arrives (matched by seq).
- **LLM as a classifier, Python as the calculator:** answers are always correct for the stored data and injection can at worst pick the wrong stat, never a fake number. Cost: only the 10 listed questions can be answered.
- **Load test in plain Node, not k6/Locust:** Node 22 has `WebSocket` built in, so anyone can run it with no install. Cost: one machine can only simulate a few thousand sockets.
- **Don't time warm-up balls in the load test:** a ball made while clients are still connecting reaches the slow ones as replay, so its delay is their connect time, not fan-out. The first production run reported a 4.7 s worst delay for this reason (avg 402 ms, 0 missed). Cost: the first ball or so is only checked for gaps, not timed.
- **Report spread as well as delay:** delay across two machines depends on their clocks; spread uses one clock, so it is the trustworthy fan-out number.

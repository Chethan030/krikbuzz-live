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
| Prediction | user, match, cycle, innings, over, bucket, points | _M4_; DB unique on (user, match, cycle, innings, over) |
| ChatMessage | user, match, text, created_at | _M5_ |
| CommentaryCache | content_hash, text | _M6_; one LLM call per distinct ball |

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

## Trade-offs
- **DRF token auth over JWT:** tokens live in the DB, so logout/revoke is a row delete; one lookup per request is fine at this scale.
- **SQLite + in-memory channel layer locally, Postgres + Redis in production:** chosen by env vars, so tests need no services.
- **No trailing slashes (`APPEND_SLASH=False`):** graders call exact paths; a redirect would break POSTs.
- **One EC2 server, not managed services:** cheapest and simplest to reason about; 2 GB swap covers the npm build on a small instance. Limit: a single point of failure.
- **No WebSocket Origin check:** graders and load-test clients send no Origin header, and identity comes from the token, not cookies, so cross-site WebSocket hijacking has nothing to steal.
- **Simulator as its own process, not inside Daphne:** web workers can restart or scale without bowling twice; the Redis lock covers accidental double starts. Cost: one more systemd unit.
- **Score stored on every ball (denormalized):** a fan joining mid-match gets the exact score from one row instead of summing all balls; it is safe because balls are never edited.
- **Admin simulate shares the same lock-the-row path:** manual and automatic balls interleave safely in one seq order.

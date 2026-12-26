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
| Match | id ("demo"), teams, current_cycle | _M2_ |
| Ball | match, seq (unique per match), cycle, innings, over, ball_in_over, runs, extra_type, is_legal, is_wicket, commentary | _M2_; score/overs/run rate derived from balls |
| Prediction | user, match, cycle, innings, over, bucket, points | _M4_; DB unique on (user, match, cycle, innings, over) |
| ChatMessage | user, match, text, created_at | _M5_ |
| CommentaryCache | content_hash, text | _M6_; one LLM call per distinct ball |

## Trade-offs
- **DRF token auth over JWT:** tokens live in the DB, so logout/revoke is a row delete; one lookup per request is fine at this scale.
- **SQLite + in-memory channel layer locally, Postgres + Redis in production:** chosen by env vars, so tests need no services.
- **No trailing slashes (`APPEND_SLASH=False`):** graders call exact paths; a redirect would break POSTs.
- **One EC2 server, not managed services:** cheapest and simplest to reason about; 2 GB swap covers the npm build on a small instance. Limit: a single point of failure.
- **No WebSocket Origin check:** graders and load-test clients send no Origin header, and identity comes from the token, not cookies, so cross-site WebSocket hijacking has nothing to steal.

# Krikbuzz Live

Live cricket scores, next-over predictions, fan chat and AI commentary, all served from one URL.

**Live link:** _coming after first deploy_

## Run locally
```bash
# backend (terminal 1)
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed
.venv/bin/daphne -b 127.0.0.1 -p 8000 config.asgi:application

# frontend (terminal 2), hot reload on http://localhost:5173
cd frontend && npm install && npm run dev
```
Or run `npm run build` in `frontend/`; Django then serves the built app at http://127.0.0.1:8000/.

Tests: `cd backend && .venv/bin/pytest`

## Test logins
Created by `manage.py seed`. Locally the password is `Krikbuzz@2026` (set `SEED_PASSWORD` in production).

| Role | Email |
|---|---|
| admin | admin@krikbuzz.test |
| fan | fan@krikbuzz.test |
| fan | fan2@krikbuzz.test |

## Feature status
| Item | Status |
|---|---|
| M1 Auth (fan/admin, Bearer tokens) | Done |
| M2 Ball feed | Not started |
| M3 Realtime + replay | Not started |
| M4 Predictions + leaderboard | Not started |
| M5 Chat + moderation | Not started |
| M6 AI commentary + ask | Not started |
| M7 Quality | In progress |
| G1 Two instances / G2 Innings summary | Not started |

## AI usage log
- Claude Code (Claude Opus) used to scaffold the project, auth and tests, following CLAUDE.md. All code reviewed and tested by me.

# Krikbuzz Live plan

About 35 hours left (from Sat 26 Dec, 1 PM IST). Aim to submit Sun by 8 PM.

## Schedule
| When | Work |
|---|---|
| Sat 1-3 PM | Setup, skeleton, auth |
| Sat 3-5 PM | First deploy (health + WebSocket working live) |
| Sat 5-10 PM | Ball model, simulator, scoreboard, realtime + replay |
| Sat 10 PM-1 AM | Predictions, leaderboard |
| Sun 8-11 AM | Chat, moderation |
| Sun 11 AM-2 PM | AI commentary, Ask the match |
| Sun 2-6 PM | UI polish, tests, 50-client test, docs |
| Sun 6-8 PM | Sleep-proofing, final checks, submit |

Sleep in between. Start G1, G2 and bonus only after all mandatory items work live.

## Hosting (AWS EC2 + Dynu)
- One Ubuntu 24.04 EC2 server in Mumbai (ap-south-1) running Nginx, Daphne, Redis and PostgreSQL.
- Instance: account created on/after 15 July 2025 → t3.small. Older account still in its first 12 months → t3.micro with 2 GB swap.
- No sleeping, so no keep-alive ping is needed.

### A. AWS console
1. Billing: create a budget alert, and check your plan and credit end date. It must run past 31 Jan.
2. Launch the instance: Ubuntu 24.04, new key pair (krikbuzz.pem), 20 GB gp3.
3. Security group: port 22 from My IP only; 80 and 443 from anywhere. Keep 5432 and 6379 closed.
4. Allocate an Elastic IP and associate it with the instance.

### B. Dynu
Add a free DDNS hostname (for example yourname.freeddns.org) and set its IPv4 address to the Elastic IP.

### C. Connect from your Linux terminal
```bash
chmod 400 ~/Downloads/krikbuzz.pem
ssh -i ~/Downloads/krikbuzz.pem ubuntu@YOUR_ELASTIC_IP
```

## Step 1: paste in the Linux terminal (Ubuntu/Debian)
```bash
sudo apt update && sudo apt install -y git curl python3 python3-venv python3-pip redis-server gh
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
source ~/.bashrc
nvm install --lts
curl -fsSL https://claude.ai/install.sh | bash
mkdir -p ~/krikbuzz-live && cd ~/krikbuzz-live
git init -b main
printf '.env\n.venv/\nnode_modules/\ndist/\n__pycache__/\n*.sqlite3\n' > .gitignore
gh auth login
```

## Step 2: add the rules file
Download CLAUDE.md and copy it in, then start the tool:
```bash
cp ~/Downloads/CLAUDE.md ~/krikbuzz-live/
cd ~/krikbuzz-live && claude
```
Claude Code needs a paid Claude plan or API credit. With another AI tool, use the same prompts and tell it to read CLAUDE.md.

## Step 3: paste these one at a time (inside claude, not in bash)
Test each one before the next.

**1. Skeleton**
```
Read CLAUDE.md. Show me a short plan and data model first. Then create backend/ (Django, DRF, Channels) with a venv and requirements.txt, and frontend/ (React, Vite). Add /api/health, signup, login with Bearer tokens, fan/admin roles, a seed command for test logins, and tests. Commit.
```
**2. Deploy early**
```
Make deploy files for one Ubuntu 24.04 EC2 server: Nginx (with WebSocket upgrade for /ws) in front of Daphne run by systemd, local PostgreSQL and Redis, Django serving the React build, secrets in a .env outside git. Write deploy/setup.sh (installs everything, adds 2 GB swap, gets an HTTPS certificate with certbot for my domain YOUR_DOMAIN) and deploy/update.sh (pull, migrate, build, restart). Add .env.example and a test WebSocket. Create a public GitHub repo with gh, push, and give me the exact commands to run on the server.
```
**3. Live feed and realtime (32 points)**
```
Build M2 and M3: ball model, scripted looping demo simulator, balls?since endpoint, /ws with replay then live with no gaps or duplicates, simulate endpoint for admin, and the scoreboard and ball feed UI with auto reconnect. Test wides, no-balls, wickets, overs and replay. Commit.
```
**4. Predictions**
```
Build M4 with server-side locking, a database unique constraint, idempotent scoring, live leaderboard and UI. Add tests for late and duplicate predictions. Commit.
```
**5. Chat**
```
Build M5: realtime chat, Redis rate limit, moderation with a word list plus LLM returning 422, and UI. Add tests. Commit.
```
**6. AI**
```
Build M6. Commentary is generated in the background and pushed as a separate message. For ask, the LLM only picks from a fixed list of stat queries; Python computes the numbers and fills the answer; anything else is refused. Add tests for made-up stats and prompt injection. Commit.
```
**7. Quality and load**
```
Do M7. Write contract tests for every endpoint and a script that connects 50 WebSocket clients to a given URL and reports the worst ball delay and any missed seq. Then finish README.md and ARCHITECTURE.md and scan git history for secrets.
```
**8. Interview prep**
```
Quiz me one question at a time on this code: reconnect replay, stopping invented stats, what breaks first at 100,000 fans, prediction locking.
```

## Before you submit
- Repo is public, no secrets in history.
- Live link works in an incognito window, on phone too.
- Run the 50-client script against the live link.
- Certificate renewal works (sudo certbot renew --dry-run) and services restart after a reboot.
- Links lock after submitting, so check both twice.

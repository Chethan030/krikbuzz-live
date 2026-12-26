#!/usr/bin/env bash
# Deploy the latest code: pull, install, migrate, build, restart. Run on the server: bash deploy/update.sh
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$APP_DIR"

if [ -d .git ]; then git pull --ff-only; fi

cd "$APP_DIR/backend"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py collectstatic --noinput -v 0
.venv/bin/python manage.py seed

cd "$APP_DIR/frontend"
npm ci --no-audit --no-fund
npm run build

sudo systemctl restart krikbuzz
sleep 2
if curl -fsS http://127.0.0.1:8000/api/health >/dev/null; then
  echo "App is up: $(curl -s http://127.0.0.1:8000/api/health)"
else
  echo "Health check failed. Logs: sudo journalctl -u krikbuzz -n 50 --no-pager" >&2
  exit 1
fi

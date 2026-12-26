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

# Install or refresh both systemd units (safe to run every time).
for unit in krikbuzz krikbuzz-sim; do
  sed -e "s|__APP_DIR__|$APP_DIR|g" -e "s|__USER__|$(whoami)|g" "$APP_DIR/deploy/$unit.service" \
    | sudo tee "/etc/systemd/system/$unit.service" >/dev/null
done
sudo systemctl daemon-reload
sudo systemctl enable -q krikbuzz krikbuzz-sim
sudo systemctl restart krikbuzz krikbuzz-sim
sleep 2
if curl -fsS http://127.0.0.1:8000/api/health >/dev/null; then
  echo "App is up: $(curl -s http://127.0.0.1:8000/api/health)"
  echo "Simulator: $(systemctl is-active krikbuzz-sim)  (logs: sudo journalctl -u krikbuzz-sim -n 20 --no-pager)"
else
  echo "Health check failed. Logs: sudo journalctl -u krikbuzz -n 50 --no-pager" >&2
  exit 1
fi

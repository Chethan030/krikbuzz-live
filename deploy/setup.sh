#!/usr/bin/env bash
# One-time server setup for Ubuntu 24.04. Run from the cloned repo:  bash deploy/setup.sh your.domain [email]
# Safe to re-run: every step checks before it changes anything.
set -euo pipefail

DOMAIN="${1:?usage: bash deploy/setup.sh your.domain [email-for-certbot]}"
EMAIL="${2:-}"
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_USER="$(whoami)"
ENV_FILE="$APP_DIR/backend/.env"
step() { printf '\n\033[1;32m==> %s\033[0m\n' "$*"; }

step "Swap (2 GB) so builds don't run out of memory"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi

step "System packages"
sudo apt-get update -y
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
  nginx postgresql redis-server python3-venv python3-pip git curl openssl certbot python3-certbot-nginx
if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 22 ]; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi
sudo systemctl enable --now postgresql redis-server nginx

step "PostgreSQL database and .env (created once, kept outside git)"
if [ ! -f "$ENV_FILE" ]; then
  DB_PASS="$(openssl rand -hex 24)"
  sudo -u postgres psql -v ON_ERROR_STOP=1 <<SQL
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'krikbuzz') THEN
    CREATE ROLE krikbuzz LOGIN PASSWORD '$DB_PASS';
  ELSE
    ALTER ROLE krikbuzz PASSWORD '$DB_PASS';
  END IF;
END \$\$;
SQL
  sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname='krikbuzz'" | grep -q 1 \
    || sudo -u postgres createdb -O krikbuzz krikbuzz
  cat > "$ENV_FILE" <<ENV
DEBUG=false
SECRET_KEY=$(openssl rand -hex 32)
ALLOWED_HOSTS=$DOMAIN,localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://$DOMAIN
DATABASE_URL=postgres://krikbuzz:$DB_PASS@127.0.0.1:5432/krikbuzz
REDIS_URL=redis://127.0.0.1:6379/0
SEED_PASSWORD=Krikbuzz@2026
# LLM_API_KEY=
ENV
  chmod 600 "$ENV_FILE"
  echo "Wrote $ENV_FILE"
else
  echo "$ENV_FILE already exists, leaving it alone"
fi

step "Nginx site"
sed -e "s|__DOMAIN__|$DOMAIN|g" -e "s|__APP_DIR__|$APP_DIR|g" "$APP_DIR/deploy/nginx.conf" \
  | sudo tee /etc/nginx/sites-available/krikbuzz >/dev/null
sudo ln -sf /etc/nginx/sites-available/krikbuzz /etc/nginx/sites-enabled/krikbuzz
sudo rm -f /etc/nginx/sites-enabled/default
# Nginx (www-data) must be able to walk into the app folder to read the built files.
chmod o+x "$HOME" "$APP_DIR" "$APP_DIR/frontend" "$APP_DIR/backend" 2>/dev/null || true

step "systemd service"
sed -e "s|__APP_DIR__|$APP_DIR|g" -e "s|__USER__|$APP_USER|g" "$APP_DIR/deploy/krikbuzz.service" \
  | sudo tee /etc/systemd/system/krikbuzz.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable krikbuzz

step "Build and start the app"
bash "$APP_DIR/deploy/update.sh"

step "HTTPS certificate (Let's Encrypt)"
if [ -n "$EMAIL" ]; then CERT_MAIL=(-m "$EMAIL"); else CERT_MAIL=(--register-unsafely-without-email); fi
sudo certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --redirect "${CERT_MAIL[@]}"
sudo systemctl reload nginx

step "Done"
echo "Open https://$DOMAIN/api/health"

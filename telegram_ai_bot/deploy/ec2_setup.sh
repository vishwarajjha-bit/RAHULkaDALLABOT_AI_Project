#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# AWS EC2 (Ubuntu 22.04 / 24.04) One-Command Setup for Telegram AI Bot
# Usage: bash deploy/ec2_setup.sh
# ==============================================================================

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVICE_NAME="telegram-ai-bot"
RUN_USER="${SUDO_USER:-$USER}"

echo "==> Installing system packages (Python, venv, git)..."
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv python3-pip git

echo "==> Creating virtual environment in ${APP_DIR}/.venv..."
cd "$APP_DIR"
python3 -m venv .venv
"${APP_DIR}/.venv/bin/pip" install --upgrade pip
"${APP_DIR}/.venv/bin/pip" install -r requirements.txt

if [ ! -f "${APP_DIR}/.env" ]; then
  echo "==> Creating .env from .env.example..."
  cp "${APP_DIR}/.env.example" "${APP_DIR}/.env"
  FERNET_KEY="$("${APP_DIR}/.venv/bin/python" -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
  sed -i "s|^SESSION_ENCRYPTION_KEY=.*|SESSION_ENCRYPTION_KEY=${FERNET_KEY}|" "${APP_DIR}/.env"
  echo "    Generated a fresh SESSION_ENCRYPTION_KEY inside .env"
  echo "    ACTION REQUIRED: Edit ${APP_DIR}/.env and fill BOT_TOKEN, API_ID, API_HASH, ADMIN_IDS, APINEX_API_KEY!"
fi

echo "==> Installing systemd service (${SERVICE_NAME})..."
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
sudo tee "$SERVICE_FILE" > /dev/null <<EOF
[Unit]
Description=Telegram Multi-Account AI Group Controller Bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${APP_DIR}
ExecStart=${APP_DIR}/.venv/bin/python ${APP_DIR}/main.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable "${SERVICE_NAME}"

echo ""
echo "==> Running unit tests..."
"${APP_DIR}/.venv/bin/python" -m unittest discover -s tests -v

echo ""
echo "================================================================"
echo "Setup complete!"
echo "1. Fill your real keys in: nano ${APP_DIR}/.env"
echo "2. Start the bot 24/7:    sudo systemctl start ${SERVICE_NAME}"
echo "3. View live logs:        sudo journalctl -u ${SERVICE_NAME} -f"
echo "4. Restart after edits:   sudo systemctl restart ${SERVICE_NAME}"
echo "================================================================"

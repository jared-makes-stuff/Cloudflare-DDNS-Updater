#!/bin/bash
# Installation script for the Cloudflare DDNS systemd service.

set -euo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

SERVICE_NAME="cloudflare-ddns.service"
SERVICE_FILE="/etc/systemd/system/$SERVICE_NAME"

echo -e "${GREEN}Cloudflare DDNS Service Installation${NC}"
echo "======================================"
echo

if [ "${EUID:-$(id -u)}" -ne 0 ]; then
    echo -e "${RED}This script must be run as root (use sudo).${NC}"
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_USER="${DDNS_SERVICE_USER:-${SUDO_USER:-}}"

if [ -z "$SERVICE_USER" ] || [ "$SERVICE_USER" = "root" ]; then
    echo -e "${RED}Could not determine a non-root service user.${NC}"
    echo "Run with sudo as the target user, or set DDNS_SERVICE_USER before running."
    echo "Example: sudo DDNS_SERVICE_USER=myuser ./install-service.sh"
    exit 1
fi

if ! id "$SERVICE_USER" >/dev/null 2>&1; then
    echo -e "${RED}Service user does not exist: $SERVICE_USER${NC}"
    exit 1
fi

SERVICE_GROUP="$(id -gn "$SERVICE_USER")"
PYTHON_BIN="$(command -v python3 || true)"

echo "Script directory: $SCRIPT_DIR"
echo "Service user: $SERVICE_USER"
echo "Service group: $SERVICE_GROUP"

if [ -z "$PYTHON_BIN" ]; then
    echo -e "${RED}Python 3 is not installed or not on PATH.${NC}"
    exit 1
fi
echo "Python: $PYTHON_BIN"
echo

if [ ! -f "$SCRIPT_DIR/.env" ]; then
    echo -e "${RED}.env file not found at $SCRIPT_DIR/.env${NC}"
    echo "Create it from .env.example and configure it before installing the service."
    exit 1
fi

echo "Locking down .env permissions..."
chown "$SERVICE_USER:$SERVICE_GROUP" "$SCRIPT_DIR/.env"
chmod 600 "$SCRIPT_DIR/.env"

echo "Checking Python dependencies..."
if ! "$PYTHON_BIN" -c "import requests, dotenv" 2>/dev/null; then
    echo -e "${YELLOW}Python dependencies are not installed. Installing from requirements.txt...${NC}"
    "$PYTHON_BIN" -m pip install -r "$SCRIPT_DIR/requirements.txt"
fi

echo "Creating service file: $SERVICE_FILE"
cat > "$SERVICE_FILE" << EOF
[Unit]
Description=Cloudflare DDNS Updater
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$SERVICE_USER
Group=$SERVICE_GROUP
WorkingDirectory=$SCRIPT_DIR
Environment=PYTHONUNBUFFERED=1
ExecStart=$PYTHON_BIN $SCRIPT_DIR/ddns_updater.py
Restart=on-failure
RestartSec=30
RestartPreventExitStatus=1

# Security hardening
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=read-only

[Install]
WantedBy=multi-user.target
EOF

echo -e "${GREEN}Service file created successfully.${NC}"
echo

echo "Reloading systemd daemon..."
systemctl daemon-reload

echo "Enabling service to start on boot..."
systemctl enable "$SERVICE_NAME"

echo "Starting service..."
systemctl restart "$SERVICE_NAME"

echo
echo -e "${GREEN}Installation complete.${NC}"
echo
echo "Service status:"
systemctl status "$SERVICE_NAME" --no-pager
echo
echo -e "${GREEN}Useful commands:${NC}"
echo "  View logs:        journalctl -u $SERVICE_NAME -f"
echo "  Stop service:     sudo systemctl stop $SERVICE_NAME"
echo "  Restart service:  sudo systemctl restart $SERVICE_NAME"
echo "  Disable service:  sudo systemctl disable $SERVICE_NAME"
echo "  Service status:   sudo systemctl status $SERVICE_NAME"

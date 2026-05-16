#!/bin/bash
# Uninstallation script for the Cloudflare DDNS systemd service.

set -euo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

SERVICE_NAME="cloudflare-ddns.service"
SERVICE_FILE="/etc/systemd/system/$SERVICE_NAME"

echo -e "${YELLOW}Cloudflare DDNS Service Uninstallation${NC}"
echo "======================================="
echo

if [ "${EUID:-$(id -u)}" -ne 0 ]; then
    echo -e "${RED}This script must be run as root (use sudo).${NC}"
    exit 1
fi

if [ ! -f "$SERVICE_FILE" ]; then
    echo -e "${YELLOW}Service file not found. The service may not be installed.${NC}"
    exit 0
fi

echo "Stopping service..."
systemctl stop "$SERVICE_NAME" || true

echo "Disabling service..."
systemctl disable "$SERVICE_NAME" || true

echo "Removing service file..."
rm -f "$SERVICE_FILE"

echo "Reloading systemd daemon..."
systemctl daemon-reload

echo
echo -e "${GREEN}Uninstallation complete.${NC}"
echo "The DDNS updater service has been removed from your system."

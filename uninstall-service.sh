#!/bin/bash
# Uninstallation script for Cloudflare DDNS systemd service

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${YELLOW}Cloudflare DDNS Service Uninstallation${NC}"
echo "======================================="
echo

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo -e "${RED}This script must be run as root (use sudo)${NC}"
    exit 1
fi

SERVICE_FILE="/etc/systemd/system/cloudflare-ddns.service"

# Check if service exists
if [ ! -f "$SERVICE_FILE" ]; then
    echo -e "${YELLOW}Service file not found${NC}"
    echo "The service may not be installed."
    exit 0
fi

# Stop service
echo "Stopping service..."
systemctl stop cloudflare-ddns.service

# Disable service
echo "Disabling service..."
systemctl disable cloudflare-ddns.service

# Remove service file
echo "Removing service file..."
rm "$SERVICE_FILE"

# Reload systemd
echo "Reloading systemd daemon..."
systemctl daemon-reload

echo
echo -e "${GREEN}Uninstallation complete!${NC}"
echo "The DDNS updater service has been removed from your system."

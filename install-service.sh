#!/bin/bash
# Installation script for Cloudflare DDNS systemd service

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}Cloudflare DDNS Service Installation${NC}"
echo "======================================"
echo

# Get current directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "Script directory: $SCRIPT_DIR"

# Get current user
CURRENT_USER=$(whoami)
echo "Current user: $CURRENT_USER"
echo

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo -e "${RED}This script must be run as root (use sudo)${NC}"
    exit 1
fi

# Check if .env file exists
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    echo -e "${YELLOW}Warning: .env file not found!${NC}"
    echo "Please create .env from .env.example and configure it before continuing."
    read -p "Do you want to continue anyway? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Python 3 is not installed!${NC}"
    echo "Please install Python 3 first."
    exit 1
fi

# Check if pip packages are installed
echo "Checking Python dependencies..."
if ! python3 -c "import requests, dotenv" 2>/dev/null; then
    echo -e "${YELLOW}Python dependencies not installed${NC}"
    echo "Installing from requirements.txt..."
    pip3 install -r "$SCRIPT_DIR/requirements.txt"
fi

# Create service file from template
SERVICE_FILE="/etc/systemd/system/cloudflare-ddns.service"
echo "Creating service file: $SERVICE_FILE"

cat > "$SERVICE_FILE" << EOF
[Unit]
Description=Cloudflare DDNS Updater
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$CURRENT_USER
WorkingDirectory=$SCRIPT_DIR
ExecStart=/usr/bin/python3 $SCRIPT_DIR/ddns_updater.py
Restart=always
RestartSec=10

# Security hardening
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

echo -e "${GREEN}Service file created successfully${NC}"
echo

# Reload systemd
echo "Reloading systemd daemon..."
systemctl daemon-reload

# Enable service
echo "Enabling service to start on boot..."
systemctl enable cloudflare-ddns.service

# Start service
echo "Starting service..."
systemctl start cloudflare-ddns.service

echo
echo -e "${GREEN}Installation complete!${NC}"
echo
echo "Service status:"
systemctl status cloudflare-ddns.service --no-pager
echo
echo -e "${GREEN}Useful commands:${NC}"
echo "  View logs:        journalctl -u cloudflare-ddns.service -f"
echo "  Stop service:     sudo systemctl stop cloudflare-ddns.service"
echo "  Restart service:  sudo systemctl restart cloudflare-ddns.service"
echo "  Disable service:  sudo systemctl disable cloudflare-ddns.service"
echo "  Service status:   sudo systemctl status cloudflare-ddns.service"

# Cloudflare DDNS Updater

A Python script that automatically updates your Cloudflare DNS records when your public IP address changes. Perfect for home servers and dynamic IP scenarios.

## 📋 Table of Contents

- [Features](#features)
- [Quick Start Guide](#quick-start-guide)
- [Files Overview](#files-overview)
- [Detailed Setup](#detailed-setup)
- [Running as a Service](#running-as-a-background-service)
- [Usage Examples](#usage-examples)
- [How It Works](#how-it-works)
- [Troubleshooting](#troubleshooting)
- [Security Notes](#security-notes)

## ✨ Features

- 🔄 Continuously monitors your public IP address
- ☁️ Automatically updates Cloudflare DNS A records
- 🌐 **Multi-domain support** - Update multiple DNS records at once
- 🛡️ Built-in error handling and retry logic
- 📝 Timestamped logging with per-record status
- ⚙️ Configurable check intervals
- 🔒 Secure credential management via environment variables
- 🐧 Linux systemd service with auto-install scripts
- 🪟 Windows Task Scheduler compatible

---

## 🚀 Quick Start Guide

### Step 1: Install Python Dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Get Your Cloudflare Credentials

1. **API Token**: Visit https://dash.cloudflare.com/profile/api-tokens
   - Click "Create Token"
   - Use "Edit zone DNS" template
   - Select your zone(s)
   - Copy the token

2. **Zone ID**: Go to your domain's overview page in Cloudflare
   - Scroll down to the API section (right sidebar)
   - Copy the Zone ID

### Step 3: Configure Environment Variables
```bash
# On Linux/Mac
cp .env.example .env

# On Windows
copy .env.example .env
```

Edit `.env` and fill in your credentials:
```bash
CLOUDFLARE_API_TOKEN=your_actual_token_here
ZONE_ID=your_actual_zone_id_here
RECORD_NAMES=home.example.com
CHECK_INTERVAL=300
```

### Step 4: Test Run
```bash
python ddns_updater.py
```

You should see output like:
```
[2026-01-21 09:00:00] Starting Cloudflare DDNS Updater
[2026-01-21 09:00:00] Monitoring 1 record(s): home.example.com
[2026-01-21 09:00:00] Check interval: 300 seconds
[2026-01-21 09:00:01] Public IP: 203.0.113.42
[2026-01-21 09:00:02] [home.example.com] Cloudflare DNS IP: 203.0.113.42
[2026-01-21 09:00:02] ✓ [home.example.com] DNS record is up to date
```

### Step 5: Set Up Auto-Start (Optional)

**Linux:**
```bash
chmod +x install-service.sh
sudo ./install-service.sh
```

**Windows:** See [Windows Task Scheduler](#windows-task-scheduler) section below.

---

## 📁 Files Overview

| File | Purpose |
|------|---------|
| `ddns_updater.py` | Main Python script that monitors and updates DNS |
| `.env.example` | Template for configuration (copy to `.env`) |
| `.env` | Your actual configuration (create from `.env.example`) |
| `requirements.txt` | Python dependencies |
| `README.md` | This file - complete documentation |
| `install-service.sh` | Linux auto-install script for systemd service |
| `uninstall-service.sh` | Linux uninstall script for systemd service |
| `cloudflare-ddns.service` | systemd service template (for manual setup) |

---

## 🔧 Detailed Setup

### Installing Dependencies

The script requires two Python packages:
- `requests` - For HTTP API calls
- `python-dotenv` - For loading environment variables

```bash
pip install -r requirements.txt
# or
pip3 install -r requirements.txt
```

### Configuring Environment Variables

The `.env` file contains all configuration:

```bash
# Required: Your Cloudflare API Token
CLOUDFLARE_API_TOKEN=your_api_token_here

# Required: Your Cloudflare Zone ID
ZONE_ID=your_zone_id_here

# Required: DNS record name(s) to update
RECORD_NAMES=your.domain.com

# Optional: Check interval in seconds (default: 300 = 5 minutes)
CHECK_INTERVAL=300
```

#### Single Domain Example:
```bash
RECORD_NAMES=home.example.com
```

#### Multiple Domains Example:
```bash
RECORD_NAMES=home.example.com,vpn.example.com,server.example.com,nas.example.com
```

**Important:** All configured records will be updated to the same IP address (your current public IP).

### Getting Cloudflare Credentials

#### API Token (Recommended Method)

1. Go to https://dash.cloudflare.com/profile/api-tokens
2. Click **"Create Token"**
3. Select **"Edit zone DNS"** template
4. Under **Zone Resources**, select:
   - Include → Specific zone → `example.com` (your domain)
5. Click **"Continue to summary"**
6. Click **"Create Token"**
7. **Copy the token** (you won't see it again!)

**Required Permissions:** `Zone.DNS` (Edit)

#### Zone ID

1. Log into Cloudflare Dashboard
2. Click on your domain
3. Scroll down on the Overview page
4. Find the **API** section in the right sidebar
5. Copy the **Zone ID**

---

## 🖥️ Running as a Background Service

### Linux (systemd) - Automated Installation

**Recommended method** for Linux systems:

```bash
# Make the install script executable
chmod +x install-service.sh

# Run the installer (requires sudo)
sudo ./install-service.sh
```

**What the installer does:**
- ✅ Detects your Python path automatically
- ✅ Sets the correct script directory
- ✅ Creates the systemd service file
- ✅ Enables the service to start on boot
- ✅ Starts the service immediately
- ✅ Shows you the service status

**Managing the service:**
```bash
# View live logs
journalctl -u cloudflare-ddns.service -f

# Check service status
sudo systemctl status cloudflare-ddns.service

# Restart service (e.g., after updating .env)
sudo systemctl restart cloudflare-ddns.service

# Stop service
sudo systemctl stop cloudflare-ddns.service

# Disable auto-start
sudo systemctl disable cloudflare-ddns.service

# Completely remove the service
sudo ./uninstall-service.sh
```

### Linux (systemd) - Manual Installation

If you prefer to manually create the service:

1. Create service file at `/etc/systemd/system/cloudflare-ddns.service`:

```ini
[Unit]
Description=Cloudflare DDNS Updater
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=yourusername
WorkingDirectory=/path/to/Scripting
ExecStart=/usr/bin/python3 /path/to/Scripting/ddns_updater.py
Restart=always
RestartSec=10

# Security hardening (optional)
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

2. Enable and start the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable cloudflare-ddns.service
sudo systemctl start cloudflare-ddns.service
```

### Windows (Task Scheduler)

1. Open **Task Scheduler** (search in Start Menu)
2. Click **"Create Basic Task"** in the right sidebar
3. Name: `Cloudflare DDNS Updater`
4. Trigger: **"When the computer starts"**
5. Action: **"Start a program"**
   - Program/script: `python` (or `pythonw` for no console window)
   - Arguments: `C:\Users\Jared\Downloads\Scripting\ddns_updater.py`
   - Start in: `C:\Users\Jared\Downloads\Scripting`
6. Check **"Run whether user is logged on or not"**
7. Check **"Run with highest privileges"** (if needed)

**Alternative - Using PowerShell to run in background:**
```powershell
# Create a scheduled task via PowerShell
$action = New-ScheduledTaskAction -Execute "python.exe" -Argument "C:\Users\Jared\Downloads\Scripting\ddns_updater.py" -WorkingDirectory "C:\Users\Jared\Downloads\Scripting"
$trigger = New-ScheduledTaskTrigger -AtStartup
Register-ScheduledTask -Action $action -Trigger $trigger -TaskName "Cloudflare DDNS" -Description "Updates Cloudflare DNS with current IP"
```

---

## 💡 Usage Examples

### Example 1: Single Home Server
You have a home server and want `home.mydomain.com` to always point to your current IP:

**`.env` configuration:**
```bash
CLOUDFLARE_API_TOKEN=your_token
ZONE_ID=your_zone_id
RECORD_NAMES=home.mydomain.com
CHECK_INTERVAL=300
```

### Example 2: Multiple Services
You're running multiple services on the same network (NAS, VPN, Plex):

**`.env` configuration:**
```bash
CLOUDFLARE_API_TOKEN=your_token
ZONE_ID=your_zone_id
RECORD_NAMES=nas.mydomain.com,vpn.mydomain.com,plex.mydomain.com
CHECK_INTERVAL=300
```

All three DNS records will be updated to your current public IP.

### Example 3: Root Domain + Subdomain
You want both the root domain and www subdomain to point to your IP:

**`.env` configuration:**
```bash
CLOUDFLARE_API_TOKEN=your_token
ZONE_ID=your_zone_id
RECORD_NAMES=mydomain.com,www.mydomain.com
CHECK_INTERVAL=300
```

### Example 4: Frequent Checks
Your ISP changes your IP frequently, so you want to check every minute:

**`.env` configuration:**
```bash
CLOUDFLARE_API_TOKEN=your_token
ZONE_ID=your_zone_id
RECORD_NAMES=home.mydomain.com
CHECK_INTERVAL=60
```

---

## 🔍 How It Works

```mermaid
flowchart TD
    A[Script Starts] --> B[Load .env Configuration]
    B --> C[Validate Credentials]
    C --> D{Valid?}
    D -->|No| E[Exit with Error]
    D -->|Yes| F[Get Public IP]
    F --> G[Loop Through Each DNS Record]
    G --> H[Get Current Cloudflare IP for Record]
    H --> I{IPs Match?}
    I -->|Yes| J[Log: Up to Date]
    I -->|No| K[Update DNS Record]
    K --> L[Log: Successfully Updated]
    J --> M{More Records?}
    L --> M
    M -->|Yes| G
    M -->|No| N[Sleep for CHECK_INTERVAL]
    N --> F
```

### Process Details:

1. **Fetch Public IP**: Queries multiple services (ipify.org, ifconfig.me, icanhazip.com) with automatic fallback
2. **Check Each Record**: For each configured DNS record, queries Cloudflare API for current value
3. **Compare IPs**: Compares your public IP with each DNS record's IP
4. **Selective Updates**: Only updates records where IPs differ
5. **Wait & Repeat**: Sleeps for `CHECK_INTERVAL` seconds, then repeats

**Multi-Domain Support**: All configured records are updated to the same IP (your current public IP).

---

## 🐛 Troubleshooting

### Script exits immediately
**Cause:** Configuration issue in `.env` file  
**Solution:** 
- Verify `.env` file exists
- Check that all required fields are filled in
- Ensure no placeholder values remain (e.g., `your_api_token_here`)

### "ERROR: CLOUDFLARE_API_TOKEN not set in .env file"
**Cause:** Missing or invalid API token  
**Solution:**
- Create `.env` from `.env.example` template
- Get a valid API token from Cloudflare
- Paste it into `.env` file

### "ERROR: No A record found for example.com"
**Cause:** DNS record doesn't exist in Cloudflare  
**Solution:**
- Log into Cloudflare Dashboard
- Go to DNS settings for your domain
- Create an A record with the name you specified
- Make sure the name matches exactly (including subdomain)

### "Failed to fetch public IP from all services"
**Cause:** Network connectivity issue  
**Solution:**
- Check your internet connection
- Verify firewall isn't blocking outbound HTTP requests
- Try accessing https://api.ipify.org in a browser

### API errors (401, 403)
**Cause:** Authentication or permission issues  
**Solution:**
- Verify API token hasn't expired
- Check token has `Zone.DNS` Edit permission
- Ensure Zone ID is correct
- Regenerate token if necessary

### Service won't start on Linux
**Cause:** Missing dependencies or permissions  
**Solution:**
```bash
# Check service status for error details
sudo systemctl status cloudflare-ddns.service

# Check logs
journalctl -u cloudflare-ddns.service -n 50

# Reinstall dependencies
pip3 install -r requirements.txt

# Verify .env file exists and has correct permissions
ls -la .env
```

### IP updates but services still unreachable
**Cause:** Cloudflare proxy or DNS propagation  
**Solution:**
- Check if DNS record is proxied (orange cloud) in Cloudflare
- DNS propagation can take a few minutes
- Test with: `nslookup home.example.com`
- Try clearing your local DNS cache

---

## 🔒 Security Notes

### Best Practices

- ✅ **Never commit `.env` to version control** - Add `.env` to `.gitignore`
- ✅ **Use API Tokens, not API Keys** - Tokens have limited scope and can be revoked
- ✅ **Minimum permissions** - Only grant `Zone.DNS` Edit permission
- ✅ **Limit token scope** - Restrict to specific zones only
- ✅ **Rotate tokens periodically** - Generate new tokens every 6-12 months
- ✅ **Monitor token usage** - Check Cloudflare audit logs periodically

### File Permissions (Linux)

Protect your `.env` file:
```bash
chmod 600 .env
```

This ensures only the owner can read/write the file.

### Viewing Logs Safely

When sharing logs for troubleshooting, **redact sensitive information**:
- API tokens
- Zone IDs
- Your public IP address (if concerned)

---

## 📝 Additional Resources

- [Cloudflare API Documentation](https://developers.cloudflare.com/api/)
- [Creating API Tokens](https://developers.cloudflare.com/fundamentals/api/get-started/create-token/)
- [systemd Service Documentation](https://www.freedesktop.org/software/systemd/man/systemd.service.html)

---

## 📄 License

This script is provided as-is for personal and commercial use.

## 🤝 Support

If you encounter issues:
1. Check the [Troubleshooting](#troubleshooting) section
2. Verify your `.env` configuration
3. Check service logs for detailed error messages
4. Ensure DNS records exist in Cloudflare before running the script

---

**Enjoy automatic DDNS updates! 🎉**

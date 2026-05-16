# Cloudflare DDNS Updater

A small Python service that keeps one or more Cloudflare DNS A records pointed at the current public IPv4 address of the machine running it.

This is intended for home servers, VPN endpoints, lab hosts, and other networks where the public IPv4 address may change.

## Features

- Monitors the current public IPv4 address.
- Updates one or more Cloudflare A records in a single zone.
- Uses Cloudflare API tokens.
- Validates public IP provider responses before updating DNS.
- Rechecks Cloudflare records every cycle so manual DNS drift is corrected.
- Uses Cloudflare PATCH updates instead of full record overwrites.
- Supports Linux `systemd` installation.
- Includes pytest coverage for core behavior.

## Tech Stack

- Python 3
- `requests` for HTTP calls
- `python-dotenv` for local `.env` configuration
- `pytest` for tests
- Optional Linux `systemd` service scripts

## Requirements

- Python 3.9 or newer recommended.
- A Cloudflare API token with `DNS Write` permission for the target zone.
- Existing Cloudflare A records for each configured hostname.

## Quick Start

Install dependencies:

```bash
python3 -m pip install -r requirements.txt
```

Create your local configuration:

```bash
cp .env.example .env
```

Edit `.env`:

```bash
CLOUDFLARE_API_TOKEN=YOUR_CLOUDFLARE_API_TOKEN_HERE
ZONE_ID=YOUR_CLOUDFLARE_ZONE_ID_HERE
RECORD_NAMES=YOUR_RECORD_NAME_HERE
CHECK_INTERVAL=300
REQUEST_TIMEOUT=10
```

Run the updater:

```bash
python3 ddns_updater.py
```

Expected startup output looks like this:

```text
[2026-05-16 09:00:00] Starting Cloudflare DDNS Updater
[2026-05-16 09:00:00] Monitoring 1 record(s): home.example.com
[2026-05-16 09:00:00] Check interval: 300 seconds
[2026-05-16 09:00:01] Public IPv4: 203.0.113.42
[2026-05-16 09:00:02] [home.example.com] DNS record is up to date
```

## Configuration

| Variable | Required | Default | Description |
|---|---:|---:|---|
| `CLOUDFLARE_API_TOKEN` | Yes | none | Cloudflare API token. Use a scoped token, not a global API key. |
| `ZONE_ID` | Yes | none | Cloudflare zone ID for the domain. |
| `RECORD_NAMES` | Yes | none | Comma-separated A record names to update. |
| `RECORD_NAME` | No | none | Backward-compatible single-record alias used only when `RECORD_NAMES` is unset. |
| `CHECK_INTERVAL` | No | `300` | Seconds between checks. Must be a positive integer. |
| `REQUEST_TIMEOUT` | No | `10` | HTTP timeout in seconds. Must be a positive integer. |

Multiple records are comma-separated:

```bash
RECORD_NAMES=home.example.com,vpn.example.com,nas.example.com
```

All configured records are updated to the same public IPv4 address.

## Cloudflare Setup

1. Go to the Cloudflare dashboard.
2. Create an API token using a DNS edit/write template.
3. Scope the token to the specific zone when possible.
4. Copy the zone ID from the domain overview page.
5. Make sure each hostname in `RECORD_NAMES` already exists as an A record.

The updater refuses to update a name when Cloudflare returns multiple matching A records for that name. This avoids silently changing the wrong record.

## Running as a systemd Service

Create and verify `.env` first, then run:

```bash
chmod +x install-service.sh
sudo ./install-service.sh
```

The installer:

- Uses the invoking sudo user as the service user.
- Refuses to install as `root` unless you explicitly set `DDNS_SERVICE_USER`.
- Sets `.env` ownership to the service user.
- Sets `.env` permissions to `600`.
- Creates `/etc/systemd/system/cloudflare-ddns.service`.
- Enables and starts the service.

To install under a specific existing user:

```bash
sudo DDNS_SERVICE_USER=ddns ./install-service.sh
```

Manage the service:

```bash
journalctl -u cloudflare-ddns.service -f
sudo systemctl status cloudflare-ddns.service
sudo systemctl restart cloudflare-ddns.service
sudo systemctl stop cloudflare-ddns.service
sudo systemctl disable cloudflare-ddns.service
```

Remove the service:

```bash
chmod +x uninstall-service.sh
sudo ./uninstall-service.sh
```

## Manual systemd Setup

Use `cloudflare-ddns.service` as a template. Replace:

- `YOUR_USERNAME`
- `YOUR_PRIMARY_GROUP`
- `/opt/cloudflare-ddns-updater`
- `/usr/bin/python3` if Python is installed elsewhere

After creating `/etc/systemd/system/cloudflare-ddns.service`:

```bash
sudo systemctl daemon-reload
sudo systemctl enable cloudflare-ddns.service
sudo systemctl start cloudflare-ddns.service
```

## Windows Task Scheduler

Windows can run the script with Task Scheduler:

1. Create a task that runs at startup.
2. Set the action program to your Python executable.
3. Set arguments to the full path of `ddns_updater.py`.
4. Set "Start in" to this repository directory so `.env` is loaded.

Example PowerShell shape:

```powershell
$repo = "C:\Path\To\Cloudflare-DDNS-Updater"
$action = New-ScheduledTaskAction -Execute "python.exe" -Argument "$repo\ddns_updater.py" -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -AtStartup
Register-ScheduledTask -Action $action -Trigger $trigger -TaskName "Cloudflare DDNS" -Description "Updates Cloudflare DNS with current IPv4"
```

## Testing

Install development dependencies:

```bash
python3 -m pip install -r requirements-dev.txt
```

Run tests:

```bash
pytest
```

The tests use mocked HTTP sessions. They do not call Cloudflare or public IP services.

## Development Notes

- Runtime dependencies are listed in `requirements.txt`.
- Test dependencies are listed in `requirements-dev.txt`.
- There is no build step for this project.
- No formatter or linter is currently configured. Keep changes consistent with the existing Python and shell style.
- See `CONTRIBUTING.md` for the basic pull request checklist.

## Security Notes

- Do not commit `.env`. This repository includes `.gitignore` rules for it.
- Use scoped Cloudflare API tokens with only the permissions required for DNS updates.
- Limit the token to the specific zone when possible.
- Protect `.env` on Linux with `chmod 600 .env`.
- Run the service as a non-root user.
- Redact API tokens, zone IDs, public IPs, and hostnames before sharing logs.

## Troubleshooting

### Configuration error on startup

Check `.env` for missing values, placeholder values, invalid integers, or record names that look like URLs instead of hostnames.

### No A record found

Create the A record in Cloudflare first. The updater updates existing records; it does not create new records.

### Multiple A records found

Cloudflare returned more than one A record for the same configured name. Remove the ambiguity in Cloudflare, then restart the updater.

### Public IPv4 lookup fails

Check outbound HTTPS connectivity from the host. The updater tries multiple public IP services and requires a valid IPv4 response.

### Cloudflare API errors

Verify that the token has DNS write permission, the token is scoped to the correct zone, and `ZONE_ID` matches the configured records.

## Known Limitations

- Only Cloudflare DNS A records are supported.
- Only public IPv4 addresses are supported.
- DNS records must already exist in Cloudflare; the updater does not create records.
- All configured records are updated to the same public IPv4 address.
- The repository does not currently include CI configuration.

## Future Improvements

- Optional AAAA record support for IPv6.
- Optional record creation when a configured record does not exist.
- CI workflow for tests on pull requests.
- Optional formatter/linter configuration.

## Repository Structure

| File | Purpose |
|---|---|
| `.editorconfig` | Basic editor formatting defaults. |
| `ddns_updater.py` | Main updater script. |
| `.env.example` | Configuration template. |
| `requirements.txt` | Runtime dependencies. |
| `requirements-dev.txt` | Test/development dependencies. |
| `tests/test_ddns_updater.py` | Unit tests for config, IP lookup, Cloudflare update behavior, and drift checks. |
| `tests/test_service_scripts.py` | Tests for publish-safe service script behavior. |
| `install-service.sh` | Linux systemd installer. |
| `uninstall-service.sh` | Linux systemd uninstaller. |
| `cloudflare-ddns.service` | Manual systemd template. |
| `CONTRIBUTING.md` | Contributor setup and pull request checklist. |

## License

TODO: Choose and add a license before publishing. Until a license is added, others do not have explicit permission to use, modify, or redistribute this project.

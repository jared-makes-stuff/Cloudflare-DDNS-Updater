#!/usr/bin/env python3
"""
Cloudflare DDNS Updater
Monitors public IP address and updates Cloudflare DNS records when changes are detected.
"""

import os
import sys
import time
import requests
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configuration
API_TOKEN = os.getenv('CLOUDFLARE_API_TOKEN')
ZONE_ID = os.getenv('ZONE_ID')
# Support both RECORD_NAMES (new) and RECORD_NAME (backward compatibility)
RECORD_NAMES_RAW = os.getenv('RECORD_NAMES') or os.getenv('RECORD_NAME', '')
RECORD_NAMES = [name.strip() for name in RECORD_NAMES_RAW.split(',') if name.strip()]
CHECK_INTERVAL = int(os.getenv('CHECK_INTERVAL', '300'))

# Cloudflare API endpoints
CLOUDFLARE_API_BASE = 'https://api.cloudflare.com/client/v4'

# Headers for Cloudflare API requests
HEADERS = {
    'Authorization': f'Bearer {API_TOKEN}',
    'Content-Type': 'application/json'
}


def log(message):
    """Print timestamped log message."""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f'[{timestamp}] {message}')


def validate_config():
    """Validate that all required environment variables are set."""
    if not API_TOKEN or API_TOKEN == 'your_api_token_here':
        log('ERROR: CLOUDFLARE_API_TOKEN not set in .env file')
        return False
    if not ZONE_ID or ZONE_ID == 'your_zone_id_here':
        log('ERROR: ZONE_ID not set in .env file')
        return False
    if not RECORD_NAMES or RECORD_NAMES == ['your.domain.com']:
        log('ERROR: RECORD_NAMES not set in .env file')
        return False
    return True


def get_public_ip():
    """Fetch the current public IP address."""
    try:
        # Using multiple services as fallback
        services = [
            'https://api.ipify.org',
            'https://ifconfig.me/ip',
            'https://icanhazip.com'
        ]
        
        for service in services:
            try:
                response = requests.get(service, timeout=10)
                if response.status_code == 200:
                    return response.text.strip()
            except requests.RequestException:
                continue
        
        log('ERROR: Failed to fetch public IP from all services')
        return None
    except Exception as e:
        log(f'ERROR: Exception while fetching public IP: {e}')
        return None


def get_dns_record(record_name):
    """Fetch the DNS record details from Cloudflare."""
    try:
        url = f'{CLOUDFLARE_API_BASE}/zones/{ZONE_ID}/dns_records'
        params = {'name': record_name, 'type': 'A'}
        
        response = requests.get(url, headers=HEADERS, params=params, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        
        if not data.get('success'):
            log(f'ERROR: [{record_name}] Cloudflare API returned failure: {data.get("errors")}')
            return None
        
        records = data.get('result', [])
        if not records:
            log(f'ERROR: [{record_name}] No A record found')
            return None
        
        return records[0]  # Return the first matching record
    except requests.RequestException as e:
        log(f'ERROR: [{record_name}] Failed to fetch DNS record: {e}')
        return None
    except Exception as e:
        log(f'ERROR: [{record_name}] Exception while fetching DNS record: {e}')
        return None


def update_dns_record(record_name, record_id, new_ip):
    """Update the DNS record with the new IP address."""
    try:
        url = f'{CLOUDFLARE_API_BASE}/zones/{ZONE_ID}/dns_records/{record_id}'
        
        # Get current record details first to preserve settings
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        current_record = response.json().get('result', {})
        
        # Prepare update data
        update_data = {
            'type': 'A',
            'name': record_name,
            'content': new_ip,
            'ttl': current_record.get('ttl', 1),  # Preserve TTL or use auto
            'proxied': current_record.get('proxied', False)  # Preserve proxy status
        }
        
        response = requests.put(url, headers=HEADERS, json=update_data, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get('success'):
            log(f'✓ [{record_name}] Successfully updated to {new_ip}')
            return True
        else:
            log(f'ERROR: [{record_name}] Failed to update DNS record: {data.get("errors")}')
            return False
    except requests.RequestException as e:
        log(f'ERROR: [{record_name}] Failed to update DNS record: {e}')
        return False
    except Exception as e:
        log(f'ERROR: [{record_name}] Exception while updating DNS record: {e}')
        return False


def main():
    """Main loop to monitor and update DNS records."""
    log('Starting Cloudflare DDNS Updater')
    
    # Validate configuration
    if not validate_config():
        log('Please configure your .env file with valid credentials')
        log('Copy .env.example to .env and fill in your details')
        sys.exit(1)
    
    log(f'Monitoring {len(RECORD_NAMES)} record(s): {", ".join(RECORD_NAMES)}')
    log(f'Check interval: {CHECK_INTERVAL} seconds')
    
    last_known_ip = None
    
    while True:
        try:
            # Get current public IP
            current_ip = get_public_ip()
            if not current_ip:
                log('Retrying in 60 seconds...')
                time.sleep(60)
                continue
            
            # Check if IP has changed
            if current_ip != last_known_ip:
                log(f'Public IP: {current_ip}')
                
                # Process each DNS record
                all_updated = True
                for record_name in RECORD_NAMES:
                    # Get DNS record from Cloudflare
                    dns_record = get_dns_record(record_name)
                    if not dns_record:
                        all_updated = False
                        continue
                    
                    cloudflare_ip = dns_record.get('content')
                    record_id = dns_record.get('id')
                    
                    log(f'[{record_name}] Cloudflare DNS IP: {cloudflare_ip}')
                    
                    # Update if different
                    if current_ip != cloudflare_ip:
                        log(f'[{record_name}] IP mismatch detected! Updating DNS record...')
                        if not update_dns_record(record_name, record_id, current_ip):
                            all_updated = False
                    else:
                        log(f'✓ [{record_name}] DNS record is up to date')
                
                # Only update last_known_ip if all records were processed successfully
                if all_updated:
                    last_known_ip = current_ip
            else:
                # IP hasn't changed, quiet mode
                pass
            
            # Wait before next check
            time.sleep(CHECK_INTERVAL)
            
        except KeyboardInterrupt:
            log('Shutting down gracefully...')
            sys.exit(0)
        except Exception as e:
            log(f'ERROR: Unexpected exception: {e}')
            log('Retrying in 60 seconds...')
            time.sleep(60)


if __name__ == '__main__':
    main()

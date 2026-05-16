#!/usr/bin/env python3
"""
Cloudflare DDNS Updater.

Monitors the public IPv4 address for this host and updates configured
Cloudflare DNS A records when their content drifts from that address.
"""

from __future__ import annotations

import ipaddress
import logging
import os
import sys
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

import requests
from dotenv import load_dotenv


CLOUDFLARE_API_BASE = "https://api.cloudflare.com/client/v4"
DEFAULT_CHECK_INTERVAL_SECONDS = 300
DEFAULT_REQUEST_TIMEOUT_SECONDS = 10
DEFAULT_IP_SERVICES = (
    "https://api.ipify.org",
    "https://ifconfig.me/ip",
    "https://icanhazip.com",
)
PLACEHOLDER_VALUES = {
    "YOUR_CLOUDFLARE_API_TOKEN_HERE",
    "YOUR_CLOUDFLARE_ZONE_ID_HERE",
    "YOUR_RECORD_NAME_HERE",
    "your_api_token_here",
    "your_actual_token_here",
    "your_token",
    "your_zone_id_here",
    "your_actual_zone_id_here",
    "your.domain.com",
}


logger = logging.getLogger("cloudflare_ddns")


@dataclass(frozen=True)
class Config:
    api_token: str
    zone_id: str
    record_names: Tuple[str, ...]
    check_interval: int = DEFAULT_CHECK_INTERVAL_SECONDS
    request_timeout: int = DEFAULT_REQUEST_TIMEOUT_SECONDS


class ConfigError(ValueError):
    """Raised when environment configuration is missing or invalid."""


class CloudflareAPIError(RuntimeError):
    """Raised when Cloudflare returns an unsuccessful API response."""


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="[%(asctime)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def load_config(env: Optional[Mapping[str, str]] = None) -> Config:
    """Load and validate configuration from environment variables."""
    if env is None:
        load_dotenv()
        env = os.environ

    api_token = _required_value(env, "CLOUDFLARE_API_TOKEN")
    zone_id = _required_value(env, "ZONE_ID")
    record_names = _parse_record_names(env.get("RECORD_NAMES") or env.get("RECORD_NAME", ""))
    check_interval = _parse_positive_int(
        env.get("CHECK_INTERVAL"),
        "CHECK_INTERVAL",
        DEFAULT_CHECK_INTERVAL_SECONDS,
    )
    request_timeout = _parse_positive_int(
        env.get("REQUEST_TIMEOUT"),
        "REQUEST_TIMEOUT",
        DEFAULT_REQUEST_TIMEOUT_SECONDS,
    )

    return Config(
        api_token=api_token,
        zone_id=zone_id,
        record_names=record_names,
        check_interval=check_interval,
        request_timeout=request_timeout,
    )


def _required_value(env: Mapping[str, str], key: str) -> str:
    value = (env.get(key) or "").strip()
    if not value or value in PLACEHOLDER_VALUES:
        raise ConfigError(f"{key} is missing or still set to a placeholder value")
    return value


def _parse_positive_int(raw_value: Optional[str], key: str, default: int) -> int:
    if raw_value is None or raw_value.strip() == "":
        return default
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ConfigError(f"{key} must be a positive integer") from exc
    if value <= 0:
        raise ConfigError(f"{key} must be a positive integer")
    return value


def _parse_record_names(raw_value: str) -> Tuple[str, ...]:
    values = [name.strip() for name in raw_value.split(",") if name.strip()]
    if not values or values == ["your.domain.com"]:
        raise ConfigError("RECORD_NAMES is missing or still set to a placeholder value")

    seen: Set[str] = set()
    record_names: List[str] = []
    for name in values:
        if name in PLACEHOLDER_VALUES:
            raise ConfigError("RECORD_NAMES contains a placeholder value")
        _validate_record_name(name)
        if name not in seen:
            seen.add(name)
            record_names.append(name)

    return tuple(record_names)


def _validate_record_name(record_name: str) -> None:
    if len(record_name) > 255:
        raise ConfigError(f"DNS record name is too long: {record_name}")
    if any(char.isspace() for char in record_name):
        raise ConfigError(f"DNS record name must not contain whitespace: {record_name}")
    if "://" in record_name or "/" in record_name:
        raise ConfigError(f"DNS record name must be a hostname, not a URL: {record_name}")


def parse_public_ipv4(raw_value: str) -> Optional[str]:
    """Return a normalized IPv4 string, or None if the input is not IPv4."""
    value = raw_value.strip()
    if not value:
        return None
    try:
        ip_address = ipaddress.ip_address(value)
    except ValueError:
        return None
    if ip_address.version != 4:
        return None
    return str(ip_address)


def get_public_ip(
    session: Optional[requests.Session] = None,
    services: Sequence[str] = DEFAULT_IP_SERVICES,
    timeout: int = DEFAULT_REQUEST_TIMEOUT_SECONDS,
) -> Optional[str]:
    """Fetch and validate the current public IPv4 address."""
    http = session or requests.Session()

    for service in services:
        try:
            response = http.get(service, timeout=timeout)
        except requests.RequestException as exc:
            logger.warning("Public IP service failed: %s (%s)", service, exc)
            continue

        if response.status_code != 200:
            logger.warning(
                "Public IP service returned HTTP %s: %s",
                response.status_code,
                service,
            )
            continue

        ip_address = parse_public_ipv4(response.text)
        if ip_address:
            return ip_address

        logger.warning("Public IP service returned a non-IPv4 response: %s", service)

    logger.error("Failed to fetch public IPv4 address from all services")
    return None


class CloudflareClient:
    def __init__(
        self,
        config: Config,
        session: Optional[requests.Session] = None,
        api_base: str = CLOUDFLARE_API_BASE,
    ) -> None:
        self.config = config
        self.session = session or requests.Session()
        self.api_base = api_base.rstrip("/")
        self.headers = {
            "Authorization": f"Bearer {config.api_token}",
            "Content-Type": "application/json",
        }

    def get_dns_record(self, record_name: str) -> Optional[Dict[str, Any]]:
        """Fetch exactly one Cloudflare A record for a configured name."""
        data = self._request(
            "GET",
            f"/zones/{self.config.zone_id}/dns_records",
            params={"name": record_name, "type": "A", "per_page": 100},
        )
        records = data.get("result", [])
        if not records:
            logger.error("[%s] No A record found", record_name)
            return None
        if len(records) > 1:
            logger.error("[%s] Multiple A records found; refusing ambiguous update", record_name)
            return None
        return records[0]

    def update_dns_record(self, record: Mapping[str, Any], new_ip: str) -> bool:
        """Patch a Cloudflare DNS A record with a new IPv4 content value."""
        record_id = record.get("id")
        record_name = str(record.get("name") or "")
        if not record_id:
            logger.error("[%s] DNS record is missing an id", record_name or "unknown")
            return False

        update_data: Dict[str, Any] = {
            "type": "A",
            "name": record_name,
            "content": new_ip,
        }
        for optional_field in ("ttl", "proxied", "comment", "tags", "settings"):
            if optional_field in record and record[optional_field] is not None:
                update_data[optional_field] = record[optional_field]

        self._request(
            "PATCH",
            f"/zones/{self.config.zone_id}/dns_records/{record_id}",
            json=update_data,
        )
        logger.info("[%s] Successfully updated to %s", record_name, new_ip)
        return True

    def _request(self, method: str, path: str, **kwargs: Any) -> Dict[str, Any]:
        url = f"{self.api_base}{path}"
        try:
            response = self.session.request(
                method,
                url,
                headers=self.headers,
                timeout=self.config.request_timeout,
                **kwargs,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise CloudflareAPIError(f"Cloudflare HTTP request failed: {exc}") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise CloudflareAPIError("Cloudflare returned a non-JSON response") from exc

        if not data.get("success"):
            errors = data.get("errors") or "unknown error"
            raise CloudflareAPIError(f"Cloudflare API returned failure: {errors}")
        return data


def sync_records(client: CloudflareClient, record_names: Sequence[str], public_ip: str, verbose: bool) -> bool:
    """Ensure all configured DNS records point to the given public IP."""
    all_processed = True

    for record_name in record_names:
        try:
            dns_record = client.get_dns_record(record_name)
            if not dns_record:
                all_processed = False
                continue

            cloudflare_ip = dns_record.get("content")
            if verbose:
                logger.info("[%s] Cloudflare DNS IP: %s", record_name, cloudflare_ip)

            if public_ip != cloudflare_ip:
                logger.info("[%s] IP mismatch detected; updating DNS record", record_name)
                if not client.update_dns_record(dns_record, public_ip):
                    all_processed = False
            elif verbose:
                logger.info("[%s] DNS record is up to date", record_name)
        except CloudflareAPIError as exc:
            logger.error("[%s] %s", record_name, exc)
            all_processed = False
        except requests.RequestException as exc:
            logger.error("[%s] Cloudflare request failed: %s", record_name, exc)
            all_processed = False

    return all_processed


def run(config: Config) -> None:
    logger.info("Starting Cloudflare DDNS Updater")
    logger.info("Monitoring %s record(s): %s", len(config.record_names), ", ".join(config.record_names))
    logger.info("Check interval: %s seconds", config.check_interval)

    session = requests.Session()
    client = CloudflareClient(config, session=session)
    last_known_ip: Optional[str] = None

    while True:
        try:
            current_ip = get_public_ip(session=session, timeout=config.request_timeout)
            if not current_ip:
                logger.info("Retrying in 60 seconds")
                time.sleep(60)
                continue

            public_ip_changed = current_ip != last_known_ip
            if public_ip_changed:
                logger.info("Public IPv4: %s", current_ip)

            all_processed = sync_records(
                client=client,
                record_names=config.record_names,
                public_ip=current_ip,
                verbose=public_ip_changed,
            )
            if all_processed:
                last_known_ip = current_ip

            time.sleep(config.check_interval)
        except KeyboardInterrupt:
            logger.info("Shutting down gracefully")
            sys.exit(0)
        except Exception as exc:
            logger.exception("Unexpected exception: %s", exc)
            logger.info("Retrying in 60 seconds")
            time.sleep(60)


def main() -> None:
    configure_logging()
    try:
        config = load_config()
    except ConfigError as exc:
        logger.error("Configuration error: %s", exc)
        logger.error("Copy .env.example to .env and fill in your Cloudflare settings")
        sys.exit(1)
    run(config)


if __name__ == "__main__":
    main()

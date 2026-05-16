from __future__ import annotations

from typing import Dict, List, Optional, Tuple, Union

import requests
import pytest

from ddns_updater import (
    CloudflareClient,
    Config,
    ConfigError,
    get_public_ip,
    load_config,
    parse_public_ipv4,
    sync_records,
)


def valid_env(**overrides: str) -> Dict[str, str]:
    env = {
        "CLOUDFLARE_API_TOKEN": "test-token",
        "ZONE_ID": "test-zone",
        "RECORD_NAMES": "home.example.com",
        "CHECK_INTERVAL": "300",
        "REQUEST_TIMEOUT": "10",
    }
    env.update(overrides)
    return env


class FakeResponse:
    def __init__(
        self,
        *,
        status_code: int = 200,
        text: str = "",
        json_data: Optional[Dict] = None,
    ) -> None:
        self.status_code = status_code
        self.text = text
        self._json_data = json_data if json_data is not None else {"success": True, "result": []}

    def json(self) -> Dict:
        return self._json_data

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class PublicIPSession:
    def __init__(self, responses: List[Union[FakeResponse, Exception]]) -> None:
        self.responses = responses
        self.calls: List[Tuple[str, int]] = []

    def get(self, url: str, timeout: int) -> FakeResponse:
        self.calls.append((url, timeout))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class CloudflareSession:
    def __init__(self, responses: List[FakeResponse]) -> None:
        self.responses = responses
        self.calls: List[Dict] = []

    def request(self, method: str, url: str, **kwargs) -> FakeResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        return self.responses.pop(0)


def test_load_config_accepts_record_name_backwards_compatibility() -> None:
    config = load_config(valid_env(RECORD_NAMES="", RECORD_NAME="old.example.com"))

    assert config.record_names == ("old.example.com",)


def test_load_config_rejects_invalid_check_interval() -> None:
    with pytest.raises(ConfigError, match="CHECK_INTERVAL"):
        load_config(valid_env(CHECK_INTERVAL="abc"))


def test_load_config_rejects_url_record_name() -> None:
    with pytest.raises(ConfigError, match="hostname"):
        load_config(valid_env(RECORD_NAMES="https://home.example.com"))


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [
        ("198.51.100.4\n", "198.51.100.4"),
        ("not-an-ip", None),
        ("2001:db8::1", None),
        ("", None),
    ],
)
def test_parse_public_ipv4(raw_value: str, expected: Optional[str]) -> None:
    assert parse_public_ipv4(raw_value) == expected


def test_get_public_ip_uses_fallback_and_rejects_invalid_response() -> None:
    session = PublicIPSession(
        [
            requests.Timeout("timed out"),
            FakeResponse(status_code=200, text="not-an-ip"),
            FakeResponse(status_code=200, text="198.51.100.4"),
        ]
    )

    assert get_public_ip(session=session, services=("one", "two", "three"), timeout=5) == "198.51.100.4"
    assert session.calls == [("one", 5), ("two", 5), ("three", 5)]


def test_get_dns_record_refuses_multiple_matching_records() -> None:
    session = CloudflareSession(
        [
            FakeResponse(
                json_data={
                    "success": True,
                    "result": [
                        {"id": "record-1", "name": "home.example.com", "content": "198.51.100.1"},
                        {"id": "record-2", "name": "home.example.com", "content": "198.51.100.2"},
                    ],
                }
            )
        ]
    )
    client = CloudflareClient(Config("token", "zone", ("home.example.com",)), session=session)

    assert client.get_dns_record("home.example.com") is None


def test_update_dns_record_uses_patch_and_preserves_optional_fields() -> None:
    session = CloudflareSession([FakeResponse(json_data={"success": True, "result": {}})])
    client = CloudflareClient(Config("token", "zone", ("home.example.com",), request_timeout=7), session=session)
    record = {
        "id": "record-id",
        "name": "home.example.com",
        "content": "198.51.100.1",
        "ttl": 300,
        "proxied": False,
        "comment": "DDNS record",
        "tags": ["owner:dns"],
        "settings": {"ipv4_only": True},
    }

    assert client.update_dns_record(record, "198.51.100.4") is True

    call = session.calls[0]
    assert call["method"] == "PATCH"
    assert call["timeout"] == 7
    assert call["json"] == {
        "type": "A",
        "name": "home.example.com",
        "content": "198.51.100.4",
        "ttl": 300,
        "proxied": False,
        "comment": "DDNS record",
        "tags": ["owner:dns"],
        "settings": {"ipv4_only": True},
    }


class DriftClient:
    def __init__(self) -> None:
        self.lookup_count = 0
        self.updates: List[Tuple[str, str]] = []

    def get_dns_record(self, record_name: str) -> Dict:
        self.lookup_count += 1
        if self.lookup_count == 1:
            return {"id": "record-id", "name": record_name, "content": "198.51.100.4"}
        return {"id": "record-id", "name": record_name, "content": "198.51.100.99"}

    def update_dns_record(self, record: Dict, new_ip: str) -> bool:
        self.updates.append((record["name"], new_ip))
        return True


def test_sync_records_rechecks_dns_even_when_public_ip_is_unchanged() -> None:
    client = DriftClient()

    assert sync_records(client, ("home.example.com",), "198.51.100.4", verbose=False) is True
    assert sync_records(client, ("home.example.com",), "198.51.100.4", verbose=False) is True

    assert client.lookup_count == 2
    assert client.updates == [("home.example.com", "198.51.100.4")]

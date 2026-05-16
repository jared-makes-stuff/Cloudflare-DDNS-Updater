from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_installer_uses_invoking_sudo_user_not_whoami_root() -> None:
    installer = (REPO_ROOT / "install-service.sh").read_text(encoding="utf-8")

    assert "SUDO_USER" in installer
    assert "DDNS_SERVICE_USER" in installer
    assert "CURRENT_USER=$(whoami)" not in installer
    assert "User=root" not in installer


def test_service_template_contains_non_root_placeholders() -> None:
    service_template = (REPO_ROOT / "cloudflare-ddns.service").read_text(encoding="utf-8")

    assert "User=YOUR_USERNAME" in service_template
    assert "Group=YOUR_PRIMARY_GROUP" in service_template
    assert "User=root" not in service_template

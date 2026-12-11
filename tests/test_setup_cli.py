"""CLI-Assistent (Repo-Root ``setup.py``): ``Caddyfile`` mit IP-Site-Adressen.

Der Assistent schreibt ``caddy/Caddyfile``. Damit auch der Zugriff ueber die
IP-Adresse funktioniert, muss jede im Dialog angegebene IP eine eigene
Site-Adresse bekommen: Browser senden bei IP-Literalen kein SNI (RFC 6066),
sonst bricht Caddy den TLS-Handshake ohne Zertifikat ab („keine Antwort").
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load_setup_module() -> ModuleType:
    """``setup.py`` aus dem Repo-Root laden (nicht das ``setup`` von setuptools)."""
    spec = importlib.util.spec_from_file_location("smemo_setup_cli", ROOT / "setup.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_tls_site_addresses_include_hostname_loopback_and_ip() -> None:
    setup = load_setup_module()
    addresses = setup.tls_site_addresses("smemo.lan", ["192.168.1.20", ""])

    assert addresses.split(", ") == [
        "https://{$SMEMO_PUBLIC_HOST:smemo.lan}:443",
        "https://localhost:443",
        "https://127.0.0.1:443",
        "https://192.168.1.20:443",
    ]


def test_tls_site_addresses_dedupe_and_bracket_ipv6() -> None:
    setup = load_setup_module()
    addresses = setup.tls_site_addresses(
        "smemo.lan", ["192.168.1.20", "192.168.1.20", " fd00::5 ", ""]
    )

    assert addresses.count("https://192.168.1.20:443") == 1
    assert "https://[fd00::5]:443" in addresses


def test_tls_site_addresses_without_ip_keeps_default_three() -> None:
    setup = load_setup_module()

    assert setup.tls_site_addresses("smemo.lan", []) == (
        "https://{$SMEMO_PUBLIC_HOST:smemo.lan}:443, "
        "https://localhost:443, https://127.0.0.1:443"
    )


def test_write_caddyfile_classic_serves_host_and_ip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = load_setup_module()
    monkeypatch.setattr(setup, "CADDY", tmp_path / "caddy")

    setup.write_caddyfile_classic("smemo.lan", ["192.168.1.20"])

    content = (tmp_path / "caddy" / "Caddyfile").read_text(encoding="utf-8")
    assert "https://{$SMEMO_PUBLIC_HOST:smemo.lan}:443" in content
    assert "https://192.168.1.20:443" in content
    assert "tls /certs/server.crt /certs/server.key" in content
    assert "reverse_proxy api:8080" in content
    assert content.startswith("{\n\tauto_https disable_redirects\n\tadmin off\n}\n\n")

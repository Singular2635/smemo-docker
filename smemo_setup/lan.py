"""LAN/TLS-Auswahl: Hostname, IP-Adressen und ``.env``-Werte.

Portiert aus ``launcher/wizard.py`` – nur die Teile, die das Headless-Setup in
die ``.env`` schreibt. Zertifikatserzeugung und Launcher-Aktionen bleiben im
Projekt (dort laufen sie im Backend-Environment).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

HOST_RE = re.compile(r"^(?!-)[a-zA-Z0-9.-]{1,253}(?<!-)$")
DEFAULT_LAN_HOST = "smemo.lan"
DEFAULT_TLS_PORT = 8443
DEFAULT_PFX_PASSWORD = "smemo"
HSTS_ONE_YEAR = 31_536_000


@dataclass(frozen=True, slots=True)
class LanSettings:
    """Netzwerk-Auswahl des Setups."""

    enabled: bool = False
    hostname: str = DEFAULT_LAN_HOST
    ip_addresses: tuple[str, ...] = ()
    tls_port: int = DEFAULT_TLS_PORT
    pfx_password: str = DEFAULT_PFX_PASSWORD
    disable_break_glass: bool = True

    @property
    def bind_address(self) -> str:
        return "0.0.0.0" if self.enabled else "127.0.0.1"

    @property
    def public_origin(self) -> str:
        if not self.enabled:
            return ""
        return f"https://{self.hostname}:{self.tls_port}"

    def allowed_hosts(self) -> str:
        hosts = [self.hostname, *[item for item in self.ip_addresses if item]]
        return ",".join(dict.fromkeys(hosts))


def normalize_hostname(value: str) -> str:
    """Akzeptiert ``smemo.lan``, ``https://smemo.lan:8443`` oder Leerzeichen."""
    text = (value or "").strip().lower()
    if "://" in text:
        text = text.split("://", 1)[1]
    text = text.split("/", 1)[0]
    text = text.split(":", 1)[0]
    return text.strip(".")


def validate_hostname(value: str) -> str:
    host = normalize_hostname(value)
    if not host:
        raise ValueError("Bitte einen Hostnamen angeben, z. B. smemo.lan")
    if not HOST_RE.match(host):
        raise ValueError("Ungültiger Hostname (nur Buchstaben, Ziffern, '.' und '-').")
    return host


def parse_ip_list(value: str) -> tuple[str, ...]:
    """Kommagetrennte IP-Adressen (leere Einträge werden verworfen)."""
    items = [item.strip() for item in (value or "").replace(";", ",").split(",")]
    return tuple(item for item in items if item)


def build_env_values(lan: LanSettings) -> dict[str, str]:
    """Die ``.env``-Werte, die das Setup setzt (keine Geheimnisse)."""
    values = {
        "SMEMO_LAN_BIND": lan.bind_address,
        "SMEMO_TLS_PORT": str(lan.tls_port),
        "SMEMO_PUBLIC_HOST": lan.hostname if lan.enabled else "",
        "SMEMO_PUBLIC_ORIGIN": lan.public_origin,
        "SMEMO_ALLOWED_HOSTS": lan.allowed_hosts() if lan.enabled else "",
        "SMEMO_COOKIE_SECURE": "always" if lan.enabled else "auto",
        "SMEMO_HSTS_SECONDS": str(HSTS_ONE_YEAR if lan.enabled else 0),
        "SMEMO_ALLOW_INSECURE": "false",
        "SMEMO_GATE_MODE": "explain",
    }
    if lan.disable_break_glass:
        values["SMEMO_BREAK_GLASS"] = "false"
    return values


__all__ = [
    "DEFAULT_LAN_HOST",
    "DEFAULT_PFX_PASSWORD",
    "DEFAULT_TLS_PORT",
    "HSTS_ONE_YEAR",
    "HOST_RE",
    "LanSettings",
    "build_env_values",
    "normalize_hostname",
    "parse_ip_list",
    "validate_hostname",
]

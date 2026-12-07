"""``.env``-Datei lesen und schreiben (Headless-Setup).

Portiert aus ``launcher/config.py`` des Smemo-Projekts – nur die Teile, die das
Headless-Setup braucht. Dadurch gibt es keine Launcher-/GUI-Abhängigkeit und
keine doppelte Pflege von Projektcode.
"""

from __future__ import annotations

import re
import secrets
from pathlib import Path
from typing import Mapping

_LINE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")
_TOKEN_ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def read_env(path: Path) -> dict[str, str]:
    """``KEY=WERT``-Datei lesen (Kommentare und Leerzeilen ignorieren)."""
    target = Path(path)
    settings: dict[str, str] = {}
    if not target.is_file():
        return settings
    for line in target.read_text(encoding="utf-8", errors="ignore").splitlines():
        match = _LINE.match(line)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        settings[key] = value
    return settings


def write_env(values: Mapping[str, str], path: Path) -> Path:
    """Einfache ``.env`` schreiben (Reihenfolge bleibt stabil)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{key}={value}" for key, value in values.items()]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def generate_token(length: int = 48) -> str:
    """Zufälliger Zugangs-Token (mindestens 16 Zeichen)."""
    return "".join(secrets.choice(_TOKEN_ALPHABET) for _ in range(max(16, length)))


__all__ = ["generate_token", "read_env", "write_env"]

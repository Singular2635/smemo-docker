"""Datenbank-Auswahl für das Headless-Setup (``SMEMO_DB_*``).

Portiert aus ``launcher/database.py``: nur Auswahl, Normalisierung und die
``.env``-Werte. Verbindungsaufbau und Treiberprüfung gehören zum
Desktop-/Launcher-Betrieb und werden im Container-Setup nicht gebraucht.
"""

from __future__ import annotations

from dataclasses import dataclass

ENGINES = ("sqlite", "postgresql", "mariadb", "mssql")
SERVER_ENGINES = ("postgresql", "mariadb", "mssql")
ENGINE_LABELS = {
    "sqlite": "SQLite (Standard, eine Datei – aktiv)",
    "postgresql": "PostgreSQL (Server – vorbereitet)",
    "mariadb": "MariaDB/MySQL (Server – vorbereitet)",
    "mssql": "Microsoft SQL Server (Server – vorbereitet)",
}
DEFAULT_PORTS = {"postgresql": 5432, "mariadb": 3306, "mssql": 1433}
_ALIASES = {
    "sqlite": "sqlite",
    "sqlite3": "sqlite",
    "postgres": "postgresql",
    "postgresql": "postgresql",
    "psql": "postgresql",
    "pg": "postgresql",
    "mysql": "mariadb",
    "mariadb": "mariadb",
    "mssql": "mssql",
    "sqlserver": "mssql",
    "sql-server": "mssql",
}


@dataclass(frozen=True, slots=True)
class DatabaseSettings:
    """Auswahl und Zugangsdaten einer Datenbank."""

    engine: str = "sqlite"
    host: str = ""
    port: int = 0
    name: str = ""
    user: str = ""
    password: str = ""

    @property
    def is_sqlite(self) -> bool:
        try:
            return normalize_engine(self.engine) == "sqlite"
        except ValueError:
            return False

    @property
    def label(self) -> str:
        try:
            return ENGINE_LABELS.get(normalize_engine(self.engine), self.engine)
        except ValueError:
            return self.engine

    @property
    def effective_port(self) -> int:
        if self.port:
            return self.port
        try:
            return DEFAULT_PORTS.get(normalize_engine(self.engine), 0)
        except ValueError:
            return 0


def normalize_engine(value: str) -> str:
    """Engine-Namen vereinheitlichen (``postgres`` → ``postgresql`` …)."""
    key = (value or "").strip().lower()
    if key not in _ALIASES:
        allowed = ", ".join(ENGINES)
        raise ValueError(f"Unbekannte Datenbank '{value}'. Erlaubt: {allowed}")
    return _ALIASES[key]


def default_port(engine: str) -> int:
    return DEFAULT_PORTS.get(normalize_engine(engine), 0)


def env_values(settings: DatabaseSettings) -> dict[str, str]:
    """``.env``-Werte für die gewählte Datenbank (Passwort nur hier!)."""
    engine = normalize_engine(settings.engine)
    values = {"SMEMO_DB_ENGINE": engine}
    if engine == "sqlite":
        values.update(
            {
                "SMEMO_DB_HOST": "",
                "SMEMO_DB_PORT": "",
                "SMEMO_DB_NAME": "",
                "SMEMO_DB_USER": "",
                "SMEMO_DB_PASSWORD": "",
            }
        )
        return values
    values.update(
        {
            "SMEMO_DB_HOST": settings.host.strip(),
            "SMEMO_DB_PORT": str(settings.effective_port),
            "SMEMO_DB_NAME": settings.name.strip(),
            "SMEMO_DB_USER": settings.user.strip(),
            "SMEMO_DB_PASSWORD": settings.password,
        }
    )
    return values


__all__ = [
    "DEFAULT_PORTS",
    "ENGINE_LABELS",
    "ENGINES",
    "SERVER_ENGINES",
    "DatabaseSettings",
    "default_port",
    "env_values",
    "normalize_engine",
]

"""Interaktiver Konsolen-Dialog des Headless-Setups (ohne Tk).

Portiert aus ``launcher/headless.py``. ``Enter`` übernimmt jeweils den Wert in
eckigen Klammern; ungültige Eingaben werden so lange wiederholt, bis sie passen.
"""

from __future__ import annotations

from typing import Callable

from .db import ENGINES, ENGINE_LABELS, DatabaseSettings, default_port, normalize_engine
from .lan import (
    DEFAULT_LAN_HOST,
    DEFAULT_TLS_PORT,
    LanSettings,
    parse_ip_list,
    validate_hostname,
)
from .settings import (
    DEFAULT_LLM,
    MIN_PASSWORD_LENGTH,
    WHISPER_MODELS,
    HeadlessSettings,
    parse_port,
    parse_whisper_model,
)


def _ask_valid(
    ask: Callable[[str], str],
    out: Callable[[str], None],
    label: str,
    current: str,
    parse: Callable[[str], object],
) -> object:
    """Frage stellen, bis die Antwort gültig ist (Enter = aktueller Wert)."""
    while True:
        raw = (ask(f"{label} [{current}]: ") or "").strip() or current
        try:
            return parse(raw)
        except ValueError as exc:
            out(f"  {exc}")


def _bad_mode() -> None:
    raise ValueError("Bitte 1 (nur lokal) oder 2 (LAN mit TLS) eingeben")


def _bad_yes_no() -> None:
    raise ValueError("Bitte j oder n eingeben")


def _ask_mode(ask: Callable[[str], str], out: Callable[[str], None], default: str) -> str:
    return str(
        _ask_valid(
            ask,
            out,
            "Betriebsart (1 = nur dieser Rechner, 2 = LAN mit TLS)",
            default,
            lambda value: value if value.strip()[:1] in {"1", "2"} else _bad_mode(),
        )
    )


def _ask_lan(
    ask: Callable[[str], str], out: Callable[[str], None], current: LanSettings
) -> LanSettings:
    """LAN-Angaben abfragen (nur wenn Betriebsart 2 gewählt wurde)."""
    hostname = str(
        _ask_valid(
            ask,
            out,
            "Hostname im LAN",
            current.hostname or DEFAULT_LAN_HOST,
            validate_hostname,
        )
    )
    ip_addresses = parse_ip_list(
        str(
            _ask_valid(
                ask,
                out,
                "Weitere IP-Adressen (kommagetrennt, leer = keine)",
                ",".join(current.ip_addresses),
                lambda value: value,
            )
        )
    )
    tls_port = int(
        _ask_valid(
            ask,
            out,
            "TLS-Port",
            str(current.tls_port or DEFAULT_TLS_PORT),
            parse_port,
        )
    )
    return LanSettings(
        enabled=True,
        hostname=hostname,
        ip_addresses=ip_addresses,
        tls_port=tls_port,
        pfx_password=current.pfx_password,
        disable_break_glass=current.disable_break_glass,
    )


def _ask_database(
    ask: Callable[[str], str], out: Callable[[str], None], current: DatabaseSettings
) -> DatabaseSettings:
    """Datenbank-Auswahl abfragen (Server-Datenbanken sind nur vorbereitet)."""
    out("")
    for engine in ENGINES:
        out(f"  {engine:<11} {ENGINE_LABELS.get(engine, engine)}")
    engine = str(
        _ask_valid(
            ask,
            out,
            "Datenbank",
            normalize_engine(current.engine),
            lambda value: normalize_engine(value),
        )
    )
    if engine == "sqlite":
        return DatabaseSettings(engine="sqlite")
    out("Hinweis: Server-Datenbanken sind vorbereitet; aktiv bleibt SQLite.")
    return DatabaseSettings(
        engine=engine,
        host=str(_ask_valid(ask, out, "  Host", current.host or "localhost", lambda v: v)),
        port=int(
            _ask_valid(
                ask,
                out,
                "  Port",
                str(current.port or default_port(engine)),
                parse_port,
            )
        ),
        name=str(_ask_valid(ask, out, "  Datenbankname", current.name, lambda v: v)),
        user=str(_ask_valid(ask, out, "  Benutzer", current.user, lambda v: v)),
        password=(ask("  Passwort (wird im Klartext angezeigt): ") or "").strip()
        or current.password,
    )


def prompt_settings(
    *,
    ask: Callable[[str], str] = input,
    out: Callable[[str], None] = print,
    base: HeadlessSettings | None = None,
) -> HeadlessSettings:
    """Werte interaktiv auf der Konsole abfragen (Enter übernimmt den Vorschlag)."""
    defaults = base or HeadlessSettings()

    out("")
    out("Smemo einrichten (headless)")
    out("Enter übernimmt jeweils den Wert in eckigen Klammern.")

    port = int(_ask_valid(ask, out, "Port der Oberfläche", str(defaults.port), parse_port))

    mode = _ask_mode(ask, out, "2" if defaults.lan.enabled else "1")
    lan = (
        _ask_lan(ask, out, defaults.lan)
        if mode.startswith("2")
        else LanSettings(enabled=False)
    )

    whisper_model = str(
        _ask_valid(
            ask,
            out,
            f"Whisper-Modell ({', '.join(WHISPER_MODELS)})",
            defaults.whisper_model,
            parse_whisper_model,
        )
    )

    llm_answer = str(
        _ask_valid(
            ask,
            out,
            f"Lokale KI-Auswertung laden ({defaults.llm_model or DEFAULT_LLM}, mehrere GB)? (j/n)",
            "j" if defaults.llm_enabled else "n",
            lambda value: value if value.strip().lower()[:1] in {"j", "n"} else _bad_yes_no(),
        )
    )
    llm_model = defaults.llm_model or DEFAULT_LLM
    if llm_answer.strip().lower().startswith("n"):
        llm_model = ""

    database = _ask_database(ask, out, defaults.database)

    admin_password = (
        ask(
            "Startpasswort für 'admin' (leer = automatisch, empfohlen mind. "
            f"{MIN_PASSWORD_LENGTH} Zeichen): "
        )
        or ""
    ).strip() or defaults.admin_password

    return HeadlessSettings(
        port=port,
        whisper_model=whisper_model,
        llm_model=llm_model,
        database=database,
        lan=lan,
        admin_password=admin_password,
    )


__all__ = ["prompt_settings"]

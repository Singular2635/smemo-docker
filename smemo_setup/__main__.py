"""Headless-Einrichtung: Konfiguration ohne Fenster in die ``.env`` schreiben.

Gedacht für Container-Installationen (der Installer-Container ruft dieses Modul
nach dem Klonen des Projekts auf) und für Server ohne Desktop. Es gibt **kein
Tk** – entweder werden Fragen auf der Konsole gestellt, Werte aus ``setup.json``
gelesen oder alles über Parameter gesetzt (unbeaufsichtigt).

Ablauf::

    python -m smemo_setup                                 # interaktiv
    python -m smemo_setup --yes                           # Vorgaben, keine Fragen
    python -m smemo_setup --config setup.json             # Datei + Rückfragen
    python -m smemo_setup --yes --port 8080 --whisper small \\
        --llm-model llama3.1:8b --db sqlite               # unbeaufsichtigt

Das Modul schreibt ausschließlich ``<root>/.env`` (Token zufällig, Rechte 0600)
und ändert keine Daten. Starten danach::

    docker compose up -d --build

Beispiel für ``setup.json``::

    python -m smemo_setup --print-example > setup.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .prompt import prompt_settings
from .settings import (
    ENGINES,
    HeadlessSettings,
    apply,
    example_setup,
    parse_llm_model,
    settings_from_mapping,
    summary,
    token_from_env,
)

COMPOSE_FILE = "docker-compose.yml"
BACKEND_DIR = "backend"
DOCKERFILE = "Dockerfile"


def project_root() -> Path:
    """Projektordner des Setups (``SMEMO_ROOT`` oder aktuelles Verzeichnis)."""
    env_root = os.environ.get("SMEMO_ROOT", "").strip()
    if env_root:
        return Path(env_root).expanduser().resolve()
    return Path.cwd().resolve()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="smemo_setup",
        description="Smemo ohne Fenster einrichten: Werte in die .env schreiben.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Beispiele:\n"
            "  python -m smemo_setup                          # Fragen auf der Konsole\n"
            "  python -m smemo_setup --yes                    # alles mit Vorgaben\n"
            "  python -m smemo_setup --config setup.json\n"
            "  python -m smemo_setup --print-example > setup.json\n"
        ),
    )
    parser.add_argument("--root", default=None, help="Projektordner (Standard: aktuelles Verzeichnis)")
    parser.add_argument("--config", default=None, help="setup.json mit Werten lesen")
    parser.add_argument(
        "--yes",
        action="store_true",
        help="keine Fragen stellen (Vorgaben/Config/Parameter übernehmen)",
    )
    parser.add_argument("--port", type=int, default=None, help="Port der Oberfläche (Host)")
    parser.add_argument("--whisper", default=None, help="Whisper-Modell (tiny…large-v3)")
    parser.add_argument(
        "--llm-model",
        default=None,
        help="Ollama-Modell für die KI-Auswertung (leer/'none' = aus)",
    )
    parser.add_argument(
        "--with-llm",
        action="store_true",
        help="lokale KI-Auswertung einschalten (Standard-Modus)",
    )
    parser.add_argument(
        "--without-llm",
        action="store_true",
        help="lokale KI-Auswertung abschalten (Mock-Auswertung)",
    )
    parser.add_argument("--db", default=None, help=f"Datenbank: {', '.join(ENGINES)}")
    parser.add_argument("--db-host", default=None, help="Host der Server-Datenbank")
    parser.add_argument("--db-port", type=int, default=None, help="Port der Server-Datenbank")
    parser.add_argument("--db-name", default=None, help="Name der Datenbank")
    parser.add_argument("--db-user", default=None, help="Benutzer der Datenbank")
    parser.add_argument("--db-password", default=None, help="Passwort der Datenbank")
    parser.add_argument(
        "--lan", action="store_true", help="LAN-Betrieb mit TLS (Caddy) einschalten"
    )
    parser.add_argument("--local", action="store_true", help="nur 127.0.0.1 (Standard)")
    parser.add_argument("--hostname", default=None, help="Hostname im LAN (z. B. smemo.lan)")
    parser.add_argument(
        "--ip",
        action="append",
        default=None,
        help="zusätzliche IP-Adresse für das Zertifikat (mehrfach möglich)",
    )
    parser.add_argument("--tls-port", type=int, default=None, help="TLS-Port (Standard 8443)")
    parser.add_argument(
        "--admin-password", default=None, help="Startpasswort des Kontos 'admin'"
    )
    parser.add_argument(
        "--auto-admin-password",
        action="store_true",
        help="kein Startpasswort setzen (Backend erzeugt eins und legt es ab)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="nur zeigen, was geschrieben würde"
    )
    parser.add_argument("--json", action="store_true", help="Ergebnis als JSON ausgeben")
    parser.add_argument("--check", action="store_true", help="nur Projektdateien prüfen")
    parser.add_argument(
        "--print-example",
        action="store_true",
        help="Beispiel-setup.json ausgeben und beenden",
    )
    return parser


def payload_from_args(payload: dict[str, object], args: argparse.Namespace) -> dict[str, object]:
    """CLI-Parameter über die Config legen (nur gesetzte Werte)."""
    data = dict(payload)
    if args.port is not None:
        data["port"] = args.port
    if args.whisper is not None:
        data["whisper_model"] = args.whisper
    if args.with_llm and args.without_llm:
        raise ValueError("--with-llm und --without-llm schließen sich aus")
    if args.with_llm:
        data["llm_model"] = data.get("llm_model") or "llama3.1:8b"
    if args.without_llm:
        data["llm_model"] = parse_llm_model("")
    if args.llm_model is not None:
        data["llm_model"] = args.llm_model

    database: dict[str, object] = {}
    if isinstance(data.get("database"), dict):
        database = dict(data["database"])
    elif isinstance(data.get("db"), str):
        database = {"engine": data["db"]}
    if args.db is not None:
        database["engine"] = args.db
    for key, value in (
        ("host", args.db_host),
        ("port", args.db_port),
        ("name", args.db_name),
        ("user", args.db_user),
        ("password", args.db_password),
    ):
        if value is not None:
            database[key] = value
    if database:
        data["database"] = database
        data.pop("db", None)

    if args.lan and args.local:
        raise ValueError("--lan und --local schließen sich aus")
    lan: dict[str, object] = {}
    if isinstance(data.get("lan"), dict):
        lan = dict(data["lan"])
    elif isinstance(data.get("lan"), bool):
        lan = {"enabled": data["lan"]}
    if args.lan:
        lan["enabled"] = True
    if args.local:
        lan["enabled"] = False
    if args.hostname is not None:
        lan["hostname"] = args.hostname
    if args.ip:
        lan["ip_addresses"] = [item for chunk in args.ip for item in chunk.split(",") if item]
    if args.tls_port is not None:
        lan["tls_port"] = args.tls_port
    if lan:
        data["lan"] = lan

    if args.auto_admin_password:
        data["admin_password"] = ""
    if args.admin_password is not None:
        data["admin_password"] = args.admin_password
    return data


def check_project(root: Path, out=print) -> bool:
    """Compose-Datei und eine Build-Quelle (Dockerfile oder geklontes backend/)."""
    base = Path(root)
    ok = True
    compose = base / COMPOSE_FILE
    if compose.exists():
        out(f"[ok] {COMPOSE_FILE}")
    else:
        out(f"[xx] {COMPOSE_FILE} fehlt")
        ok = False
    dockerfile = base / DOCKERFILE
    backend = base / BACKEND_DIR
    if dockerfile.exists():
        out(f"[ok] {DOCKERFILE}")
    elif (backend / "Dockerfile").exists() and (backend / "requirements.txt").exists():
        out(f"[ok] {BACKEND_DIR}/ (geklontes Projekt)")
    else:
        out(f"[xx] {DOCKERFILE} bzw. {BACKEND_DIR}/Dockerfile fehlt")
        ok = False
    return ok


def load_config(path: Path) -> dict[str, object]:
    """``setup.json`` lesen (UTF-8 mit/ohne BOM)."""
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path}: erwartet wird ein JSON-Objekt")
    return payload


def result_payload(settings: HeadlessSettings, env_path: Path) -> dict[str, object]:
    """Maschinenlesbares Ergebnis (für Skripte wie ``install/entrypoint.sh``)."""
    return {
        "env_file": str(env_path),
        "url": settings.base_url,
        "port": settings.port,
        "token": token_from_env(env_path.parent),
        "admin_user": "admin",
        "admin_password_set": bool(settings.admin_password),
        "whisper_model": settings.whisper_model,
        "llm_model": settings.llm_model,
        "database": settings.database.engine,
        "lan": {
            "enabled": settings.lan.enabled,
            "hostname": settings.lan.hostname,
            "tls_port": settings.lan.tls_port,
            "public_origin": settings.lan.public_origin,
        },
    }


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.print_example:
        print(json.dumps(example_setup(), indent=2, ensure_ascii=False))
        return 0

    root = Path(args.root).expanduser().resolve() if args.root else project_root()
    if not check_project(root):
        return 1
    if args.check:
        print(f"[ok] Projektordner: {root}")
        return 0

    try:
        payload: dict[str, object] = {}
        if args.config:
            payload = load_config(Path(args.config).expanduser())
        settings = settings_from_mapping(payload_from_args(payload, args))

        interactive = (
            not args.yes and not args.dry_run and sys.stdin is not None and sys.stdin.isatty()
        )
        if interactive:
            settings = prompt_settings(base=settings)
        elif not args.yes:
            print(
                "[ii] Keine Konsole erkannt - es gelten Vorgaben, config und Parameter "
                "(interaktiv: docker run -it ...)."
            )

        env_path = apply(settings, root, dry_run=args.dry_run)
    except ValueError as exc:
        print(f"[xx] {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"[xx] Schreiben nicht möglich: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result_payload(settings, env_path), indent=2, ensure_ascii=False))
        return 0

    if args.dry_run:
        print("[ii] Probelauf - es wurde nichts geschrieben. Geplante Werte:")
    else:
        print(f"[ok] Konfiguration geschrieben: {env_path}")
    for line in summary(settings, root):
        print(f"     {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())



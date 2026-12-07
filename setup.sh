#!/usr/bin/env bash
# Smemo-Installer für Linux/macOS: baut das Installer-Image und startet es.
# Auf dem Zielrechner wird nur Docker (mit Compose-Plugin) benötigt.
#
#   ./setup.sh                          # interaktiv, baut aus dem lokalen Repo
#   ./setup.sh -e SMEMO_YES=1           # ohne Fragen
#   ./setup.sh -e SMEMO_PORT=8082 -e SMEMO_LAN=1 -e SMEMO_HOSTNAME=smemo.lan
#   SMEMO_UPDATE=1 ./setup.sh           # bestehende Installation aktualisieren
#
# Zusätzliche Argumente werden an ``docker run`` durchgereicht (z. B. ``-e``).
# Ohne lokale Kopie: SMEMO_INSTALLER_REPO=https://github.com/Singular2635/smemo-docker.git ./setup.sh

set -euo pipefail

REPO_URL="${SMEMO_INSTALLER_REPO:-}"
REF="${SMEMO_INSTALLER_REF:-main}"
IMAGE="${SMEMO_INSTALLER_IMAGE:-smemo/installer:local}"
VOLUME="${SMEMO_INSTALL_VOLUME:-smemo-install}"

say() { printf '%s\n' "$*"; }
die() { printf '[xx] %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || die "Docker fehlt – bitte Docker Engine/Desktop installieren."
docker info >/dev/null 2>&1 || die "Der Docker-Daemon läuft nicht (Dienst starten)."

if [ -n "$REPO_URL" ]; then
  say "Baue Installer-Image: $IMAGE"
  say "  Quelle: $REPO_URL#$REF"
  docker build -f Dockerfile.installer -t "$IMAGE" "$REPO_URL#$REF" \
    || die "Build des Installer-Images fehlgeschlagen (Internet/Proxy prüfen)."
else
  cd "$(dirname "$0")"
  say "Baue Installer-Image: $IMAGE (lokales Repo)"
  docker build -f Dockerfile.installer -t "$IMAGE" . \
    || die "Build des Installer-Images fehlgeschlagen (Internet/Proxy prüfen)."
fi

say "Starte Installer (Abbruch mit Strg+C)"
say ""
exec docker run --rm -it \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$VOLUME:/install" \
  -e SMEMO_UPDATE="${SMEMO_UPDATE:-0}" \
  "$@" \
  "$IMAGE"

"""Headless-Setup für Smemo (Container-Installation ohne Launcher).

Eigenständiges Paket für das Docker-Repo: schreibt die ``.env`` aus
Konsolen-Dialog, ``setup.json`` oder CLI-Parametern – ohne Tk und ohne
Abhängigkeit vom Launcher des Projekts.

Aufruf::

    python -m smemo_setup --help
    python -m smemo_setup --root /install/smemo --yes --port 8080
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "1.0.0"

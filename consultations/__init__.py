"""Module consultations — squelette ; métier après validation docs/besoin-consultations.md."""

from __future__ import annotations

from flask import Flask


def register_consultations(app: Flask) -> None:
    """Enregistre les routes du module (aucun métier tant que la spec n'est pas tranchée)."""
    from consultations import routes

    routes.register(app)

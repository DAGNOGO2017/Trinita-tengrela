"""Petit serveur relais : reçoit le SQLite et expose la consultation lecture seule."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import Flask, jsonify, request

from pharmacie.app import create_app


def create_relay_app(
    *,
    store_dir: Path | str | None = None,
    token: str | None = None,
    secret_key: str | None = None,
) -> Flask:
    """
    Application combinée :
    - POST /relais/upload (Bearer token) → enregistre latest.sqlite
    - reste = même UI pharmacie en lecture seule sur cette copie
    """
    root = Path(store_dir or os.environ.get("TRINITA_RELAY_STORE", "data/relay"))
    root.mkdir(parents=True, exist_ok=True)
    latest = root / "latest.sqlite"
    expected = (token or os.environ.get("TRINITA_RELAY_TOKEN") or "").strip()
    if not expected:
        raise ValueError("TRINITA_RELAY_TOKEN requis pour le serveur relais")

    # Base minimale pour démarrer si aucune copie n'est encore arrivée
    if not latest.is_file():
        from pharmacie.auth import ensure_bootstrap_admin
        from pharmacie.db import connect, init_schema

        conn = connect(latest)
        init_schema(conn)
        ensure_bootstrap_admin(conn)
        conn.close()

    app = create_app(
        db_path=latest,
        backup_dir=root / "backups",
        seed_dev=False,
        readonly=True,
        secret_key=secret_key or os.environ.get("TRINITA_SECRET") or secrets.token_hex(32),
    )
    app.config["RELAY_STORE"] = root
    app.config["RELAY_TOKEN"] = expected
    app.config["RELAY_LATEST"] = latest

    @app.post("/relais/upload")
    def relay_upload():
        auth = request.headers.get("Authorization", "")
        if auth != f"Bearer {app.config['RELAY_TOKEN']}":
            return jsonify({"ok": False, "error": "Non autorisé"}), 401
        raw = request.get_data(cache=False)
        if not raw:
            return jsonify({"ok": False, "error": "Fichier vide"}), 400
        dest: Path = app.config["RELAY_LATEST"]
        tmp = dest.with_suffix(".sqlite.tmp")
        tmp.write_bytes(raw)
        tmp.replace(dest)
        return "", 204

    return app

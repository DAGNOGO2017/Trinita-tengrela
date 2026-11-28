"""Lance l'hôte pharmacie (développement ou Waitress)."""

from __future__ import annotations

import argparse
import os

from waitress import serve

from pharmacie.app import create_app
from pharmacie.envfile import load_dotenv
from pharmacie.paths import install_root


def _default_port() -> int:
    raw = os.environ.get("TRINITA_PORT") or os.environ.get("PORT") or "8080"
    try:
        return int(raw)
    except ValueError:
        return 8080


def main() -> None:
    load_dotenv(install_root() / ".env")
    parser = argparse.ArgumentParser(description="Hôte pharmacie Trinita")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=_default_port())
    parser.add_argument(
        "--dev",
        action="store_true",
        help="Serveur Flask de développement (rechargement)",
    )
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Charger le catalogue de test (~100 produits). Jamais le défaut en production.",
    )
    args = parser.parse_args()
    seed = args.seed or os.environ.get("TRINITA_SEED_DEV", "0") == "1"
    app = create_app(seed_dev=seed)
    if args.dev:
        app.run(host=args.host, port=args.port, debug=True)
    else:
        mode = "seed ON" if seed else "seed OFF (prod)"
        print(f"Pharmacie Trinita — http://127.0.0.1:{args.port} [{mode}]")
        serve(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()

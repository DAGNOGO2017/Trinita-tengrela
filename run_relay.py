"""Lance le relais distant (réception SQLite + consultation lecture seule)."""

from __future__ import annotations

import argparse
import os

from waitress import serve

from pharmacie.relay_server import create_relay_app


def main() -> None:
    parser = argparse.ArgumentParser(description="Relais Trinita (copie distante)")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8081")))
    parser.add_argument(
        "--store",
        default=os.environ.get("TRINITA_RELAY_STORE", "data/relay"),
        help="Dossier de stockage de la dernière copie SQLite",
    )
    args = parser.parse_args()
    if not (os.environ.get("TRINITA_RELAY_TOKEN") or "").strip():
        raise SystemExit(
            "Définir TRINITA_RELAY_TOKEN (secret partagé avec l’hôte clinique)."
        )
    app = create_relay_app(store_dir=args.store)
    print(f"Relais Trinita — http://127.0.0.1:{args.port} [lecture seule]")
    serve(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()

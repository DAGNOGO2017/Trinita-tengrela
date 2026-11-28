"""Le relais en échec ne bloque jamais une vente."""

import os
from pathlib import Path

from pharmacie.app import create_app
from pharmacie.catalog import list_products
from pharmacie.db import connect


def test_vente_ok_meme_si_relais_configure_en_echec(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("TRINITA_RELAY_URL", "http://127.0.0.1:1/relais/upload")
    monkeypatch.setenv("TRINITA_RELAY_TOKEN", "bad")
    app = create_app(
        db_path=tmp_path / "nb.sqlite",
        seed_dev=True,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    client.post("/caisse", data={"action": "ouvrir", "opening_float_fcfa": "0"})

    conn = connect(app.config["DB_PATH"])
    product = next(
        p
        for p in list_products(conn, active_only=True)
        if p["stock_sellable"] > 0 and p["sale_price_fcfa"] > 0
    )
    conn.close()

    vente = client.post(
        "/vente/valider",
        json={
            "lines": [{"product_id": product["id"], "quantity": 1}],
            "especes": product["sale_price_fcfa"],
            "orange_money": 0,
            "mtn_momo": 0,
            "moov_money": 0,
            "wave": 0,
        },
    )
    assert vente.status_code == 200
    assert vente.get_json()["ok"] is True

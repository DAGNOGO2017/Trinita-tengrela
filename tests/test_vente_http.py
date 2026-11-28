"""Parcours HTTP vente + caisse."""

from pharmacie.app import create_app
from pharmacie.catalog import list_products
from pharmacie.db import connect


def test_parcours_vente_http(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "vh.sqlite",
        seed_dev=True,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})

    resp = client.get("/vente")
    assert resp.status_code == 200
    assert "journée de caisse fermée".encode("utf-8") in resp.data

    resp = client.post(
        "/caisse",
        data={"action": "ouvrir", "opening_float_fcfa": "25000"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "ouverte".encode("utf-8") in resp.data

    conn = connect(app.config["DB_PATH"])
    pid = next(
        p["id"]
        for p in list_products(conn, active_only=True)
        if p["stock_sellable"] > 0 and p["sale_price_fcfa"] > 0
    )
    price = next(p["sale_price_fcfa"] for p in list_products(conn) if p["id"] == pid)
    conn.close()

    prev = client.post(
        "/api/vente/preview",
        json={"lines": [{"product_id": pid, "quantity": 1}]},
    )
    assert prev.status_code == 200
    assert prev.get_json()["ok"] is True

    vente = client.post(
        "/vente/valider",
        json={
            "lines": [{"product_id": pid, "quantity": 1}],
            "especes": price,
            "orange_money": 0,
            "mtn_momo": 0,
            "moov_money": 0,
            "wave": 0,
            "client_name": "Test",
        },
    )
    data = vente.get_json()
    assert data["ok"] is True
    sale_id = data["sale_id"]

    recu = client.get(f"/vente/{sale_id}/recu")
    assert recu.status_code == 200
    assert b"Clinique Trinita" in recu.data
    assert b"Test" in recu.data
    assert b"exp." in recu.data  # lot / p\xc3\xa9remption sur le re\xc3\xa7u

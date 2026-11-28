"""Routes réceptions / fournisseurs."""

from pharmacie.app import create_app
from pharmacie.auth import create_user, ensure_bootstrap_admin
from pharmacie.db import connect, init_schema


def test_parcours_reception_multi_lots_http(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "rh.sqlite",
        seed_dev=True,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})

    resp = client.get("/fournisseurs")
    assert resp.status_code == 200
    assert b"COPHARMED" in resp.data or b"UBIPHARM" in resp.data

    resp = client.get("/receptions")
    assert resp.status_code == 200
    assert "Nouvelle réception".encode("utf-8") in resp.data

    from pharmacie.catalog import list_products
    from pharmacie.receptions import list_suppliers

    conn = connect(app.config["DB_PATH"])
    products = list_products(conn, active_only=True)
    pid_a = products[0]["id"]
    pid_b = products[1]["id"] if len(products) > 1 else products[0]["id"]
    sid = list_suppliers(conn)[0]["id"]
    conn.close()

    resp = client.post(
        "/receptions/nouvelle",
        data={
            "supplier_id": str(sid),
            "product_id": [str(pid_a), str(pid_b)],
            "lot_number": ["HTTP-LOT-1", "HTTP-LOT-2"],
            "expiry_date": ["2028-12-01", "2029-01-15"],
            "quantity": ["25", "10"],
            "purchase_price_pack_fcfa": ["5000", "2000"],
            "units_per_pack": ["25", "10"],
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"HTTP-LOT-1" in resp.data
    assert b"HTTP-LOT-2" in resp.data


def test_vendeur_refuse_receptions(tmp_path) -> None:
    db = tmp_path / "rv.sqlite"
    app = create_app(db_path=db, seed_dev=False, secret_key="test")
    conn = connect(db)
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    create_user(conn, username="vendeur1", password="v123456", roles=["vendeur"])
    conn.close()
    client = app.test_client()
    client.post("/login", data={"username": "vendeur1", "password": "v123456"})
    resp = client.get("/receptions", follow_redirects=True)
    assert "Réservé au gestionnaire".encode("utf-8") in resp.data

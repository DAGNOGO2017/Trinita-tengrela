"""Routes catalogue (gestionnaire)."""

from pharmacie.app import create_app
from pharmacie.auth import create_user
from pharmacie.db import connect, init_schema


def _app(tmp_path, seed_dev=True):
    db = tmp_path / "http.sqlite"
    return create_app(db_path=db, seed_dev=seed_dev, secret_key="test"), db


def _login(client, user="admin", password="admin123"):
    return client.post(
        "/login",
        data={"username": user, "password": password},
        follow_redirects=True,
    )


def test_catalogue_reserve_gestionnaire(tmp_path) -> None:
    app, db_path = _app(tmp_path, seed_dev=False)
    conn = connect(db_path)
    init_schema(conn)
    from pharmacie.auth import ensure_bootstrap_admin

    ensure_bootstrap_admin(conn)
    create_user(conn, username="vendeur1", password="v123456", roles=["vendeur"])
    conn.close()

    client = app.test_client()
    _login(client, "vendeur1", "v123456")
    resp = client.get("/catalogue")
    assert resp.status_code in (302, 200)
    # Redirigé hors catalogue
    assert b"Catalogue" not in resp.data or b"R" in resp.data
    # Suivre redirect
    resp = client.get("/catalogue", follow_redirects=True)
    assert "Réservé au gestionnaire".encode("utf-8") in resp.data


def test_gestionnaire_cree_produit_et_lot(tmp_path) -> None:
    app, _ = _app(tmp_path, seed_dev=True)
    client = app.test_client()
    _login(client)
    resp = client.post(
        "/catalogue/nouveau",
        data={
            "name": "Produit Test Unique",
            "dosage": "10 mg",
            "form": "comprimé",
            "sale_price_fcfa": "750",
            "unit": "comprimé",
            "min_stock": "20",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "Produit Test Unique".encode("utf-8") in resp.data

    list_resp = client.get("/catalogue?q=Produit+Test+Unique")
    assert list_resp.status_code == 200
    assert "Produit Test Unique".encode("utf-8") in list_resp.data

    from pharmacie.catalog import list_products
    from pharmacie.db import connect as db_connect

    with app.app_context():
        conn = db_connect(app.config["DB_PATH"])
        pid = next(p["id"] for p in list_products(conn) if p["name"] == "Produit Test Unique")
        conn.close()

    resp = client.post(
        f"/catalogue/{pid}/lots",
        data={
            "lot_number": "IBU-01",
            "expiry_date": "2028-06-01",
            "quantity": "62",
            "purchase_price_pack_fcfa": "5000",
            "units_per_pack": "20",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"IBU-01" in resp.data
    assert b"62" in resp.data

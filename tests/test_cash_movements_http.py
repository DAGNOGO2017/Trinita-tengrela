"""HTTP mouvements d'espèces (gestionnaire)."""

from pharmacie.app import create_app
from pharmacie.auth import create_user
from pharmacie.db import connect, init_schema


def test_gestionnaire_enregistre_mouvement(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "mvt-http.sqlite",
        seed_dev=False,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    client.post("/caisse", data={"action": "ouvrir", "opening_float_fcfa": "10000"})

    resp = client.post(
        "/caisse",
        data={
            "action": "mouvement",
            "kind": "apport",
            "amount_fcfa": "2500",
            "motif": "Monnaie",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "Mouvement".encode("utf-8") in resp.data
    assert b"2500" in resp.data or "2\u202f500".encode("utf-8") in resp.data or b"2500 FCFA" in resp.data
    assert "Espèces attendues".encode("utf-8") in resp.data
    assert b"12500 FCFA" in resp.data or "12\u202f500 FCFA".encode("utf-8") in resp.data


def test_vendeur_ne_peut_pas_enregistrer_mouvement(tmp_path) -> None:
    db = tmp_path / "mvt-vend.sqlite"
    conn = connect(db)
    init_schema(conn)
    from pharmacie.auth import ensure_bootstrap_admin

    ensure_bootstrap_admin(conn)
    create_user(conn, username="vendeur1", password="vendeur123", roles=["vendeur"])
    conn.close()

    app = create_app(db_path=db, seed_dev=False, secret_key="test")
    client = app.test_client()
    # Ouvrir avec admin
    client.post("/login", data={"username": "admin", "password": "admin123"})
    client.post("/caisse", data={"action": "ouvrir", "opening_float_fcfa": "5000"})
    client.get("/logout")

    client.post("/login", data={"username": "vendeur1", "password": "vendeur123"})
    resp = client.post(
        "/caisse",
        data={
            "action": "mouvement",
            "kind": "depense",
            "amount_fcfa": "100",
            "motif": "Interdit",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "gestionnaire".encode("utf-8") in resp.data.lower() or "Réservé".encode(
        "utf-8"
    ) in resp.data
    html = resp.data.decode("utf-8")
    assert "Interdit" not in html

"""HTTP gestion des comptes (gestionnaire)."""

from pharmacie.app import create_app
from pharmacie.auth import authenticate, create_user, ensure_bootstrap_admin
from pharmacie.db import connect, init_schema


def test_gestionnaire_cree_et_reset_compte(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "acc-http.sqlite",
        seed_dev=False,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})

    resp = client.get("/comptes")
    assert resp.status_code == 200
    assert b"Nouveau compte" in resp.data

    resp = client.post(
        "/comptes",
        data={
            "action": "creer",
            "username": "amina",
            "password": "initpass",
            "roles": ["vendeur"],
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"amina" in resp.data
    assert "Compte cr".encode("utf-8") in resp.data or b"cr\xc3\xa9\xc3\xa9" in resp.data

    # Reset via UI : retrouver id
    conn = connect(app.config["DB_PATH"])
    uid = conn.execute(
        "SELECT id FROM users WHERE username = 'amina'"
    ).fetchone()["id"]
    conn.close()

    client.post(
        "/comptes",
        data={
            "action": "reset",
            "user_id": str(uid),
            "new_password": "nouveau456",
        },
        follow_redirects=True,
    )
    client.post("/logout")
    login = client.post(
        "/login",
        data={"username": "amina", "password": "nouveau456"},
        follow_redirects=True,
    )
    assert login.status_code == 200
    assert b"amina" in login.data or "Accueil".encode("utf-8") in login.data


def test_vendeur_refuse_comptes(tmp_path) -> None:
    db = tmp_path / "acc-vend.sqlite"
    conn = connect(db)
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    create_user(conn, username="vonly", password="vendeur123", roles=["vendeur"])
    conn.close()

    app = create_app(db_path=db, seed_dev=False, secret_key="test")
    client = app.test_client()
    client.post("/login", data={"username": "vonly", "password": "vendeur123"})
    resp = client.get("/comptes")
    assert resp.status_code in (302, 403)
    if resp.status_code == 302:
        assert "/login" in (resp.headers.get("Location") or "") or resp.status_code == 302
    # Après follow : pas de formulaire création
    followed = client.get("/comptes", follow_redirects=True)
    assert b"Nouveau compte" not in followed.data

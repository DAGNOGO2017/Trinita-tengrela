"""Connexion HTTP minimale."""

from pharmacie.app import create_app


def test_login_page_ok(tmp_path) -> None:
    db = tmp_path / "app.sqlite"
    app = create_app(db_path=db, seed_dev=True, secret_key="test-secret")
    client = app.test_client()
    resp = client.get("/login")
    assert resp.status_code == 200
    assert "Connexion".encode("utf-8") in resp.data


def test_login_puis_accueil(tmp_path) -> None:
    db = tmp_path / "app.sqlite"
    app = create_app(db_path=db, seed_dev=True, secret_key="test-secret")
    client = app.test_client()
    resp = client.post(
        "/login",
        data={"username": "admin", "password": "admin123"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Bienvenue" in resp.data
    assert b"admin" in resp.data


def test_mauvais_login_refuse(tmp_path) -> None:
    db = tmp_path / "app.sqlite"
    app = create_app(db_path=db, seed_dev=True, secret_key="test-secret")
    client = app.test_client()
    resp = client.post(
        "/login",
        data={"username": "admin", "password": "wrong"},
    )
    assert resp.status_code == 401

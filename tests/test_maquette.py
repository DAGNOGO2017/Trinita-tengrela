"""Maquette UI servie par l’hôte (aperçu, hors métier)."""

from pharmacie.app import create_app


def test_maquette_accessible(tmp_path) -> None:
    db = tmp_path / "app.sqlite"
    app = create_app(db_path=db, seed_dev=True, secret_key="test-secret")
    client = app.test_client()
    resp = client.get("/maquette/")
    assert resp.status_code == 200
    assert "Clinique Trinita".encode("utf-8") in resp.data
    assert "Vente au comptoir".encode("utf-8") in resp.data
    assert b"maquette.css" in resp.data


def test_maquette_css_servi(tmp_path) -> None:
    db = tmp_path / "app.sqlite"
    app = create_app(db_path=db, seed_dev=True, secret_key="test-secret")
    client = app.test_client()
    resp = client.get("/maquette/maquette.css")
    assert resp.status_code == 200
    assert b"--color-primary" in resp.data
    assert b"Figtree" in resp.data

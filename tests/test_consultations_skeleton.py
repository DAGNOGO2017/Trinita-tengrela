"""Squelette module consultations — pas encore de métier."""

from pharmacie.app import create_app


def test_page_consultations_accessible_connecte(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "cons.sqlite",
        seed_dev=False,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    resp = client.get("/consultations")
    assert resp.status_code == 200
    html = resp.data.decode("utf-8")
    assert "Consultations" in html
    assert "préparation" in html
    assert "besoin-consultations" in html


def test_consultations_exige_connexion(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "cons2.sqlite",
        seed_dev=False,
        secret_key="test",
    )
    client = app.test_client()
    resp = client.get("/consultations")
    assert resp.status_code in (302, 401)

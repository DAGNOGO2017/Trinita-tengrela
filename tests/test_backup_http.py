"""Export sauvegarde HTTP (gestionnaire)."""

from pharmacie.app import create_app


def test_export_sauvegarde_telechargeable(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "b.sqlite",
        backup_dir=tmp_path / "backups",
        seed_dev=True,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    resp = client.get("/parametres/sauvegarde/exporter")
    assert resp.status_code == 200
    assert resp.headers["Content-Disposition"].startswith("attachment")
    assert len(resp.data) > 1000


def test_parametres_liste_copie_du_jour(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "b2.sqlite",
        backup_dir=tmp_path / "backups2",
        seed_dev=True,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    resp = client.get("/parametres")
    assert resp.status_code == 200
    assert b"pharmacie-" in resp.data
    assert b"Exporter le fichier SQLite" in resp.data

"""Serveur relais : réception SQLite + consultation lecture seule."""

from pathlib import Path

from pharmacie.relay_server import create_relay_app


def test_upload_exige_token(tmp_path: Path) -> None:
    store = tmp_path / "store"
    app = create_relay_app(store_dir=store, token="secret-token", secret_key="t")
    client = app.test_client()
    resp = client.post(
        "/relais/upload",
        data=b"not-really-sqlite",
        headers={"Content-Type": "application/octet-stream"},
    )
    assert resp.status_code == 401


def test_upload_accepte_et_ecrase_derniere_copie(tmp_path: Path) -> None:
    store = tmp_path / "store"
    app = create_relay_app(store_dir=store, token="secret-token", secret_key="t")
    client = app.test_client()
    resp = client.post(
        "/relais/upload",
        data=b"sqlite-v1",
        headers={
            "Content-Type": "application/octet-stream",
            "Authorization": "Bearer secret-token",
        },
    )
    assert resp.status_code in (200, 204)
    latest = store / "latest.sqlite"
    assert latest.is_file()
    assert latest.read_bytes() == b"sqlite-v1"

    client.post(
        "/relais/upload",
        data=b"sqlite-v2",
        headers={
            "Content-Type": "application/octet-stream",
            "Authorization": "Bearer secret-token",
        },
    )
    assert latest.read_bytes() == b"sqlite-v2"


def test_consultation_lecture_seule_apres_copie_valide(tmp_path: Path) -> None:
    """Après upload d'une vraie base bootstrapée, l'UI est en lecture seule."""
    from pharmacie.app import create_app
    from pharmacie.auth import ensure_bootstrap_admin
    from pharmacie.db import connect, init_schema

    src = tmp_path / "source.sqlite"
    conn = connect(src)
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    conn.close()

    store = tmp_path / "store"
    relay = create_relay_app(store_dir=store, token="tok", secret_key="t")
    client = relay.test_client()
    up = client.post(
        "/relais/upload",
        data=src.read_bytes(),
        headers={
            "Content-Type": "application/octet-stream",
            "Authorization": "Bearer tok",
        },
    )
    assert up.status_code in (200, 204)

    # App lecture seule branchée sur la dernière copie
    consult = create_app(
        db_path=store / "latest.sqlite",
        readonly=True,
        seed_dev=False,
        secret_key="t",
    )
    c = consult.test_client()
    c.post("/login", data={"username": "admin", "password": "admin123"})
    assert c.get("/").status_code == 200
    blocked = c.post(
        "/caisse",
        data={"action": "ouvrir", "opening_float_fcfa": "1"},
        follow_redirects=True,
    )
    assert b"lecture" in blocked.data.lower()

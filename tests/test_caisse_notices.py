"""Notifications gestionnaire à l’ouverture et à la fermeture de caisse."""

from pathlib import Path

from pharmacie.auth import create_user, ensure_bootstrap_admin
from pharmacie.caisse import close_cash_day, open_cash_day
from pharmacie.db import connect, init_schema
from pharmacie.notices import list_unread_notices, mark_notice_read


def test_ouverture_notifie_avec_le_nom(tmp_path: Path) -> None:
    conn = connect(tmp_path / "n.sqlite")
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    create_user(conn, username="Koné", password="vendeur123", roles=["vendeur"])
    vendeur = conn.execute(
        "SELECT id FROM users WHERE username = ?", ("Koné",)
    ).fetchone()
    open_cash_day(conn, opened_by=int(vendeur["id"]), opening_float_fcfa=1000)

    admin = conn.execute(
        "SELECT id FROM users WHERE username = ?", ("admin",)
    ).fetchone()
    notices = list_unread_notices(conn, int(admin["id"]))
    assert len(notices) == 1
    assert notices[0]["message"] == "Koné a ouvert la caisse."
    conn.close()


def test_fermeture_notifie_avec_le_nom(tmp_path: Path) -> None:
    conn = connect(tmp_path / "n.sqlite")
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    day_id = open_cash_day(conn, opened_by=1, opening_float_fcfa=500)
    close_cash_day(conn, day_id=day_id, closed_by=1, counted_cash_fcfa=500)

    notices = list_unread_notices(conn, 1)
    messages = [n["message"] for n in notices]
    assert "admin a ouvert la caisse." in messages
    assert "admin a fermé la caisse." in messages
    conn.close()


def test_vendeur_ne_recoit_pas_les_notices(tmp_path: Path) -> None:
    conn = connect(tmp_path / "n.sqlite")
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    create_user(conn, username="vonly", password="vendeur123", roles=["vendeur"])
    open_cash_day(conn, opened_by=1, opening_float_fcfa=100)
    vendeur = conn.execute(
        "SELECT id FROM users WHERE username = ?", ("vonly",)
    ).fetchone()
    assert list_unread_notices(conn, int(vendeur["id"])) == []
    conn.close()


def test_marquer_lue_retire_la_notice(tmp_path: Path) -> None:
    conn = connect(tmp_path / "n.sqlite")
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    open_cash_day(conn, opened_by=1, opening_float_fcfa=100)
    notices = list_unread_notices(conn, 1)
    mark_notice_read(conn, notice_id=notices[0]["id"], user_id=1)
    assert list_unread_notices(conn, 1) == []
    conn.close()


def test_http_notice_visible_gestionnaire_seulement(tmp_path: Path) -> None:
    from pharmacie.app import create_app

    db = tmp_path / "n-http.sqlite"
    conn = connect(db)
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    create_user(conn, username="vonly", password="vendeur123", roles=["vendeur"])
    open_cash_day(conn, opened_by=1, opening_float_fcfa=2000)
    conn.close()

    app = create_app(db_path=db, seed_dev=False, secret_key="test")
    client = app.test_client()

    client.post("/login", data={"username": "vonly", "password": "vendeur123"})
    vendeur = client.get("/")
    assert "a ouvert la caisse" not in vendeur.data.decode("utf-8")

    client.post("/logout")
    client.post("/login", data={"username": "admin", "password": "admin123"})
    gest = client.get("/")
    body = gest.data.decode("utf-8")
    assert "admin a ouvert la caisse." in body

    rapports = client.get("/rapports")
    rapport = rapports.data.decode("utf-8")
    assert "par admin" in rapport
    assert "le " in rapport

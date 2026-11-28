"""Périmètre tickets : vendeur = jour ; gestionnaire = historique — docs/besoin.md."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from pharmacie.auth import create_user, ensure_bootstrap_admin
from pharmacie.caisse import close_cash_day, open_cash_day
from pharmacie.catalog import add_opening_lot, create_product
from pharmacie.db import connect, init_schema
from pharmacie.sales import list_sales_for_day, list_sales_history, validate_sale
from pharmacie.timeutil import today_abidjan


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "tickets.sqlite"
    c = connect(path)
    init_schema(c)
    ensure_bootstrap_admin(c)
    yield c
    c.close()


def _sell(conn, *, seller_id: int, label: str, qty: int = 1) -> int:
    today = today_abidjan()
    pid = create_product(
        conn,
        name=f"Prod-{label}",
        dosage="1",
        form="comprimé",
        sale_price_fcfa=100,
        unit="comprimé",
    )
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number=f"L-{label}",
        expiry_date=today + timedelta(days=100),
        quantity=10,
    )
    return validate_sale(
        conn,
        seller_id=seller_id,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": qty}],
        payments={"especes": 100 * qty},
    )


def test_list_sales_for_day_limite_a_la_journee(conn) -> None:
    admin = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()["id"]
    d1 = open_cash_day(conn, opened_by=admin, opening_float_fcfa=0)
    s1 = _sell(conn, seller_id=admin, label="d1")
    close_cash_day(conn, day_id=d1, closed_by=admin, counted_cash_fcfa=100)
    d2 = open_cash_day(conn, opened_by=admin, opening_float_fcfa=0)
    s2 = _sell(conn, seller_id=admin, label="d2")

    day1 = list_sales_for_day(conn, d1)
    day2 = list_sales_for_day(conn, d2)
    assert [x["id"] for x in day1] == [s1]
    assert [x["id"] for x in day2] == [s2]


def test_list_sales_history_toutes_les_ventes(conn) -> None:
    admin = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()["id"]
    d1 = open_cash_day(conn, opened_by=admin, opening_float_fcfa=0)
    s1 = _sell(conn, seller_id=admin, label="h1")
    close_cash_day(conn, day_id=d1, closed_by=admin, counted_cash_fcfa=100)
    open_cash_day(conn, opened_by=admin, opening_float_fcfa=0)
    s2 = _sell(conn, seller_id=admin, label="h2")

    hist = list_sales_history(conn)
    ids = [x["id"] for x in hist]
    assert ids == [s2, s1]


def test_http_vendeur_voit_jour_gestionnaire_historique(tmp_path) -> None:
    from pharmacie.app import create_app

    db = tmp_path / "scope.sqlite"
    conn = connect(db)
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    create_user(conn, username="vonly", password="vendeur123", roles=["vendeur"])
    admin = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()["id"]
    d1 = open_cash_day(conn, opened_by=admin, opening_float_fcfa=0)
    _sell(conn, seller_id=admin, label="old")
    close_cash_day(conn, day_id=d1, closed_by=admin, counted_cash_fcfa=100)
    open_cash_day(conn, opened_by=admin, opening_float_fcfa=0)
    _sell(conn, seller_id=admin, label="new")
    conn.close()

    app = create_app(db_path=db, seed_dev=False, secret_key="test")
    client = app.test_client()

    client.post("/login", data={"username": "admin", "password": "admin123"})
    g_page = client.get("/tickets")
    assert g_page.status_code == 200
    assert b"Historique" in g_page.data or b"historique" in g_page.data.lower()
    assert g_page.data.count(b"/vente/") >= 2
    client.post("/logout")

    client.post("/login", data={"username": "vonly", "password": "vendeur123"})
    v_page = client.get("/tickets")
    assert v_page.status_code == 200
    assert b"du jour" in v_page.data.lower() or "Tickets du jour".encode("utf-8") in v_page.data
    assert v_page.data.count(b"/vente/") == 1

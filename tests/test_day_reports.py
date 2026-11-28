"""Rapports de journées (gestionnaire) — docs/besoin.md."""

from datetime import timedelta
from pathlib import Path

import pytest

from pharmacie.auth import create_user, ensure_bootstrap_admin
from pharmacie.caisse import (
    CaisseError,
    close_cash_day,
    day_report,
    find_cash_day_for_date,
    list_cash_day_dates,
    open_cash_day,
    record_cash_movement,
)
from pharmacie.catalog import add_opening_lot, create_product
from pharmacie.db import connect, init_schema
from pharmacie.sales import cancel_sale, validate_sale
from pharmacie.timeutil import today_abidjan


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "rap.sqlite"
    c = connect(path)
    init_schema(c)
    ensure_bootstrap_admin(c)
    yield c
    c.close()


def _product(conn, *, qty: int = 100) -> int:
    today = today_abidjan()
    pid = create_product(
        conn,
        name="RapProd",
        dosage="1",
        form="comprimé",
        sale_price_fcfa=500,
        unit="comprimé",
    )
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="RP1",
        expiry_date=today + timedelta(days=200),
        quantity=qty,
    )
    return pid


def test_rapport_journee_ouverte_avec_ventes(conn) -> None:
    pid = _product(conn)
    day_id = open_cash_day(conn, opened_by=1, opening_float_fcfa=10_000)
    validate_sale(
        conn,
        seller_id=1,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": 2}],
        payments={"especes": 600, "orange_money": 400},
    )
    record_cash_movement(
        conn,
        cash_day_id=day_id,
        kind="depense",
        amount_fcfa=500,
        motif="Courses",
        created_by=1,
    )
    report = day_report(conn, day_id)
    assert report["cash_day_id"] == day_id
    assert report["status"] == "ouverte"
    assert report["opening_float_fcfa"] == 10_000
    assert report["total_sales_fcfa"] == 1_000
    assert report["by_method"]["especes"] == 600
    assert report["by_method"]["orange_money"] == 400
    assert report["tickets_validated"] == 1
    assert report["tickets_cancelled"] == 0
    assert report["movements_net_fcfa"] == -500
    # fond 10000 + especes 600 - depense 500
    assert report["expected_cash_fcfa"] == 10_100
    assert report["closing_count_fcfa"] is None


def test_rapport_apres_cloture_inclut_declaration(conn) -> None:
    pid = _product(conn)
    day_id = open_cash_day(conn, opened_by=1, opening_float_fcfa=5_000)
    validate_sale(
        conn,
        seller_id=1,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": 1}],
        payments={"especes": 500},
    )
    close_cash_day(conn, day_id=day_id, closed_by=1, counted_cash_fcfa=5_400)
    report = day_report(conn, day_id)
    assert report["status"] == "cloturee"
    assert report["closing_count_fcfa"] == 5_400
    assert report["closing_expected_fcfa"] == 5_500
    assert report["closing_variance_fcfa"] == -100


def test_rapport_compte_tickets_annules(conn) -> None:
    pid = _product(conn)
    day_id = open_cash_day(conn, opened_by=1, opening_float_fcfa=0)
    sale_id = validate_sale(
        conn,
        seller_id=1,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": 1}],
        payments={"especes": 500},
    )
    cancel_sale(conn, sale_id, cancelled_by=1, is_gestionnaire=True)
    report = day_report(conn, day_id)
    assert report["tickets_validated"] == 0
    assert report["tickets_cancelled"] == 1
    assert report["total_sales_fcfa"] == 0


def test_find_cash_day_for_date(conn) -> None:
    day_id = open_cash_day(conn, opened_by=1, opening_float_fcfa=1_000)
    d = today_abidjan()
    found = find_cash_day_for_date(conn, d)
    assert found is not None
    assert found["id"] == day_id
    assert find_cash_day_for_date(conn, d - timedelta(days=30)) is None


def test_list_cash_day_dates(conn) -> None:
    open_cash_day(conn, opened_by=1, opening_float_fcfa=100)
    dates = list_cash_day_dates(conn)
    assert today_abidjan().isoformat() in dates


def test_rapport_journee_inconnue(conn) -> None:
    with pytest.raises(CaisseError):
        day_report(conn, 9999)


def test_http_rapports_reserve_gestionnaire(tmp_path) -> None:
    from pharmacie.app import create_app
    from pharmacie.db import connect as db_connect

    db = tmp_path / "rap-http.sqlite"
    conn = db_connect(db)
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    create_user(conn, username="vonly", password="vendeur123", roles=["vendeur"])
    open_cash_day(conn, opened_by=1, opening_float_fcfa=2000)
    conn.close()

    app = create_app(db_path=db, seed_dev=False, secret_key="test")
    client = app.test_client()

    client.post("/login", data={"username": "vonly", "password": "vendeur123"})
    denied = client.get("/rapports", follow_redirects=True)
    html = denied.data.decode("utf-8")
    assert "Rapports des journées" not in html
    assert "gestionnaire" in html.lower() or denied.request.path in ("/", "/login")

    client.post("/logout")
    client.post("/login", data={"username": "admin", "password": "admin123"})
    ok = client.get("/rapports")
    assert ok.status_code == 200
    body = ok.data.decode("utf-8")
    assert "Rapports des journées" in body
    assert "2000 FCFA" in body or "2 000 FCFA" in body or "2000" in body
    assert "par admin" in body
    assert any(
        mois in body
        for mois in (
            "janvier",
            "février",
            "mars",
            "avril",
            "mai",
            "juin",
            "juillet",
            "août",
            "septembre",
            "octobre",
            "novembre",
            "décembre",
        )
    )

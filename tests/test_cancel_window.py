"""Délai d'annulation vendeur 30 min — docs/besoin.md."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from pharmacie.auth import ensure_bootstrap_admin
from pharmacie.caisse import open_cash_day
from pharmacie.catalog import add_opening_lot, create_product, sellable_quantity
from pharmacie.db import connect, init_schema
from pharmacie.sales import (
    SaleError,
    cancel_sale,
    list_sales_for_day,
    list_sales_history,
    validate_sale,
    vendeur_peut_annuler,
)
from pharmacie.timeutil import ABIDJAN, today_abidjan


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "cw.sqlite"
    c = connect(path)
    init_schema(c)
    ensure_bootstrap_admin(c)
    yield c
    c.close()


def _prepare_sale(conn) -> tuple[int, int, int]:
    today = today_abidjan()
    pid = create_product(
        conn,
        name="TestAnnul",
        dosage="1",
        form="comprimé",
        sale_price_fcfa=100,
        unit="comprimé",
    )
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="LA1",
        expiry_date=today + timedelta(days=100),
        quantity=50,
    )
    day_id = open_cash_day(conn, opened_by=1, opening_float_fcfa=0)
    sale_id = validate_sale(
        conn,
        seller_id=1,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": 2}],
        payments={"especes": 200},
    )
    return sale_id, pid, day_id


def test_vendeur_peut_annuler_dans_les_30_min(conn) -> None:
    sale_id, pid, _ = _prepare_sale(conn)
    sale = conn.execute("SELECT sold_at FROM sales WHERE id = ?", (sale_id,)).fetchone()
    sold = datetime.fromisoformat(sale["sold_at"])
    if sold.tzinfo is None:
        sold = sold.replace(tzinfo=ABIDJAN)
    now = sold + timedelta(minutes=29)
    assert vendeur_peut_annuler(dict(conn.execute("SELECT * FROM sales WHERE id=?", (sale_id,)).fetchone()), now=now)
    cancel_sale(conn, sale_id, cancelled_by=1, is_gestionnaire=False, now=now)
    assert sellable_quantity(conn, pid) == 50


def test_vendeur_refuse_apres_30_min(conn) -> None:
    sale_id, pid, _ = _prepare_sale(conn)
    sale = conn.execute("SELECT * FROM sales WHERE id = ?", (sale_id,)).fetchone()
    sold = datetime.fromisoformat(sale["sold_at"])
    if sold.tzinfo is None:
        sold = sold.replace(tzinfo=ABIDJAN)
    now = sold + timedelta(minutes=30, seconds=1)
    assert not vendeur_peut_annuler(dict(sale), now=now)
    with pytest.raises(SaleError, match="30"):
        cancel_sale(conn, sale_id, cancelled_by=1, is_gestionnaire=False, now=now)
    assert sellable_quantity(conn, pid) == 48  # 50-2 still sold


def test_gestionnaire_peut_annuler_apres_30_min(conn) -> None:
    sale_id, pid, _ = _prepare_sale(conn)
    sale = conn.execute("SELECT sold_at FROM sales WHERE id = ?", (sale_id,)).fetchone()
    sold = datetime.fromisoformat(sale["sold_at"])
    if sold.tzinfo is None:
        sold = sold.replace(tzinfo=ABIDJAN)
    now = sold + timedelta(hours=2)
    cancel_sale(conn, sale_id, cancelled_by=1, is_gestionnaire=True, now=now)
    assert sellable_quantity(conn, pid) == 50


def test_ticket_annule_reste_dans_historique(conn) -> None:
    sale_id, _, day_id = _prepare_sale(conn)
    cancel_sale(conn, sale_id, cancelled_by=1, is_gestionnaire=True)
    day_list = list_sales_for_day(conn, day_id)
    hist = list_sales_history(conn)
    assert any(s["id"] == sale_id and s["status"] == "cancelled" for s in day_list)
    assert any(s["id"] == sale_id and s["status"] == "cancelled" for s in hist)

"""Ventes FEFO + journée de caisse minimale — docs/besoin.md."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from pharmacie.auth import create_user, ensure_bootstrap_admin
from pharmacie.caisse import CaisseError, close_cash_day, get_open_cash_day, open_cash_day
from pharmacie.catalog import add_opening_lot, create_product, list_lots, sellable_quantity
from pharmacie.db import connect, init_schema
from pharmacie.sales import (
    SaleError,
    allocate_fefo,
    cancel_sale,
    preview_fefo,
    validate_sale,
)
from pharmacie.timeutil import today_abidjan


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "s.sqlite"
    c = connect(path)
    init_schema(c)
    ensure_bootstrap_admin(c)
    yield c
    c.close()


def _pid_with_lots(conn, *, q1=30, q2=20):
    today = today_abidjan()
    pid = create_product(
        conn,
        name="Para",
        dosage="500 mg",
        form="comprimé",
        sale_price_fcfa=100,
        unit="comprimé",
    )
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="NEAR",
        expiry_date=today + timedelta(days=10),
        quantity=q1,
    )
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="FAR",
        expiry_date=today + timedelta(days=200),
        quantity=q2,
    )
    return pid


def test_fefo_prend_lot_plus_proche(conn) -> None:
    pid = _pid_with_lots(conn)
    alloc = allocate_fefo(conn, pid, 25)
    assert alloc[0]["lot_number"] == "NEAR"
    assert alloc[0]["quantity"] == 25
    assert len(alloc) == 1


def test_fefo_multi_lots(conn) -> None:
    pid = _pid_with_lots(conn, q1=10, q2=20)
    alloc = allocate_fefo(conn, pid, 15)
    assert alloc[0]["lot_number"] == "NEAR"
    assert alloc[0]["quantity"] == 10
    assert alloc[1]["lot_number"] == "FAR"
    assert alloc[1]["quantity"] == 5


def test_fefo_refuse_stock_insuffisant(conn) -> None:
    pid = _pid_with_lots(conn, q1=5, q2=5)
    with pytest.raises(SaleError):
        allocate_fefo(conn, pid, 20)


def test_vente_exige_journee_ouverte(conn) -> None:
    pid = _pid_with_lots(conn)
    with pytest.raises(SaleError):
        validate_sale(
            conn,
            seller_id=1,
            seller_username="admin",
            lines=[{"product_id": pid, "quantity": 2}],
            payments={"especes": 200},
        )


def test_vente_valide_diminue_stock_et_exige_paiement_complet(conn) -> None:
    pid = _pid_with_lots(conn)
    open_cash_day(conn, opened_by=1, opening_float_fcfa=10000)
    with pytest.raises(SaleError):
        validate_sale(
            conn,
            seller_id=1,
            seller_username="admin",
            lines=[{"product_id": pid, "quantity": 2}],
            payments={"especes": 100},
        )
    sale_id = validate_sale(
        conn,
        seller_id=1,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": 2}],
        payments={"especes": 100, "wave": 100},
        client_name="Coulibaly",
    )
    assert sale_id > 0
    assert sellable_quantity(conn, pid) == 48
    day = get_open_cash_day(conn)
    assert day is not None


def test_annulation_restaure_stock(conn) -> None:
    pid = _pid_with_lots(conn, q1=20, q2=10)
    open_cash_day(conn, opened_by=1, opening_float_fcfa=5000)
    sale_id = validate_sale(
        conn,
        seller_id=1,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": 5}],
        payments={"especes": 500},
    )
    cancel_sale(conn, sale_id, cancelled_by=1, is_gestionnaire=False)
    assert sellable_quantity(conn, pid) == 30


def test_vendeur_ne_peut_pas_annuler_apres_cloture(conn) -> None:
    pid = _pid_with_lots(conn, q1=20, q2=10)
    day_id = open_cash_day(conn, opened_by=1, opening_float_fcfa=5000)
    sale_id = validate_sale(
        conn,
        seller_id=1,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": 1}],
        payments={"especes": 100},
    )
    close_cash_day(conn, day_id=day_id, closed_by=1, counted_cash_fcfa=5100)
    with pytest.raises(SaleError):
        cancel_sale(conn, sale_id, cancelled_by=2, is_gestionnaire=False)
    cancel_sale(conn, sale_id, cancelled_by=1, is_gestionnaire=True)
    assert sellable_quantity(conn, pid) == 30


def test_preview_fefo_n_ecrit_pas(conn) -> None:
    pid = _pid_with_lots(conn)
    before = list_lots(conn, pid)[0]["quantity"]
    preview_fefo(conn, [{"product_id": pid, "quantity": 3}])
    assert list_lots(conn, pid)[0]["quantity"] == before


def test_une_seule_journee_ouverte(conn) -> None:
    open_cash_day(conn, opened_by=1, opening_float_fcfa=1000)
    with pytest.raises(CaisseError):
        open_cash_day(conn, opened_by=1, opening_float_fcfa=2000)


def test_ticket_fige_apres_changement_prix(conn) -> None:
    from pharmacie.catalog import update_product
    from pharmacie.sales import get_sale

    pid = _pid_with_lots(conn)
    open_cash_day(conn, opened_by=1, opening_float_fcfa=1000)
    sale_id = validate_sale(
        conn,
        seller_id=1,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": 1}],
        payments={"especes": 100},
    )
    update_product(conn, pid, sale_price_fcfa=999)
    sale = get_sale(conn, sale_id)
    assert sale["lines"][0]["unit_price_fcfa"] == 100


def test_concurrence_stock_deuxieme_vente_refusee(conn) -> None:
    pid = _pid_with_lots(conn, q1=1, q2=1)
    # vider FAR pour ne laisser qu'1 unité vendable sur NEAR... actually 1+1=2
    conn.execute("UPDATE lots SET quantity = 0 WHERE lot_number = 'FAR'")
    conn.commit()
    open_cash_day(conn, opened_by=1, opening_float_fcfa=1000)
    validate_sale(
        conn,
        seller_id=1,
        seller_username="admin",
        lines=[{"product_id": pid, "quantity": 1}],
        payments={"especes": 100},
    )
    with pytest.raises(SaleError):
        validate_sale(
            conn,
            seller_id=1,
            seller_username="admin",
            lines=[{"product_id": pid, "quantity": 1}],
            payments={"especes": 100},
        )

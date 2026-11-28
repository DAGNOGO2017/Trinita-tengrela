"""Ajustements de stock et alertes accueil — docs/besoin.md."""

from datetime import timedelta
from pathlib import Path

import pytest

from pharmacie.adjustments import (
    AdjustmentError,
    adjust_lot_by_count,
    get_expiry_alert_days,
    list_stock_alerts,
    set_expiry_alert_days,
)
from pharmacie.auth import ensure_bootstrap_admin
from pharmacie.catalog import add_opening_lot, create_product, list_lots
from pharmacie.db import connect, init_schema
from pharmacie.timeutil import today_abidjan


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "adj.sqlite"
    c = connect(path)
    init_schema(c)
    ensure_bootstrap_admin(c)
    yield c
    c.close()


def _lot(conn, *, qty=50, days_to_expiry=200, min_stock=20):
    pid = create_product(
        conn,
        name="TestAdj",
        dosage="1",
        form="comprimé",
        sale_price_fcfa=100,
        unit="comprimé",
        min_stock=min_stock,
    )
    lid = add_opening_lot(
        conn,
        product_id=pid,
        lot_number="ADJ-1",
        expiry_date=today_abidjan() + timedelta(days=days_to_expiry),
        quantity=qty,
    )
    return pid, lid


def test_ajustement_par_comptage_calcule_ecart(conn) -> None:
    _, lid = _lot(conn, qty=50)
    adj = adjust_lot_by_count(
        conn,
        lot_id=lid,
        counted_quantity=47,
        motif="casse",
        created_by=1,
    )
    assert adj["quantity_before"] == 50
    assert adj["quantity_counted"] == 47
    assert adj["delta"] == -3
    assert list_lots(conn, adj["product_id"])[0]["quantity"] == 47


def test_ajustement_refuse_quantite_negative(conn) -> None:
    _, lid = _lot(conn)
    with pytest.raises(AdjustmentError):
        adjust_lot_by_count(
            conn, lot_id=lid, counted_quantity=-1, motif="perte", created_by=1
        )


def test_seuil_peremption_modifiable(conn) -> None:
    assert get_expiry_alert_days(conn) == 90
    set_expiry_alert_days(conn, 30)
    assert get_expiry_alert_days(conn) == 30


def test_alertes_perimes_alerte_et_reassort(conn) -> None:
    today = today_abidjan()
    # périmé
    p1 = create_product(
        conn, name="Périmé", dosage="", form="", sale_price_fcfa=10, unit="pièce", min_stock=5
    )
    add_opening_lot(
        conn,
        product_id=p1,
        lot_number="OLD",
        expiry_date=today - timedelta(days=1),
        quantity=8,
    )
    # alerte 90 j
    p2 = create_product(
        conn, name="Bientôt", dosage="", form="", sale_price_fcfa=10, unit="pièce", min_stock=None
    )
    add_opening_lot(
        conn,
        product_id=p2,
        lot_number="SOON",
        expiry_date=today + timedelta(days=20),
        quantity=12,
    )
    # réassort
    p3 = create_product(
        conn, name="Bas", dosage="", form="", sale_price_fcfa=10, unit="pièce", min_stock=20
    )
    add_opening_lot(
        conn,
        product_id=p3,
        lot_number="LOW",
        expiry_date=today + timedelta(days=200),
        quantity=5,
    )

    alerts = list_stock_alerts(conn)
    assert any(a["lot_number"] == "OLD" for a in alerts["expired"])
    assert any(a["lot_number"] == "SOON" for a in alerts["near_expiry"])
    assert any(a["product_id"] == p3 for a in alerts["restock"])
    # sans min_stock : pas dans réassort
    assert all(a["product_id"] != p2 for a in alerts["restock"])

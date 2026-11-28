"""Fournisseurs et réceptions — docs/besoin.md."""

from datetime import date
from pathlib import Path

import pytest

from pharmacie.catalog import add_opening_lot, create_product, list_lots
from pharmacie.db import connect, init_schema
from pharmacie.receptions import (
    ReceptionError,
    cancel_reception,
    create_reception,
    create_supplier,
    deactivate_supplier,
    list_receptions,
    list_suppliers,
    unit_cost_fcfa,
)


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "r.sqlite"
    c = connect(path)
    init_schema(c)
    yield c
    c.close()


def _product(conn):
    return create_product(
        conn,
        name="Para",
        dosage="500 mg",
        form="comprimé",
        sale_price_fcfa=100,
        unit="comprimé",
    )


def test_creer_fournisseur_et_retirer(conn) -> None:
    sid = create_supplier(conn, name="COPHARMED", phone="07000000")
    assert sid > 0
    actifs = list_suppliers(conn, active_only=True)
    assert any(s["id"] == sid for s in actifs)
    deactivate_supplier(conn, sid)
    assert all(s["id"] != sid for s in list_suppliers(conn, active_only=True))
    assert any(s["id"] == sid for s in list_suppliers(conn, active_only=False))


def test_cout_unitaire_arrondi(conn) -> None:
    assert unit_cost_fcfa(28000, 100) == 280
    assert unit_cost_fcfa(1000, 3) == 333  # arrondi au franc
    assert unit_cost_fcfa(None, 10) is None


def test_reception_une_ligne_un_lot(conn) -> None:
    pid = _product(conn)
    sid = create_supplier(conn, name="UBIPHARM", phone="01010101")
    rid = create_reception(
        conn,
        supplier_id=sid,
        lines=[
            {
                "product_id": pid,
                "lot_number": "L-2612",
                "expiry_date": date(2028, 6, 30),
                "quantity": 100,
                "purchase_price_pack_fcfa": 28000,
                "units_per_pack": 100,
            }
        ],
    )
    lots = list_lots(conn, pid)
    assert len(lots) == 1
    assert lots[0]["lot_number"] == "L-2612"
    assert lots[0]["quantity"] == 100
    recs = list_receptions(conn)
    assert recs[0]["id"] == rid
    assert recs[0]["cancelled"] is False
    assert len(recs[0]["lines"]) == 1


def test_reception_plusieurs_lots_meme_produit(conn) -> None:
    pid = _product(conn)
    sid = create_supplier(conn, name="COPHARMED", phone=None)
    create_reception(
        conn,
        supplier_id=sid,
        lines=[
            {
                "product_id": pid,
                "lot_number": "A1",
                "expiry_date": date(2027, 1, 1),
                "quantity": 10,
                "purchase_price_pack_fcfa": 1000,
                "units_per_pack": 10,
            },
            {
                "product_id": pid,
                "lot_number": "B2",
                "expiry_date": date(2028, 1, 1),
                "quantity": 20,
                "purchase_price_pack_fcfa": 2000,
                "units_per_pack": 10,
            },
        ],
    )
    assert len(list_lots(conn, pid)) == 2


def test_annuler_reception_restaure_stock(conn) -> None:
    pid = _product(conn)
    sid = create_supplier(conn, name="X", phone=None)
    rid = create_reception(
        conn,
        supplier_id=sid,
        lines=[
            {
                "product_id": pid,
                "lot_number": "C1",
                "expiry_date": date(2028, 1, 1),
                "quantity": 50,
                "purchase_price_pack_fcfa": 5000,
                "units_per_pack": 50,
            }
        ],
    )
    cancel_reception(conn, rid)
    lots = list_lots(conn, pid)
    assert lots[0]["quantity"] == 0
    assert list_receptions(conn)[0]["cancelled"] is True


def test_annuler_refuse_si_stock_insuffisant_apres_sortie(conn) -> None:
    """Proxy 'unité vendue' : quantité lot < quantité reçue → annulation refusée."""
    pid = _product(conn)
    sid = create_supplier(conn, name="Y", phone=None)
    rid = create_reception(
        conn,
        supplier_id=sid,
        lines=[
            {
                "product_id": pid,
                "lot_number": "D1",
                "expiry_date": date(2028, 1, 1),
                "quantity": 50,
                "purchase_price_pack_fcfa": 5000,
                "units_per_pack": 50,
            }
        ],
    )
    # Simule une sortie (vente future) en baissant le stock
    conn.execute("UPDATE lots SET quantity = 40 WHERE lot_number = 'D1'")
    conn.commit()
    with pytest.raises(ReceptionError):
        cancel_reception(conn, rid)


def test_reception_ajoute_au_lot_existant(conn) -> None:
    pid = _product(conn)
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="SAME",
        expiry_date=date(2028, 1, 1),
        quantity=10,
    )
    sid = create_supplier(conn, name="Z", phone=None)
    create_reception(
        conn,
        supplier_id=sid,
        lines=[
            {
                "product_id": pid,
                "lot_number": "SAME",
                "expiry_date": date(2028, 1, 1),
                "quantity": 5,
                "purchase_price_pack_fcfa": 500,
                "units_per_pack": 5,
            }
        ],
    )
    lots = list_lots(conn, pid)
    assert len(lots) == 1
    assert lots[0]["quantity"] == 15

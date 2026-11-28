"""Catalogue, lots et inventaire d'ouverture — docs/besoin.md."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from pharmacie.catalog import (
    CatalogError,
    add_opening_lot,
    add_unit,
    create_product,
    deactivate_product,
    get_product,
    list_lots,
    list_products,
    list_units,
    sellable_quantity,
    stock_total,
    update_product,
)
from pharmacie.db import connect, init_schema
from pharmacie.timeutil import today_abidjan


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "c.sqlite"
    c = connect(path)
    init_schema(c)
    yield c
    c.close()


def test_create_product_fiche_precise(conn) -> None:
    a = create_product(
        conn,
        name="Paracétamol",
        dosage="500 mg",
        form="comprimé",
        sale_price_fcfa=100,
        unit="comprimé",
        min_stock=50,
    )
    b = create_product(
        conn,
        name="Paracétamol",
        dosage="1000 mg",
        form="comprimé",
        sale_price_fcfa=150,
        unit="comprimé",
    )
    assert a != b
    p = get_product(conn, a)
    assert p["name"] == "Paracétamol"
    assert p["sale_price_fcfa"] == 100
    assert p["is_active"] == 1


def test_refuse_doublon_meme_fiche(conn) -> None:
    create_product(
        conn,
        name="Gants",
        dosage="",
        form="taille M",
        sale_price_fcfa=50,
        unit="pièce",
    )
    with pytest.raises(CatalogError):
        create_product(
            conn,
            name="Gants",
            dosage="",
            form="taille M",
            sale_price_fcfa=60,
            unit="pièce",
        )


def test_prix_vente_entier_obligatoire(conn) -> None:
    with pytest.raises(CatalogError):
        create_product(
            conn,
            name="X",
            dosage="",
            form="",
            sale_price_fcfa=-1,
            unit="pièce",
        )
    with pytest.raises(CatalogError):
        create_product(
            conn,
            name="X",
            dosage="",
            form="",
            sale_price_fcfa=10.5,  # type: ignore[arg-type]
            unit="pièce",
        )


def test_unites_par_defaut_et_ajout(conn) -> None:
    units = list_units(conn)
    assert "comprimé" in units
    assert "pièce" in units
    add_unit(conn, "seringue")
    assert "seringue" in list_units(conn)
    add_unit(conn, "seringue")  # idempotent
    assert list_units(conn).count("seringue") == 1


def test_inventaire_ouverture_ajoute_lot(conn) -> None:
    pid = create_product(
        conn,
        name="Amox",
        dosage="500 mg",
        form="gélule",
        sale_price_fcfa=250,
        unit="gélule",
    )
    lot_id = add_opening_lot(
        conn,
        product_id=pid,
        lot_number="AMOX-01",
        expiry_date=date(2027, 1, 31),
        quantity=120,
        purchase_price_pack_fcfa=4000,
        units_per_pack=16,
    )
    lots = list_lots(conn, pid)
    assert len(lots) == 1
    assert lots[0]["id"] == lot_id
    assert lots[0]["quantity"] == 120
    assert stock_total(conn, pid) == 120


def test_lot_quantite_entiere_positive(conn) -> None:
    pid = create_product(
        conn, name="Y", dosage="", form="", sale_price_fcfa=10, unit="pièce"
    )
    with pytest.raises(CatalogError):
        add_opening_lot(
            conn,
            product_id=pid,
            lot_number="L1",
            expiry_date=date(2028, 1, 1),
            quantity=0,
        )
    with pytest.raises(CatalogError):
        add_opening_lot(
            conn,
            product_id=pid,
            lot_number="L1",
            expiry_date=date(2028, 1, 1),
            quantity=-3,
        )


def test_doublon_numero_lot_refuse(conn) -> None:
    pid = create_product(
        conn, name="Z", dosage="", form="", sale_price_fcfa=10, unit="pièce"
    )
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="L-1",
        expiry_date=date(2028, 1, 1),
        quantity=5,
    )
    with pytest.raises(CatalogError):
        add_opening_lot(
            conn,
            product_id=pid,
            lot_number="L-1",
            expiry_date=date(2029, 1, 1),
            quantity=2,
        )


def test_stock_vendable_exclut_perimes(conn) -> None:
    pid = create_product(
        conn, name="Serum", dosage="500 ml", form="flacon", sale_price_fcfa=750, unit="flacon"
    )
    today = today_abidjan()
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="OK",
        expiry_date=today + timedelta(days=30),
        quantity=10,
    )
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="OLD",
        expiry_date=today - timedelta(days=1),
        quantity=7,
    )
    assert stock_total(conn, pid) == 17
    assert sellable_quantity(conn, pid) == 10


def test_retirer_produit_conserve_lots(conn) -> None:
    pid = create_product(
        conn, name="Retiré", dosage="", form="", sale_price_fcfa=20, unit="pièce"
    )
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="R1",
        expiry_date=date(2028, 1, 1),
        quantity=3,
    )
    deactivate_product(conn, pid)
    p = get_product(conn, pid)
    assert p["is_active"] == 0
    assert len(list_lots(conn, pid)) == 1
    actifs = list_products(conn, active_only=True)
    assert all(row["id"] != pid for row in actifs)


def test_update_prix_et_seuil(conn) -> None:
    pid = create_product(
        conn, name="Up", dosage="", form="", sale_price_fcfa=100, unit="pièce", min_stock=5
    )
    update_product(conn, pid, sale_price_fcfa=120, min_stock=8)
    p = get_product(conn, pid)
    assert p["sale_price_fcfa"] == 120
    assert p["min_stock"] == 8


def test_list_products_avec_stock(conn) -> None:
    pid = create_product(
        conn, name="Liste", dosage="", form="", sale_price_fcfa=1, unit="pièce"
    )
    add_opening_lot(
        conn,
        product_id=pid,
        lot_number="A",
        expiry_date=date(2028, 1, 1),
        quantity=4,
    )
    rows = list_products(conn)
    row = next(r for r in rows if r["id"] == pid)
    assert row["stock_total"] == 4
    assert row["stock_sellable"] == 4

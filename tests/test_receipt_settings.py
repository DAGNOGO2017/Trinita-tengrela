"""Coordonnées clinic sur le reçu — docs/besoin.md (Reçu)."""

from pathlib import Path

import pytest

from pharmacie.adjustments import (
    get_clinic_address,
    get_clinic_phone,
    set_clinic_contact,
)
from pharmacie.app import create_app
from pharmacie.auth import ensure_bootstrap_admin
from pharmacie.db import connect, init_schema


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "recu.sqlite"
    c = connect(path)
    init_schema(c)
    ensure_bootstrap_admin(c)
    yield c
    c.close()


def test_coordonnees_vides_par_defaut(conn) -> None:
    assert get_clinic_phone(conn) == ""
    assert get_clinic_address(conn) == ""


def test_enregistrer_telephone_et_adresse(conn) -> None:
    set_clinic_contact(
        conn,
        phone="27 00 00 00 00",
        address="Tengrela, Côte d’Ivoire",
    )
    assert get_clinic_phone(conn) == "27 00 00 00 00"
    assert get_clinic_address(conn) == "Tengrela, Côte d’Ivoire"


def test_recu_http_affiche_coordonnees(tmp_path) -> None:
    app = create_app(
        db_path=tmp_path / "recu-http.sqlite",
        seed_dev=True,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    client.post(
        "/parametres",
        data={
            "action": "coordonnees",
            "clinic_phone": "27 11 22 33 44",
            "clinic_address": "Quartier Centre, Tengrela",
        },
        follow_redirects=True,
    )
    client.post("/caisse", data={"action": "ouvrir", "opening_float_fcfa": "0"})

    from pharmacie.catalog import list_products
    from pharmacie.db import connect as db_connect

    conn = db_connect(app.config["DB_PATH"])
    product = next(
        p
        for p in list_products(conn, active_only=True)
        if p["stock_sellable"] > 0 and p["sale_price_fcfa"] > 0
    )
    conn.close()

    vente = client.post(
        "/vente/valider",
        json={
            "lines": [{"product_id": product["id"], "quantity": 1}],
            "especes": product["sale_price_fcfa"],
            "orange_money": 0,
            "mtn_momo": 0,
            "moov_money": 0,
            "wave": 0,
        },
    )
    sale_id = vente.get_json()["sale_id"]
    recu = client.get(f"/vente/{sale_id}/recu")
    assert recu.status_code == 200
    assert b"27 11 22 33 44" in recu.data
    assert b"Quartier Centre" in recu.data

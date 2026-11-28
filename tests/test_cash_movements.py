"""Mouvements d'espèces hors ventes — docs/besoin.md (caisse)."""

from pathlib import Path

import pytest

from pharmacie.auth import create_user, ensure_bootstrap_admin
from pharmacie.caisse import (
    CaisseError,
    cash_point,
    close_cash_day,
    expected_cash_fcfa,
    list_cash_movements,
    open_cash_day,
    record_cash_movement,
)
from pharmacie.db import connect, init_schema


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "mvt.sqlite"
    c = connect(path)
    init_schema(c)
    ensure_bootstrap_admin(c)
    yield c
    c.close()


def _open_day(conn, *, fond: int = 10_000) -> tuple[int, int]:
    admin = conn.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()["id"]
    day_id = open_cash_day(conn, opened_by=admin, opening_float_fcfa=fond)
    return day_id, admin


def test_apport_augmente_especes_attendues(conn) -> None:
    day_id, admin = _open_day(conn, fond=10_000)
    record_cash_movement(
        conn,
        cash_day_id=day_id,
        kind="apport",
        amount_fcfa=5_000,
        motif="Monnaie pour le change",
        created_by=admin,
    )
    assert expected_cash_fcfa(conn, day_id) == 15_000


def test_depot_et_depense_diminuent_especes_attendues(conn) -> None:
    day_id, admin = _open_day(conn, fond=20_000)
    record_cash_movement(
        conn,
        cash_day_id=day_id,
        kind="depot_banque",
        amount_fcfa=8_000,
        motif="Dépôt Ecobank",
        created_by=admin,
    )
    record_cash_movement(
        conn,
        cash_day_id=day_id,
        kind="depense",
        amount_fcfa=2_000,
        motif="Achat fournitures",
        created_by=admin,
    )
    assert expected_cash_fcfa(conn, day_id) == 10_000


def test_point_inclut_solde_mouvements(conn) -> None:
    day_id, admin = _open_day(conn, fond=10_000)
    record_cash_movement(
        conn,
        cash_day_id=day_id,
        kind="apport",
        amount_fcfa=1_000,
        motif="Apport",
        created_by=admin,
    )
    point = cash_point(conn, day_id)
    assert point["expected_cash_fcfa"] == 11_000
    assert point["movements_net_fcfa"] == 1_000


def test_mouvement_exige_motif_et_montant_positif(conn) -> None:
    day_id, admin = _open_day(conn)
    with pytest.raises(CaisseError):
        record_cash_movement(
            conn,
            cash_day_id=day_id,
            kind="apport",
            amount_fcfa=0,
            motif="x",
            created_by=admin,
        )
    with pytest.raises(CaisseError):
        record_cash_movement(
            conn,
            cash_day_id=day_id,
            kind="apport",
            amount_fcfa=100,
            motif="   ",
            created_by=admin,
        )


def test_mouvement_refuse_journee_fermee(conn) -> None:
    day_id, admin = _open_day(conn, fond=5_000)
    close_cash_day(conn, day_id=day_id, closed_by=admin, counted_cash_fcfa=5_000)
    with pytest.raises(CaisseError):
        record_cash_movement(
            conn,
            cash_day_id=day_id,
            kind="depense",
            amount_fcfa=500,
            motif="Trop tard",
            created_by=admin,
        )


def test_kind_invalide_refuse(conn) -> None:
    day_id, admin = _open_day(conn)
    with pytest.raises(CaisseError):
        record_cash_movement(
            conn,
            cash_day_id=day_id,
            kind="transfert",
            amount_fcfa=100,
            motif="Non",
            created_by=admin,
        )


def test_list_mouvements_ordonnes(conn) -> None:
    day_id, admin = _open_day(conn)
    record_cash_movement(
        conn,
        cash_day_id=day_id,
        kind="apport",
        amount_fcfa=1_000,
        motif="A",
        created_by=admin,
    )
    record_cash_movement(
        conn,
        cash_day_id=day_id,
        kind="depense",
        amount_fcfa=200,
        motif="B",
        created_by=admin,
    )
    rows = list_cash_movements(conn, day_id)
    assert len(rows) == 2
    assert rows[0]["motif"] == "A"
    assert rows[1]["kind"] == "depense"


def test_cloture_ecart_tient_compte_mouvements(conn) -> None:
    day_id, admin = _open_day(conn, fond=10_000)
    record_cash_movement(
        conn,
        cash_day_id=day_id,
        kind="depot_banque",
        amount_fcfa=3_000,
        motif="Banque",
        created_by=admin,
    )
    # Espèces attendues = 7000 ; comptage 6900 → écart -100
    close_cash_day(conn, day_id=day_id, closed_by=admin, counted_cash_fcfa=6_900)
    day = conn.execute("SELECT * FROM cash_days WHERE id = ?", (day_id,)).fetchone()
    assert day["closing_expected_fcfa"] == 7_000
    assert day["closing_variance_fcfa"] == -100

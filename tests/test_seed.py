"""Seed de développement — produits de test (docs/workflow.md)."""

from pathlib import Path

import pytest

from pharmacie.db import connect, init_schema
from pharmacie.seed import seed_dev_data


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "test.sqlite"
    conn = connect(path)
    init_schema(conn)
    conn.close()
    return path


def test_seed_dev_cree_environ_cent_produits(db_path: Path) -> None:
    conn = connect(db_path)
    seed_dev_data(conn)
    products = conn.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"]
    lots = conn.execute("SELECT COUNT(*) AS n FROM lots").fetchone()["n"]
    conn.close()
    assert products >= 100
    assert lots >= 100


def test_seed_permet_recherche_par_nom(db_path: Path) -> None:
    from pharmacie.catalog import list_products

    conn = connect(db_path)
    seed_dev_data(conn)
    hits = list_products(conn, query="Paracétamol")
    conn.close()
    assert len(hits) >= 2
    assert all("paracétamol" in p["label"].lower() for p in hits)


def test_seed_dev_est_idempotent(db_path: Path) -> None:
    conn = connect(db_path)
    seed_dev_data(conn)
    seed_dev_data(conn)
    products = conn.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"]
    # Pas de doublons à chaque appel
    assert products == conn.execute(
        "SELECT COUNT(DISTINCT name || '|' || COALESCE(dosage, '') || '|' || COALESCE(form, '')) AS n FROM products"
    ).fetchone()["n"]
    conn.close()

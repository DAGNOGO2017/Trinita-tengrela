"""Pagination du catalogue — 10 produits par page."""

from pharmacie.app import create_app
from pharmacie.catalog import (
    CATALOGUE_PAGE_SIZE,
    create_product,
    list_products,
    paginate_products,
)
from pharmacie.db import connect


def test_page_size_est_dix() -> None:
    assert CATALOGUE_PAGE_SIZE == 10


def test_paginate_decoupe_par_dix(tmp_path) -> None:
    db = tmp_path / "p.sqlite"
    app = create_app(db_path=db, seed_dev=False, secret_key="t")
    with app.app_context():
        conn = connect(app.config["DB_PATH"])
        for i in range(25):
            create_product(
                conn,
                name=f"Produit {i:02d}",
                dosage="",
                form="",
                sale_price_fcfa=100 + i,
                unit="pièce",
            )
        all_rows = list_products(conn)
        conn.close()

    page1 = paginate_products(all_rows, page=1)
    assert page1["page"] == 1
    assert page1["per_page"] == 10
    assert page1["total"] == 25
    assert page1["total_pages"] == 3
    assert len(page1["items"]) == 10
    assert page1["has_prev"] is False
    assert page1["has_next"] is True

    page2 = paginate_products(all_rows, page=2)
    assert len(page2["items"]) == 10
    assert page2["has_prev"] is True
    assert page2["has_next"] is True
    assert page1["items"][0]["id"] != page2["items"][0]["id"]

    page3 = paginate_products(all_rows, page=3)
    assert len(page3["items"]) == 5
    assert page3["has_next"] is False


def test_paginate_page_invalide_ramenee(tmp_path) -> None:
    rows = [{"id": i} for i in range(12)]
    assert paginate_products(rows, page=0)["page"] == 1
    assert paginate_products(rows, page=99)["page"] == 2
    assert paginate_products([], page=3)["page"] == 1
    assert paginate_products([], page=3)["total_pages"] == 1


def test_catalogue_http_pagination(tmp_path) -> None:
    db = tmp_path / "http.sqlite"
    app = create_app(db_path=db, seed_dev=False, secret_key="t")
    with app.app_context():
        conn = connect(app.config["DB_PATH"])
        for i in range(15):
            create_product(
                conn,
                name=f"Alpha {i:02d}",
                dosage="",
                form="",
                sale_price_fcfa=200,
                unit="pièce",
            )
        conn.close()

    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})

    p1 = client.get("/catalogue")
    assert p1.status_code == 200
    body1 = p1.data.decode("utf-8")
    assert "Alpha 00" in body1 or "Alpha" in body1
    assert 'aria-label="Pagination"' in body1 or "page=2" in body1

    p2 = client.get("/catalogue?page=2")
    assert p2.status_code == 200
    body2 = p2.data.decode("utf-8")
    # Page 2 ne reprend pas toute la page 1
    assert body1 != body2
    assert "page=1" in body2

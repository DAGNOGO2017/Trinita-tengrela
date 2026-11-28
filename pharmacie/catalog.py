"""Catalogue produits et lots (inventaire d'ouverture)."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any

from pharmacie.timeutil import today_abidjan

DEFAULT_UNITS = (
    "comprimé",
    "gélule",
    "plaquette",
    "flacon",
    "tube",
    "ampoule",
    "sachet",
    "pièce",
    "boîte",
)


class CatalogError(ValueError):
    """Erreur métier catalogue / lots."""


def ensure_default_units(conn: sqlite3.Connection) -> None:
    for unit in DEFAULT_UNITS:
        conn.execute("INSERT OR IGNORE INTO units (name) VALUES (?)", (unit,))
    conn.commit()


def list_units(conn: sqlite3.Connection) -> list[str]:
    ensure_default_units(conn)
    rows = conn.execute("SELECT name FROM units ORDER BY name COLLATE NOCASE").fetchall()
    return [r["name"] for r in rows]


def add_unit(conn: sqlite3.Connection, name: str) -> None:
    label = name.strip()
    if not label:
        raise CatalogError("Libellé d'unité requis")
    conn.execute("INSERT OR IGNORE INTO units (name) VALUES (?)", (label,))
    conn.commit()


def _norm_text(value: str | None) -> str:
    return (value or "").strip()


def _require_int_price(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise CatalogError("Le prix de vente doit être un entier en FCFA")
    if value < 0:
        raise CatalogError("Le prix de vente ne peut pas être négatif")
    return value


def _require_positive_qty(quantity: Any) -> int:
    if isinstance(quantity, bool) or not isinstance(quantity, int):
        raise CatalogError("La quantité doit être un entier")
    if quantity <= 0:
        raise CatalogError("La quantité doit être un entier strictement positif")
    return quantity


def create_product(
    conn: sqlite3.Connection,
    *,
    name: str,
    dosage: str,
    form: str,
    sale_price_fcfa: int,
    unit: str,
    min_stock: int | None = None,
) -> int:
    name_n = _norm_text(name)
    if not name_n:
        raise CatalogError("Le nom du produit est requis")
    dosage_n = _norm_text(dosage)
    form_n = _norm_text(form)
    unit_n = _norm_text(unit)
    if not unit_n:
        raise CatalogError("L'unité de vente est requise")
    price = _require_int_price(sale_price_fcfa)
    if min_stock is not None:
        if isinstance(min_stock, bool) or not isinstance(min_stock, int) or min_stock < 0:
            raise CatalogError("Le seuil de réassort doit être un entier ≥ 0")

    ensure_default_units(conn)
    add_unit(conn, unit_n)

    existing = conn.execute(
        """
        SELECT id FROM products
        WHERE name = ?
          AND IFNULL(dosage, '') = ?
          AND IFNULL(form, '') = ?
        """,
        (name_n, dosage_n, form_n),
    ).fetchone()
    if existing:
        raise CatalogError("Une fiche existe déjà pour ce produit (nom, dosage, forme)")

    cur = conn.execute(
        """
        INSERT INTO products (name, dosage, form, sale_price_fcfa, unit, min_stock)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            name_n,
            dosage_n or None,
            form_n or None,
            price,
            unit_n,
            min_stock,
        ),
    )
    conn.commit()
    return int(cur.lastrowid)


def get_product(conn: sqlite3.Connection, product_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None:
        raise CatalogError("Produit introuvable")
    return dict(row)


def update_product(
    conn: sqlite3.Connection,
    product_id: int,
    *,
    sale_price_fcfa: int | None = None,
    min_stock: int | None = ...,  # type: ignore[assignment]
    unit: str | None = None,
) -> None:
    get_product(conn, product_id)
    fields: list[str] = []
    values: list[Any] = []
    if sale_price_fcfa is not None:
        fields.append("sale_price_fcfa = ?")
        values.append(_require_int_price(sale_price_fcfa))
    if unit is not None:
        unit_n = _norm_text(unit)
        if not unit_n:
            raise CatalogError("L'unité de vente est requise")
        add_unit(conn, unit_n)
        fields.append("unit = ?")
        values.append(unit_n)
    if min_stock is not ...:
        if min_stock is not None:
            if isinstance(min_stock, bool) or not isinstance(min_stock, int) or min_stock < 0:
                raise CatalogError("Le seuil de réassort doit être un entier ≥ 0")
        fields.append("min_stock = ?")
        values.append(min_stock)
    if not fields:
        return
    values.append(product_id)
    conn.execute(f"UPDATE products SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()


def deactivate_product(conn: sqlite3.Connection, product_id: int) -> None:
    get_product(conn, product_id)
    conn.execute("UPDATE products SET is_active = 0 WHERE id = ?", (product_id,))
    conn.commit()


def reactivate_product(conn: sqlite3.Connection, product_id: int) -> None:
    get_product(conn, product_id)
    conn.execute("UPDATE products SET is_active = 1 WHERE id = ?", (product_id,))
    conn.commit()


def add_opening_lot(
    conn: sqlite3.Connection,
    *,
    product_id: int,
    lot_number: str,
    expiry_date: date,
    quantity: int,
    purchase_price_pack_fcfa: int | None = None,
    units_per_pack: int | None = None,
) -> int:
    get_product(conn, product_id)
    lot_n = _norm_text(lot_number)
    if not lot_n:
        raise CatalogError("Le numéro de lot est requis")
    qty = _require_positive_qty(quantity)
    if purchase_price_pack_fcfa is not None:
        if (
            isinstance(purchase_price_pack_fcfa, bool)
            or not isinstance(purchase_price_pack_fcfa, int)
            or purchase_price_pack_fcfa < 0
        ):
            raise CatalogError("Le prix d'achat doit être un entier ≥ 0")
    if units_per_pack is not None:
        if (
            isinstance(units_per_pack, bool)
            or not isinstance(units_per_pack, int)
            or units_per_pack <= 0
        ):
            raise CatalogError("Le nombre d'unités par conditionnement doit être > 0")

    dup = conn.execute(
        "SELECT id FROM lots WHERE product_id = ? AND lot_number = ?",
        (product_id, lot_n),
    ).fetchone()
    if dup:
        raise CatalogError("Ce numéro de lot existe déjà pour ce produit")

    cur = conn.execute(
        """
        INSERT INTO lots (
            product_id, lot_number, expiry_date, quantity,
            purchase_price_pack_fcfa, units_per_pack
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            product_id,
            lot_n,
            expiry_date.isoformat(),
            qty,
            purchase_price_pack_fcfa,
            units_per_pack,
        ),
    )
    conn.commit()
    return int(cur.lastrowid)


def list_lots(conn: sqlite3.Connection, product_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM lots
        WHERE product_id = ?
        ORDER BY expiry_date ASC, lot_number ASC
        """,
        (product_id,),
    ).fetchall()
    today = today_abidjan().isoformat()
    result = []
    for row in rows:
        item = dict(row)
        item["is_expired"] = item["expiry_date"] < today
        result.append(item)
    return result


def stock_total(conn: sqlite3.Connection, product_id: int) -> int:
    row = conn.execute(
        "SELECT COALESCE(SUM(quantity), 0) AS n FROM lots WHERE product_id = ?",
        (product_id,),
    ).fetchone()
    return int(row["n"])


def sellable_quantity(conn: sqlite3.Connection, product_id: int) -> int:
    today = today_abidjan().isoformat()
    row = conn.execute(
        """
        SELECT COALESCE(SUM(quantity), 0) AS n FROM lots
        WHERE product_id = ? AND expiry_date >= ? AND quantity > 0
        """,
        (product_id, today),
    ).fetchone()
    return int(row["n"])


def product_label(row: dict[str, Any] | sqlite3.Row) -> str:
    parts = [row["name"]]
    if row["dosage"]:
        parts.append(str(row["dosage"]))
    if row["form"]:
        parts.append(str(row["form"]))
    return " ".join(parts)


CATALOGUE_PAGE_SIZE = 10


def paginate_products(
    items: list[Any],
    *,
    page: int = 1,
    per_page: int = CATALOGUE_PAGE_SIZE,
) -> dict[str, Any]:
    """Découpe une liste catalogue en pages (10 par défaut)."""
    if per_page < 1:
        per_page = CATALOGUE_PAGE_SIZE
    total = len(items)
    total_pages = max(1, (total + per_page - 1) // per_page) if total else 1
    try:
        page_n = int(page)
    except (TypeError, ValueError):
        page_n = 1
    if page_n < 1:
        page_n = 1
    if page_n > total_pages:
        page_n = total_pages
    start = (page_n - 1) * per_page
    slice_items = items[start : start + per_page]
    return {
        "items": slice_items,
        "page": page_n,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "has_prev": page_n > 1,
        "has_next": page_n < total_pages,
    }


def list_products(
    conn: sqlite3.Connection,
    *,
    active_only: bool = False,
    query: str | None = None,
) -> list[dict[str, Any]]:
    sql = "SELECT * FROM products WHERE 1=1"
    params: list[Any] = []
    if active_only:
        sql += " AND is_active = 1"
    if query:
        q = f"%{_norm_text(query)}%"
        sql += " AND (name LIKE ? OR IFNULL(dosage,'') LIKE ? OR IFNULL(form,'') LIKE ?)"
        params.extend([q, q, q])
    sql += " ORDER BY name COLLATE NOCASE, dosage, form"
    rows = conn.execute(sql, params).fetchall()
    today = today_abidjan().isoformat()
    result = []
    for row in rows:
        item = dict(row)
        item["label"] = product_label(item)
        totals = conn.execute(
            """
            SELECT
              COALESCE(SUM(quantity), 0) AS stock_total,
              COALESCE(SUM(CASE WHEN expiry_date >= ? AND quantity > 0 THEN quantity ELSE 0 END), 0)
                AS stock_sellable
            FROM lots WHERE product_id = ?
            """,
            (today, item["id"]),
        ).fetchone()
        item["stock_total"] = int(totals["stock_total"])
        item["stock_sellable"] = int(totals["stock_sellable"])
        result.append(item)
    return result

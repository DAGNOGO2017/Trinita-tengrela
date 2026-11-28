"""Fournisseurs et réceptions (une ligne = un lot)."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from typing import Any

from pharmacie.catalog import get_product
from pharmacie.timeutil import ABIDJAN


class ReceptionError(ValueError):
    """Erreur métier réception / fournisseur."""


def unit_cost_fcfa(
    purchase_price_pack_fcfa: int | None,
    units_per_pack: int | None,
) -> int | None:
    if purchase_price_pack_fcfa is None or units_per_pack is None or units_per_pack <= 0:
        return None
    return int(round(purchase_price_pack_fcfa / units_per_pack))


def create_supplier(
    conn: sqlite3.Connection,
    *,
    name: str,
    phone: str | None,
) -> int:
    name_n = (name or "").strip()
    if not name_n:
        raise ReceptionError("Le nom du fournisseur est requis")
    phone_n = (phone or "").strip() or None
    cur = conn.execute(
        "INSERT INTO suppliers (name, phone) VALUES (?, ?)",
        (name_n, phone_n),
    )
    conn.commit()
    return int(cur.lastrowid)


def list_suppliers(
    conn: sqlite3.Connection,
    *,
    active_only: bool = True,
) -> list[dict[str, Any]]:
    sql = "SELECT * FROM suppliers"
    if active_only:
        sql += " WHERE is_active = 1"
    sql += " ORDER BY name COLLATE NOCASE"
    return [dict(r) for r in conn.execute(sql).fetchall()]


def deactivate_supplier(conn: sqlite3.Connection, supplier_id: int) -> None:
    row = conn.execute("SELECT id FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
    if row is None:
        raise ReceptionError("Fournisseur introuvable")
    conn.execute("UPDATE suppliers SET is_active = 0 WHERE id = ?", (supplier_id,))
    conn.commit()


def _require_positive_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ReceptionError(f"{label} doit être un entier strictement positif")
    return value


def _upsert_lot_add_qty(
    conn: sqlite3.Connection,
    *,
    product_id: int,
    lot_number: str,
    expiry_date: date,
    quantity: int,
    purchase_price_pack_fcfa: int | None,
    units_per_pack: int | None,
) -> int:
    existing = conn.execute(
        "SELECT id, quantity FROM lots WHERE product_id = ? AND lot_number = ?",
        (product_id, lot_number),
    ).fetchone()
    if existing:
        conn.execute(
            """
            UPDATE lots
            SET quantity = quantity + ?,
                expiry_date = ?,
                purchase_price_pack_fcfa = COALESCE(?, purchase_price_pack_fcfa),
                units_per_pack = COALESCE(?, units_per_pack)
            WHERE id = ?
            """,
            (
                quantity,
                expiry_date.isoformat(),
                purchase_price_pack_fcfa,
                units_per_pack,
                existing["id"],
            ),
        )
        return int(existing["id"])
    cur = conn.execute(
        """
        INSERT INTO lots (
            product_id, lot_number, expiry_date, quantity,
            purchase_price_pack_fcfa, units_per_pack
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            product_id,
            lot_number,
            expiry_date.isoformat(),
            quantity,
            purchase_price_pack_fcfa,
            units_per_pack,
        ),
    )
    return int(cur.lastrowid)


def create_reception(
    conn: sqlite3.Connection,
    *,
    supplier_id: int,
    lines: list[dict[str, Any]],
    created_by: int | None = None,
) -> int:
    supplier = conn.execute(
        "SELECT id, is_active FROM suppliers WHERE id = ?",
        (supplier_id,),
    ).fetchone()
    if supplier is None:
        raise ReceptionError("Fournisseur introuvable")
    if not supplier["is_active"]:
        raise ReceptionError("Ce fournisseur est retiré des prochaines réceptions")
    if not lines:
        raise ReceptionError("Au moins une ligne de réception est requise")

    now = datetime.now(ABIDJAN).replace(microsecond=0).isoformat()
    cur = conn.execute(
        """
        INSERT INTO receptions (supplier_id, received_at, created_by)
        VALUES (?, ?, ?)
        """,
        (supplier_id, now, created_by),
    )
    reception_id = int(cur.lastrowid)

    for raw in lines:
        product_id = int(raw["product_id"])
        get_product(conn, product_id)
        lot_number = (raw.get("lot_number") or "").strip()
        if not lot_number:
            raise ReceptionError("Le numéro de lot est requis")
        expiry = raw["expiry_date"]
        if isinstance(expiry, str):
            expiry = date.fromisoformat(expiry)
        if not isinstance(expiry, date):
            raise ReceptionError("Date de péremption invalide")
        quantity = _require_positive_int(raw["quantity"], "La quantité")
        price = raw.get("purchase_price_pack_fcfa")
        if price is not None:
            if isinstance(price, bool) or not isinstance(price, int) or price < 0:
                raise ReceptionError("Le prix d'achat doit être un entier ≥ 0")
        units = raw.get("units_per_pack")
        if units is not None:
            units = _require_positive_int(units, "Les unités par conditionnement")

        lot_id = _upsert_lot_add_qty(
            conn,
            product_id=product_id,
            lot_number=lot_number,
            expiry_date=expiry,
            quantity=quantity,
            purchase_price_pack_fcfa=price,
            units_per_pack=units,
        )
        conn.execute(
            """
            INSERT INTO reception_lines (
                reception_id, product_id, lot_id, lot_number, expiry_date,
                quantity, purchase_price_pack_fcfa, units_per_pack
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                reception_id,
                product_id,
                lot_id,
                lot_number,
                expiry.isoformat(),
                quantity,
                price,
                units,
            ),
        )

    conn.commit()
    return reception_id


def list_receptions(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT r.*, s.name AS supplier_name
        FROM receptions r
        JOIN suppliers s ON s.id = r.supplier_id
        ORDER BY r.received_at DESC, r.id DESC
        """
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["cancelled"] = item["cancelled_at"] is not None
        lines = conn.execute(
            """
            SELECT rl.*, p.name, p.dosage, p.form, p.unit
            FROM reception_lines rl
            JOIN products p ON p.id = rl.product_id
            WHERE rl.reception_id = ?
            ORDER BY rl.id
            """,
            (item["id"],),
        ).fetchall()
        item["lines"] = []
        for line in lines:
            ld = dict(line)
            ld["unit_cost_fcfa"] = unit_cost_fcfa(
                ld["purchase_price_pack_fcfa"],
                ld["units_per_pack"],
            )
            from pharmacie.catalog import product_label

            ld["product_label"] = product_label(ld)
            item["lines"].append(ld)
        result.append(item)
    return result


def cancel_reception(conn: sqlite3.Connection, reception_id: int) -> None:
    rec = conn.execute(
        "SELECT * FROM receptions WHERE id = ?",
        (reception_id,),
    ).fetchone()
    if rec is None:
        raise ReceptionError("Réception introuvable")
    if rec["cancelled_at"] is not None:
        raise ReceptionError("Cette réception est déjà annulée")

    lines = conn.execute(
        "SELECT * FROM reception_lines WHERE reception_id = ?",
        (reception_id,),
    ).fetchall()
    for line in lines:
        lot = conn.execute(
            "SELECT id, quantity FROM lots WHERE id = ?",
            (line["lot_id"],),
        ).fetchone()
        if lot is None or lot["quantity"] < line["quantity"]:
            raise ReceptionError(
                "Annulation impossible : des unités de ces lots ont déjà été sorties"
            )

    for line in lines:
        conn.execute(
            "UPDATE lots SET quantity = quantity - ? WHERE id = ?",
            (line["quantity"], line["lot_id"]),
        )

    now = datetime.now(ABIDJAN).replace(microsecond=0).isoformat()
    conn.execute(
        "UPDATE receptions SET cancelled_at = ? WHERE id = ?",
        (now, reception_id),
    )
    conn.commit()

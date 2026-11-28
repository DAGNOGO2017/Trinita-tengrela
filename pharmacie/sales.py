"""Ventes au comptoir — FEFO, paiement immédiat, annulation ticket entier."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from typing import Any

from pharmacie.caisse import get_open_cash_day
from pharmacie.catalog import get_product, product_label
from pharmacie.timeutil import ABIDJAN, today_abidjan

PAYMENT_METHODS = (
    "especes",
    "orange_money",
    "mtn_momo",
    "moov_money",
    "wave",
)

PAYMENT_LABELS = {
    "especes": "Espèces",
    "orange_money": "Orange Money",
    "mtn_momo": "MTN MoMo",
    "moov_money": "Moov Money",
    "wave": "Wave",
}


class SaleError(ValueError):
    """Erreur métier vente."""


def allocate_fefo(
    conn: sqlite3.Connection,
    product_id: int,
    quantity: int,
) -> list[dict[str, Any]]:
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
        raise SaleError("La quantité doit être un entier strictement positif")
    today = today_abidjan().isoformat()
    lots = conn.execute(
        """
        SELECT id, lot_number, expiry_date, quantity
        FROM lots
        WHERE product_id = ? AND expiry_date >= ? AND quantity > 0
        ORDER BY expiry_date ASC, id ASC
        """,
        (product_id, today),
    ).fetchall()
    remaining = quantity
    alloc: list[dict[str, Any]] = []
    for lot in lots:
        if remaining <= 0:
            break
        take = min(int(lot["quantity"]), remaining)
        alloc.append(
            {
                "lot_id": lot["id"],
                "lot_number": lot["lot_number"],
                "expiry_date": lot["expiry_date"],
                "quantity": take,
            }
        )
        remaining -= take
    if remaining > 0:
        raise SaleError("Stock insuffisant pour ce produit")
    return alloc


def preview_fefo(
    conn: sqlite3.Connection,
    lines: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Calcule les lots FEFO sans écrire."""
    out = []
    for line in lines:
        pid = int(line["product_id"])
        qty = int(line["quantity"])
        product = get_product(conn, pid)
        if not product["is_active"]:
            raise SaleError("Produit retiré du comptoir")
        if product["sale_price_fcfa"] <= 0:
            raise SaleError("Produit sans prix de vente")
        alloc = allocate_fefo(conn, pid, qty)
        out.append(
            {
                "product_id": pid,
                "label": product_label(product),
                "unit_price_fcfa": product["sale_price_fcfa"],
                "quantity": qty,
                "line_total_fcfa": product["sale_price_fcfa"] * qty,
                "allocations": alloc,
            }
        )
    return out


def _merge_lines(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[int, int] = {}
    for line in lines:
        pid = int(line["product_id"])
        qty = int(line["quantity"])
        if qty <= 0:
            raise SaleError("La quantité doit être un entier strictement positif")
        merged[pid] = merged.get(pid, 0) + qty
    return [{"product_id": pid, "quantity": qty} for pid, qty in merged.items()]


def validate_sale(
    conn: sqlite3.Connection,
    *,
    seller_id: int,
    seller_username: str,
    lines: list[dict[str, Any]],
    payments: dict[str, int],
    client_name: str | None = None,
    momo_ref: str | None = None,
) -> int:
    day = get_open_cash_day(conn)
    if day is None:
        raise SaleError("Vente impossible — journée de caisse fermée")
    if not lines:
        raise SaleError("Le ticket est vide")

    merged = _merge_lines(lines)
    preview = preview_fefo(conn, merged)
    total = sum(p["line_total_fcfa"] for p in preview)

    pay_total = 0
    clean_payments: list[tuple[str, int]] = []
    for method, amount in payments.items():
        if method not in PAYMENT_METHODS:
            raise SaleError("Moyen de paiement inconnu")
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            raise SaleError("Montant de paiement invalide")
        if amount == 0:
            continue
        pay_total += amount
        clean_payments.append((method, amount))
    if pay_total != total:
        raise SaleError("Le total doit être couvert exactement par les paiements")
    if not clean_payments:
        raise SaleError("Au moins un paiement est requis")

    now = datetime.now(ABIDJAN).replace(microsecond=0).isoformat()
    client = (client_name or "").strip() or None
    ref = (momo_ref or "").strip() or None

    try:
        cur = conn.execute(
            """
            INSERT INTO sales (
                cash_day_id, sold_at, seller_id, seller_username,
                client_name, total_fcfa, status, momo_ref
            ) VALUES (?, ?, ?, ?, ?, ?, 'validated', ?)
            """,
            (day["id"], now, seller_id, seller_username, client, total, ref),
        )
        sale_id = int(cur.lastrowid)

        for item in preview:
            product = get_product(conn, item["product_id"])
            line_cur = conn.execute(
                """
                INSERT INTO sale_lines (
                    sale_id, product_id, product_name, dosage, form, unit,
                    unit_price_fcfa, quantity, line_total_fcfa
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sale_id,
                    item["product_id"],
                    product["name"],
                    product["dosage"],
                    product["form"],
                    product["unit"],
                    item["unit_price_fcfa"],
                    item["quantity"],
                    item["line_total_fcfa"],
                ),
            )
            line_id = int(line_cur.lastrowid)
            for alloc in item["allocations"]:
                # Verrouillage optimiste : UPDATE ... WHERE quantity >= take
                updated = conn.execute(
                    """
                    UPDATE lots SET quantity = quantity - ?
                    WHERE id = ? AND quantity >= ?
                    """,
                    (alloc["quantity"], alloc["lot_id"], alloc["quantity"]),
                )
                if updated.rowcount != 1:
                    raise SaleError("Stock insuffisant (concurrence ou rupture)")
                conn.execute(
                    """
                    INSERT INTO sale_lot_allocations (
                        sale_line_id, lot_id, lot_number, expiry_date, quantity
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        line_id,
                        alloc["lot_id"],
                        alloc["lot_number"],
                        alloc["expiry_date"],
                        alloc["quantity"],
                    ),
                )

        for method, amount in clean_payments:
            conn.execute(
                """
                INSERT INTO sale_payments (sale_id, method, amount_fcfa)
                VALUES (?, ?, ?)
                """,
                (sale_id, method, amount),
            )

        conn.commit()
        return sale_id
    except Exception:
        conn.rollback()
        raise


def get_sale(conn: sqlite3.Connection, sale_id: int) -> dict[str, Any]:
    sale = conn.execute("SELECT * FROM sales WHERE id = ?", (sale_id,)).fetchone()
    if sale is None:
        raise SaleError("Vente introuvable")
    item = dict(sale)
    lines = conn.execute(
        "SELECT * FROM sale_lines WHERE sale_id = ? ORDER BY id",
        (sale_id,),
    ).fetchall()
    item["lines"] = []
    for line in lines:
        ld = dict(line)
        ld["label"] = product_label(
            {"name": ld["product_name"], "dosage": ld["dosage"], "form": ld["form"]}
        )
        ld["allocations"] = [
            dict(a)
            for a in conn.execute(
                """
                SELECT * FROM sale_lot_allocations
                WHERE sale_line_id = ? ORDER BY id
                """,
                (ld["id"],),
            ).fetchall()
        ]
        item["lines"].append(ld)
    item["payments"] = [
        dict(p)
        for p in conn.execute(
            "SELECT * FROM sale_payments WHERE sale_id = ? ORDER BY id",
            (sale_id,),
        ).fetchall()
    ]
    return item


def list_sales_for_day(
    conn: sqlite3.Connection,
    cash_day_id: int,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM sales
        WHERE cash_day_id = ?
        ORDER BY sold_at DESC, id DESC
        """,
        (cash_day_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def list_sales_history(
    conn: sqlite3.Connection,
    *,
    limit: int = 500,
) -> list[dict[str, Any]]:
    """Tous les tickets (gestionnaire) — plus récents d'abord."""
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        limit = 500
    rows = conn.execute(
        """
        SELECT * FROM sales
        ORDER BY sold_at DESC, id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


VENDEUR_CANCEL_WINDOW_MINUTES = 30


def _parse_sold_at(sold_at: str) -> datetime:
    dt = datetime.fromisoformat(sold_at)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ABIDJAN)
    return dt.astimezone(ABIDJAN)


def vendeur_peut_annuler(
    sale: dict[str, Any],
    *,
    now: datetime | None = None,
) -> bool:
    """Vendeur classique : uniquement si validé et dans les 30 minutes."""
    if sale.get("status") != "validated":
        return False
    current = now or datetime.now(ABIDJAN)
    if current.tzinfo is None:
        current = current.replace(tzinfo=ABIDJAN)
    else:
        current = current.astimezone(ABIDJAN)
    sold = _parse_sold_at(str(sale["sold_at"]))
    return current <= sold + timedelta(minutes=VENDEUR_CANCEL_WINDOW_MINUTES)


def cancel_sale(
    conn: sqlite3.Connection,
    sale_id: int,
    *,
    cancelled_by: int,
    is_gestionnaire: bool,
    now: datetime | None = None,
) -> None:
    sale = conn.execute("SELECT * FROM sales WHERE id = ?", (sale_id,)).fetchone()
    if sale is None:
        raise SaleError("Vente introuvable")
    if sale["status"] != "validated":
        raise SaleError("Cette vente n'est pas annulable")

    day = conn.execute(
        "SELECT * FROM cash_days WHERE id = ?",
        (sale["cash_day_id"],),
    ).fetchone()
    if day is None:
        raise SaleError("Journée de caisse introuvable")
    if day["closed_at"] is not None and not is_gestionnaire:
        raise SaleError("Après clôture, seul le gestionnaire peut annuler")
    if not is_gestionnaire and not vendeur_peut_annuler(dict(sale), now=now):
        raise SaleError(
            "Au-delà de 30 minutes, seul le gestionnaire peut annuler ce ticket"
        )

    allocs = conn.execute(
        """
        SELECT a.lot_id, a.quantity
        FROM sale_lot_allocations a
        JOIN sale_lines l ON l.id = a.sale_line_id
        WHERE l.sale_id = ?
        """,
        (sale_id,),
    ).fetchall()

    try:
        for alloc in allocs:
            conn.execute(
                "UPDATE lots SET quantity = quantity + ? WHERE id = ?",
                (alloc["quantity"], alloc["lot_id"]),
            )
        now = datetime.now(ABIDJAN).replace(microsecond=0).isoformat()
        conn.execute(
            """
            UPDATE sales
            SET status = 'cancelled', cancelled_at = ?, cancelled_by = ?
            WHERE id = ?
            """,
            (now, cancelled_by, sale_id),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def format_fefo_preview(allocations: list[dict[str, Any]]) -> str:
    parts = []
    for i, a in enumerate(allocations):
        bit = f"{a['lot_number']} (×{a['quantity']}, exp. {a['expiry_date']})"
        if i == 0:
            parts.append(bit)
        else:
            parts.append(f"puis {a['lot_number']}")
    if not parts:
        return ""
    # richer first segment already has detail; simplify rest
    if len(allocations) == 1:
        a = allocations[0]
        return f"Lots FEFO : {a['lot_number']} (×{a['quantity']}, exp. {a['expiry_date']})"
    first = allocations[0]
    rest = ", ".join(a["lot_number"] for a in allocations[1:])
    return (
        f"Lots FEFO : {first['lot_number']} (×{first['quantity']}, "
        f"exp. {first['expiry_date']}) puis {rest}"
    )

"""Ajustements de stock et alertes (péremption / réassort)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from typing import Any

from pharmacie.catalog import product_label
from pharmacie.timeutil import ABIDJAN, today_abidjan

MOTIFS = (
    "perte",
    "casse",
    "peremption",
    "correction_inventaire",
    "retour_fournisseur",
)

MOTIF_LABELS = {
    "perte": "Perte",
    "casse": "Casse",
    "peremption": "Péremption",
    "correction_inventaire": "Correction inventaire",
    "retour_fournisseur": "Retour fournisseur",
}


class AdjustmentError(ValueError):
    """Erreur métier ajustement."""


def get_expiry_alert_days(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT value FROM settings WHERE key = 'expiry_alert_days'"
    ).fetchone()
    return int(row["value"]) if row else 90


def set_expiry_alert_days(conn: sqlite3.Connection, days: int) -> None:
    if not isinstance(days, int) or isinstance(days, bool) or days < 1:
        raise AdjustmentError("Le seuil de péremption doit être un entier ≥ 1")
    conn.execute(
        """
        INSERT INTO settings (key, value) VALUES ('expiry_alert_days', ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (str(days),),
    )
    conn.commit()


def _get_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute(
        "SELECT value FROM settings WHERE key = ?",
        (key,),
    ).fetchone()
    return str(row["value"]) if row else default


def _set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        """
        INSERT INTO settings (key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (key, value),
    )


def get_clinic_phone(conn: sqlite3.Connection) -> str:
    return _get_setting(conn, "clinic_phone").strip()


def get_clinic_address(conn: sqlite3.Connection) -> str:
    return _get_setting(conn, "clinic_address").strip()


def set_clinic_contact(
    conn: sqlite3.Connection,
    *,
    phone: str,
    address: str,
) -> None:
    """Téléphone / adresse optionnels affichés sur le reçu."""
    _set_setting(conn, "clinic_phone", (phone or "").strip())
    _set_setting(conn, "clinic_address", (address or "").strip())
    conn.commit()


def adjust_lot_by_count(
    conn: sqlite3.Connection,
    *,
    lot_id: int,
    counted_quantity: int,
    motif: str,
    created_by: int,
    note: str | None = None,
) -> dict[str, Any]:
    if motif not in MOTIFS:
        raise AdjustmentError("Motif d'ajustement invalide")
    if (
        isinstance(counted_quantity, bool)
        or not isinstance(counted_quantity, int)
        or counted_quantity < 0
    ):
        raise AdjustmentError("La quantité comptée doit être un entier ≥ 0")

    lot = conn.execute("SELECT * FROM lots WHERE id = ?", (lot_id,)).fetchone()
    if lot is None:
        raise AdjustmentError("Lot introuvable")

    before = int(lot["quantity"])
    delta = counted_quantity - before
    now = datetime.now(ABIDJAN).replace(microsecond=0).isoformat()

    conn.execute("UPDATE lots SET quantity = ? WHERE id = ?", (counted_quantity, lot_id))
    cur = conn.execute(
        """
        INSERT INTO stock_adjustments (
            lot_id, product_id, motif, quantity_before, quantity_counted,
            delta, created_at, created_by, note
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            lot_id,
            lot["product_id"],
            motif,
            before,
            counted_quantity,
            delta,
            now,
            created_by,
            (note or "").strip() or None,
        ),
    )
    conn.commit()
    return {
        "id": int(cur.lastrowid),
        "lot_id": lot_id,
        "product_id": lot["product_id"],
        "motif": motif,
        "quantity_before": before,
        "quantity_counted": counted_quantity,
        "delta": delta,
    }


def list_adjustments(conn: sqlite3.Connection, limit: int = 50) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT a.*, p.name, p.dosage, p.form, l.lot_number, l.expiry_date
        FROM stock_adjustments a
        JOIN products p ON p.id = a.product_id
        JOIN lots l ON l.id = a.lot_id
        ORDER BY a.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        item["product_label"] = product_label(item)
        item["motif_label"] = MOTIF_LABELS.get(item["motif"], item["motif"])
        out.append(item)
    return out


def list_lots_for_adjustment(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    today = today_abidjan().isoformat()
    rows = conn.execute(
        """
        SELECT l.*, p.name, p.dosage, p.form, p.unit
        FROM lots l
        JOIN products p ON p.id = l.product_id
        WHERE l.quantity > 0 OR l.expiry_date < ?
        ORDER BY p.name COLLATE NOCASE, l.expiry_date
        """,
        (today,),
    ).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        item["product_label"] = product_label(item)
        item["is_expired"] = item["expiry_date"] < today
        out.append(item)
    return out


def list_stock_alerts(conn: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    today = today_abidjan()
    alert_days = get_expiry_alert_days(conn)
    horizon = (today + timedelta(days=alert_days)).isoformat()
    today_s = today.isoformat()

    expired_rows = conn.execute(
        """
        SELECT l.*, p.name, p.dosage, p.form, p.unit, p.min_stock
        FROM lots l
        JOIN products p ON p.id = l.product_id
        WHERE l.expiry_date < ? AND l.quantity > 0
        ORDER BY l.expiry_date ASC
        """,
        (today_s,),
    ).fetchall()

    near_rows = conn.execute(
        """
        SELECT l.*, p.name, p.dosage, p.form, p.unit, p.min_stock
        FROM lots l
        JOIN products p ON p.id = l.product_id
        WHERE l.expiry_date >= ? AND l.expiry_date <= ? AND l.quantity > 0
        ORDER BY l.expiry_date ASC
        """,
        (today_s, horizon),
    ).fetchall()

    restock_rows = conn.execute(
        """
        SELECT p.*,
               COALESCE(SUM(CASE WHEN l.expiry_date >= ? AND l.quantity > 0
                                 THEN l.quantity ELSE 0 END), 0) AS stock_sellable
        FROM products p
        LEFT JOIN lots l ON l.product_id = p.id
        WHERE p.is_active = 1 AND p.min_stock IS NOT NULL
        GROUP BY p.id
        HAVING stock_sellable <= p.min_stock
        ORDER BY p.name COLLATE NOCASE
        """,
        (today_s,),
    ).fetchall()

    def enrich_lot(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["product_label"] = product_label(item)
        return item

    return {
        "expired": [enrich_lot(r) for r in expired_rows],
        "near_expiry": [enrich_lot(r) for r in near_rows],
        "restock": [
            {
                **dict(r),
                "product_id": r["id"],
                "label": product_label(dict(r)),
                "stock_sellable": int(r["stock_sellable"]),
            }
            for r in restock_rows
        ],
        "alert_days": alert_days,
    }

"""Journée de caisse (une seule caisse pharmacie)."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from typing import Any

from pharmacie.notices import record_notice
from pharmacie.timeutil import ABIDJAN


class CaisseError(ValueError):
    """Erreur métier caisse."""


def get_open_cash_day(conn: sqlite3.Connection) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT * FROM cash_days
        WHERE closed_at IS NULL
        ORDER BY id DESC LIMIT 1
        """
    ).fetchone()
    return dict(row) if row else None


def get_last_cash_day(conn: sqlite3.Connection) -> dict[str, Any] | None:
    """Dernière journée (ouverte ou clôturée) — pour tickets / annulation gestionnaire."""
    row = conn.execute(
        "SELECT * FROM cash_days ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return dict(row) if row else None


def open_cash_day(
    conn: sqlite3.Connection,
    *,
    opened_by: int,
    opening_float_fcfa: int,
) -> int:
    if get_open_cash_day(conn) is not None:
        raise CaisseError("Une journée de caisse est déjà ouverte")
    if isinstance(opening_float_fcfa, bool) or not isinstance(opening_float_fcfa, int):
        raise CaisseError("Le fond de caisse doit être un entier")
    if opening_float_fcfa < 0:
        raise CaisseError("Le fond de caisse ne peut pas être négatif")
    now = datetime.now(ABIDJAN).replace(microsecond=0).isoformat()
    cur = conn.execute(
        """
        INSERT INTO cash_days (opened_at, opened_by, opening_float_fcfa)
        VALUES (?, ?, ?)
        """,
        (now, opened_by, opening_float_fcfa),
    )
    day_id = int(cur.lastrowid)
    record_notice(
        conn,
        kind="caisse_ouverte",
        actor_user_id=opened_by,
        cash_day_id=day_id,
        created_at=now,
    )
    conn.commit()
    return day_id


def close_cash_day(
    conn: sqlite3.Connection,
    *,
    day_id: int,
    closed_by: int,
    counted_cash_fcfa: int,
) -> None:
    day = conn.execute("SELECT * FROM cash_days WHERE id = ?", (day_id,)).fetchone()
    if day is None:
        raise CaisseError("Journée introuvable")
    if day["closed_at"] is not None:
        raise CaisseError("Cette journée est déjà clôturée")
    if isinstance(counted_cash_fcfa, bool) or not isinstance(counted_cash_fcfa, int):
        raise CaisseError("Le comptage doit être un entier")
    if counted_cash_fcfa < 0:
        raise CaisseError("Le comptage ne peut pas être négatif")

    expected = expected_cash_fcfa(conn, day_id)
    variance = counted_cash_fcfa - expected
    now = datetime.now(ABIDJAN).replace(microsecond=0).isoformat()
    conn.execute(
        """
        UPDATE cash_days
        SET closed_at = ?, closed_by = ?,
            closing_count_fcfa = ?, closing_expected_fcfa = ?, closing_variance_fcfa = ?
        WHERE id = ?
        """,
        (now, closed_by, counted_cash_fcfa, expected, variance, day_id),
    )
    record_notice(
        conn,
        kind="caisse_fermee",
        actor_user_id=closed_by,
        cash_day_id=day_id,
        created_at=now,
    )
    conn.commit()


MOVEMENT_KINDS = ("apport", "depot_banque", "depense")
MOVEMENT_SIGN = {"apport": 1, "depot_banque": -1, "depense": -1}


def movements_net_fcfa(conn: sqlite3.Connection, day_id: int) -> int:
    """Solde net des mouvements hors ventes (apport +, dépôt/dépense −)."""
    rows = conn.execute(
        """
        SELECT kind, COALESCE(SUM(amount_fcfa), 0) AS n
        FROM cash_movements
        WHERE cash_day_id = ?
        GROUP BY kind
        """,
        (day_id,),
    ).fetchall()
    net = 0
    for row in rows:
        net += MOVEMENT_SIGN[row["kind"]] * int(row["n"])
    return net


def record_cash_movement(
    conn: sqlite3.Connection,
    *,
    cash_day_id: int,
    kind: str,
    amount_fcfa: int,
    motif: str,
    created_by: int,
) -> int:
    if kind not in MOVEMENT_KINDS:
        raise CaisseError("Type de mouvement inconnu")
    if isinstance(amount_fcfa, bool) or not isinstance(amount_fcfa, int):
        raise CaisseError("Le montant doit être un entier")
    if amount_fcfa <= 0:
        raise CaisseError("Le montant doit être strictement positif")
    motif_clean = (motif or "").strip()
    if not motif_clean:
        raise CaisseError("Le motif est obligatoire")

    day = conn.execute(
        "SELECT closed_at FROM cash_days WHERE id = ?",
        (cash_day_id,),
    ).fetchone()
    if day is None:
        raise CaisseError("Journée introuvable")
    if day["closed_at"] is not None:
        raise CaisseError("Impossible d’enregistrer un mouvement sur une journée clôturée")

    now = datetime.now(ABIDJAN).replace(microsecond=0).isoformat()
    cur = conn.execute(
        """
        INSERT INTO cash_movements
            (cash_day_id, kind, amount_fcfa, motif, created_at, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (cash_day_id, kind, amount_fcfa, motif_clean, now, created_by),
    )
    conn.commit()
    return int(cur.lastrowid)


def list_cash_movements(
    conn: sqlite3.Connection, day_id: int
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM cash_movements
        WHERE cash_day_id = ?
        ORDER BY id ASC
        """,
        (day_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def expected_cash_fcfa(conn: sqlite3.Connection, day_id: int) -> int:
    """Espèces attendues : fond + espèces ventes − annulations ± mouvements hors ventes."""
    day = conn.execute(
        "SELECT opening_float_fcfa FROM cash_days WHERE id = ?",
        (day_id,),
    ).fetchone()
    if day is None:
        raise CaisseError("Journée introuvable")
    fond = int(day["opening_float_fcfa"])

    # Uniquement les ventes encore validées (une annulation retire automatiquement le montant).
    encaisse = conn.execute(
        """
        SELECT COALESCE(SUM(p.amount_fcfa), 0) AS n
        FROM sale_payments p
        JOIN sales s ON s.id = p.sale_id
        WHERE s.cash_day_id = ? AND s.status = 'validated' AND p.method = 'especes'
        """,
        (day_id,),
    ).fetchone()["n"]

    return fond + int(encaisse) + movements_net_fcfa(conn, day_id)


def cash_point(conn: sqlite3.Connection, day_id: int) -> dict[str, Any]:
    methods = ("especes", "orange_money", "mtn_momo", "moov_money", "wave")
    by_method = {m: 0 for m in methods}
    rows = conn.execute(
        """
        SELECT p.method, COALESCE(SUM(p.amount_fcfa), 0) AS n
        FROM sale_payments p
        JOIN sales s ON s.id = p.sale_id
        WHERE s.cash_day_id = ? AND s.status = 'validated'
        GROUP BY p.method
        """,
        (day_id,),
    ).fetchall()
    for row in rows:
        by_method[row["method"]] = int(row["n"])

    total = sum(by_method.values())
    return {
        "by_method": by_method,
        "total_sales_fcfa": total,
        "movements_net_fcfa": movements_net_fcfa(conn, day_id),
        "expected_cash_fcfa": expected_cash_fcfa(conn, day_id),
    }


def list_cash_day_dates(conn: sqlite3.Connection) -> list[str]:
    """Dates (AAAA-MM-JJ, fuseau Abidjan) des journées, plus récentes d'abord."""
    rows = conn.execute(
        """
        SELECT DISTINCT substr(opened_at, 1, 10) AS d
        FROM cash_days
        ORDER BY d DESC
        """
    ).fetchall()
    return [str(r["d"]) for r in rows]


def find_cash_day_for_date(
    conn: sqlite3.Connection, on_date: date
) -> dict[str, Any] | None:
    """Journée dont l'ouverture tombe ce jour civil (Abidjan). Si plusieurs, la plus récente."""
    key = on_date.isoformat()
    row = conn.execute(
        """
        SELECT * FROM cash_days
        WHERE substr(opened_at, 1, 10) = ?
        ORDER BY id DESC
        LIMIT 1
        """,
        (key,),
    ).fetchone()
    return dict(row) if row else None


def day_report(conn: sqlite3.Connection, day_id: int) -> dict[str, Any]:
    """Synthèse d'une journée : ventes, caisse, déclaration de clôture, tickets."""
    day = conn.execute("SELECT * FROM cash_days WHERE id = ?", (day_id,)).fetchone()
    if day is None:
        raise CaisseError("Journée introuvable")

    point = cash_point(conn, day_id)
    counts = conn.execute(
        """
        SELECT
          COALESCE(SUM(CASE WHEN status = 'validated' THEN 1 ELSE 0 END), 0) AS validated,
          COALESCE(SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END), 0) AS cancelled
        FROM sales
        WHERE cash_day_id = ?
        """,
        (day_id,),
    ).fetchone()

    opener = conn.execute(
        "SELECT username FROM users WHERE id = ?",
        (day["opened_by"],),
    ).fetchone()
    closer = None
    if day["closed_by"] is not None:
        closer = conn.execute(
            "SELECT username FROM users WHERE id = ?",
            (day["closed_by"],),
        ).fetchone()

    movements = list_cash_movements(conn, day_id)
    status = "cloturee" if day["closed_at"] is not None else "ouverte"

    return {
        "cash_day_id": day_id,
        "status": status,
        "opened_at": day["opened_at"],
        "closed_at": day["closed_at"],
        "opened_by_username": opener["username"] if opener else "—",
        "closed_by_username": closer["username"] if closer else None,
        "opening_float_fcfa": int(day["opening_float_fcfa"]),
        "closing_count_fcfa": (
            int(day["closing_count_fcfa"])
            if day["closing_count_fcfa"] is not None
            else None
        ),
        "closing_expected_fcfa": (
            int(day["closing_expected_fcfa"])
            if day["closing_expected_fcfa"] is not None
            else None
        ),
        "closing_variance_fcfa": (
            int(day["closing_variance_fcfa"])
            if day["closing_variance_fcfa"] is not None
            else None
        ),
        "by_method": point["by_method"],
        "total_sales_fcfa": point["total_sales_fcfa"],
        "movements_net_fcfa": point["movements_net_fcfa"],
        "expected_cash_fcfa": point["expected_cash_fcfa"],
        "tickets_validated": int(counts["validated"]),
        "tickets_cancelled": int(counts["cancelled"]),
        "movements": movements,
        "report_date": str(day["opened_at"])[:10],
    }

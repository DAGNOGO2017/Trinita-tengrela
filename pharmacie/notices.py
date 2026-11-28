"""Notifications destinées aux gestionnaires."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any

from pharmacie.auth import user_has_role
from pharmacie.timeutil import ABIDJAN

NOTICE_MESSAGES = {
    "caisse_ouverte": "{name} a ouvert la caisse.",
    "caisse_fermee": "{name} a fermé la caisse.",
}


def record_notice(
    conn: sqlite3.Connection,
    *,
    kind: str,
    actor_user_id: int,
    cash_day_id: int,
    created_at: str,
) -> None:
    if kind not in NOTICE_MESSAGES:
        raise ValueError(f"Type de notification inconnu : {kind}")
    row = conn.execute(
        "SELECT username FROM users WHERE id = ?",
        (actor_user_id,),
    ).fetchone()
    username = row["username"] if row else "—"
    conn.execute(
        """
        INSERT INTO manager_notices
            (kind, actor_user_id, actor_username, cash_day_id, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (kind, actor_user_id, username, cash_day_id, created_at),
    )


def _is_gestionnaire(conn: sqlite3.Connection, user_id: int) -> bool:
    roles = [
        row["role"]
        for row in conn.execute(
            "SELECT role FROM user_roles WHERE user_id = ?",
            (user_id,),
        ).fetchall()
    ]
    return user_has_role({"roles": roles}, "gestionnaire")


def list_unread_notices(
    conn: sqlite3.Connection, user_id: int
) -> list[dict[str, Any]]:
    if not _is_gestionnaire(conn, user_id):
        return []
    rows = conn.execute(
        """
        SELECT n.id, n.kind, n.actor_username, n.created_at
        FROM manager_notices n
        WHERE NOT EXISTS (
            SELECT 1 FROM manager_notice_reads r
            WHERE r.notice_id = n.id AND r.user_id = ?
        )
        ORDER BY n.id DESC
        """,
        (user_id,),
    ).fetchall()
    notices = []
    for row in rows:
        template = NOTICE_MESSAGES[row["kind"]]
        notices.append(
            {
                "id": int(row["id"]),
                "kind": row["kind"],
                "message": template.format(name=row["actor_username"]),
                "created_at": row["created_at"],
            }
        )
    return notices


def mark_notice_read(
    conn: sqlite3.Connection, *, notice_id: int, user_id: int
) -> None:
    if not _is_gestionnaire(conn, user_id):
        return
    now = datetime.now(ABIDJAN).replace(microsecond=0).isoformat()
    conn.execute(
        """
        INSERT OR IGNORE INTO manager_notice_reads (notice_id, user_id, read_at)
        VALUES (?, ?, ?)
        """,
        (notice_id, user_id, now),
    )
    conn.commit()

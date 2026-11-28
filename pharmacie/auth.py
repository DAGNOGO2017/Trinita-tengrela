"""Comptes et authentification (empreintes, rôles cumulables)."""

from __future__ import annotations

import sqlite3
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

VALID_ROLES = frozenset({"vendeur", "gestionnaire"})
VALID_THEMES = frozenset({"clair", "sombre"})
DEFAULT_THEME = "clair"


class AuthError(ValueError):
    """Erreur métier comptes / authentification."""


def create_user(
    conn: sqlite3.Connection,
    *,
    username: str,
    password: str,
    roles: list[str],
) -> int:
    username = username.strip()
    if not username:
        raise AuthError("Nom d'utilisateur requis")
    if not password:
        raise AuthError("Mot de passe requis")
    role_set = set(roles)
    if not role_set or not role_set.issubset(VALID_ROLES):
        raise AuthError("Rôles invalides")

    existing = conn.execute(
        "SELECT id FROM users WHERE username = ? COLLATE NOCASE",
        (username,),
    ).fetchone()
    if existing is not None:
        raise AuthError("Ce nom d'utilisateur existe déjà")

    password_hash = generate_password_hash(password)
    cur = conn.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        (username, password_hash),
    )
    user_id = int(cur.lastrowid)
    for role in sorted(role_set):
        conn.execute(
            "INSERT INTO user_roles (user_id, role) VALUES (?, ?)",
            (user_id, role),
        )
    conn.commit()
    return user_id


def list_users(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, username, is_active, created_at
        FROM users
        ORDER BY username COLLATE NOCASE
        """
    ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        out.append(
            {
                "id": row["id"],
                "username": row["username"],
                "is_active": bool(row["is_active"]),
                "created_at": row["created_at"],
                "roles": _roles_for(conn, row["id"]),
            }
        )
    return out


def reset_password(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    new_password: str,
) -> None:
    if not new_password:
        raise AuthError("Mot de passe requis")
    row = conn.execute(
        "SELECT id FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        raise AuthError("Utilisateur introuvable")
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (generate_password_hash(new_password), user_id),
    )
    conn.commit()


def set_user_active(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    active: bool,
) -> None:
    row = conn.execute(
        "SELECT id FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        raise AuthError("Utilisateur introuvable")
    conn.execute(
        "UPDATE users SET is_active = ? WHERE id = ?",
        (1 if active else 0, user_id),
    )
    conn.commit()


def _roles_for(conn: sqlite3.Connection, user_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT role FROM user_roles WHERE user_id = ? ORDER BY role",
        (user_id,),
    ).fetchall()
    return [r["role"] for r in rows]


def get_user_theme(conn: sqlite3.Connection, user_id: int) -> str:
    row = conn.execute(
        "SELECT theme FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        raise AuthError("Utilisateur introuvable")
    theme = row["theme"] if "theme" in row.keys() else DEFAULT_THEME
    return theme if theme in VALID_THEMES else DEFAULT_THEME


def set_user_theme(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    theme: str,
) -> None:
    if theme not in VALID_THEMES:
        raise AuthError("Thème inconnu (clair ou sombre)")
    row = conn.execute(
        "SELECT id FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        raise AuthError("Utilisateur introuvable")
    conn.execute(
        "UPDATE users SET theme = ? WHERE id = ?",
        (theme, user_id),
    )
    conn.commit()


def authenticate(
    conn: sqlite3.Connection,
    username: str,
    password: str,
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, username, password_hash, is_active, theme FROM users WHERE username = ? COLLATE NOCASE",
        (username.strip(),),
    ).fetchone()
    if row is None or not row["is_active"]:
        return None
    if not check_password_hash(row["password_hash"], password):
        return None
    theme = row["theme"] if row["theme"] in VALID_THEMES else DEFAULT_THEME
    return {
        "id": row["id"],
        "username": row["username"],
        "roles": _roles_for(conn, row["id"]),
        "theme": theme,
    }


def user_has_role(user: dict[str, Any], role: str) -> bool:
    return role in user.get("roles", [])


def ensure_bootstrap_admin(
    conn: sqlite3.Connection,
    *,
    username: str = "admin",
    password: str = "admin123",
) -> bool:
    """Crée le premier gestionnaire s'il n'existe aucun utilisateur."""
    count = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
    if count > 0:
        return False
    create_user(
        conn,
        username=username,
        password=password,
        roles=["gestionnaire", "vendeur"],
    )
    return True

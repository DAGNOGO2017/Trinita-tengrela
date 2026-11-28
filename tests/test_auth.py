"""Auth minimale — conforme docs/besoin.md (comptes, rôles, empreintes)."""

from pathlib import Path

import pytest

from pharmacie.db import connect, init_schema
from pharmacie.auth import (
    authenticate,
    create_user,
    ensure_bootstrap_admin,
    user_has_role,
)


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "test.sqlite"
    conn = connect(path)
    init_schema(conn)
    conn.close()
    return path


def test_mot_de_passe_stocke_en_empreinte_pas_en_clair(db_path: Path) -> None:
    conn = connect(db_path)
    user_id = create_user(
        conn,
        username="vendeur1",
        password="secret123",
        roles=["vendeur"],
    )
    row = conn.execute(
        "SELECT password_hash FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    conn.close()
    assert row is not None
    assert row["password_hash"] != "secret123"
    assert "secret123" not in row["password_hash"]


def test_authenticate_accepte_bon_mot_de_passe(db_path: Path) -> None:
    conn = connect(db_path)
    create_user(conn, username="alice", password="bonmotdepasse", roles=["vendeur"])
    user = authenticate(conn, "alice", "bonmotdepasse")
    conn.close()
    assert user is not None
    assert user["username"] == "alice"
    assert "vendeur" in user["roles"]


def test_authenticate_refuse_mauvais_mot_de_passe(db_path: Path) -> None:
    conn = connect(db_path)
    create_user(conn, username="alice", password="bonmotdepasse", roles=["vendeur"])
    user = authenticate(conn, "alice", "mauvais")
    conn.close()
    assert user is None


def test_roles_cumulables_vendeur_et_gestionnaire(db_path: Path) -> None:
    conn = connect(db_path)
    create_user(
        conn,
        username="boss",
        password="x",
        roles=["vendeur", "gestionnaire"],
    )
    user = authenticate(conn, "boss", "x")
    assert user is not None
    assert user_has_role(user, "vendeur")
    assert user_has_role(user, "gestionnaire")
    conn.close()


def test_bootstrap_admin_cree_premier_gestionnaire(db_path: Path) -> None:
    conn = connect(db_path)
    created = ensure_bootstrap_admin(conn, username="admin", password="admin123")
    assert created is True
    user = authenticate(conn, "admin", "admin123")
    assert user is not None
    assert user_has_role(user, "gestionnaire")
    # Second appel : ne recrée pas / ne casse pas
    created_again = ensure_bootstrap_admin(conn, username="admin", password="admin123")
    assert created_again is False
    count = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
    assert count == 1
    conn.close()

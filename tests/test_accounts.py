"""Gestion des comptes (gestionnaire) — docs/besoin.md."""

from pathlib import Path

import pytest

from pharmacie.auth import (
    AuthError,
    authenticate,
    create_user,
    ensure_bootstrap_admin,
    list_users,
    reset_password,
    set_user_active,
)
from pharmacie.db import connect, init_schema


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "acc.sqlite"
    c = connect(path)
    init_schema(c)
    ensure_bootstrap_admin(c)
    yield c
    c.close()


def test_list_users_inclut_roles(conn) -> None:
    create_user(conn, username="v1", password="secret1", roles=["vendeur"])
    users = list_users(conn)
    assert any(u["username"] == "admin" for u in users)
    v1 = next(u for u in users if u["username"] == "v1")
    assert v1["roles"] == ["vendeur"]
    assert v1["is_active"] is True
    assert "password_hash" not in v1


def test_reset_password_permet_nouvelle_connexion(conn) -> None:
    uid = create_user(conn, username="v2", password="ancien", roles=["vendeur"])
    assert authenticate(conn, "v2", "ancien") is not None
    reset_password(conn, user_id=uid, new_password="nouveau123")
    assert authenticate(conn, "v2", "ancien") is None
    assert authenticate(conn, "v2", "nouveau123") is not None


def test_reset_refuse_mot_de_passe_vide(conn) -> None:
    uid = create_user(conn, username="v3", password="x", roles=["vendeur"])
    with pytest.raises(AuthError):
        reset_password(conn, user_id=uid, new_password="")


def test_reset_utilisateur_inconnu(conn) -> None:
    with pytest.raises(AuthError):
        reset_password(conn, user_id=9999, new_password="abc")


def test_desactiver_bloque_connexion(conn) -> None:
    uid = create_user(conn, username="v4", password="secret", roles=["vendeur"])
    set_user_active(conn, user_id=uid, active=False)
    assert authenticate(conn, "v4", "secret") is None
    users = list_users(conn)
    assert next(u for u in users if u["id"] == uid)["is_active"] is False


def test_reactiver_autorise_connexion(conn) -> None:
    uid = create_user(conn, username="v5", password="secret", roles=["vendeur"])
    set_user_active(conn, user_id=uid, active=False)
    set_user_active(conn, user_id=uid, active=True)
    assert authenticate(conn, "v5", "secret") is not None


def test_doublon_username_refuse(conn) -> None:
    create_user(conn, username="dup", password="a", roles=["vendeur"])
    with pytest.raises(AuthError):
        create_user(conn, username="DUP", password="b", roles=["vendeur"])

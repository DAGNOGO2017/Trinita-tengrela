"""Thème clair/sombre par utilisateur — clair par défaut."""

from pathlib import Path

import pytest

from pharmacie.auth import (
    AuthError,
    authenticate,
    create_user,
    ensure_bootstrap_admin,
    get_user_theme,
    set_user_theme,
)
from pharmacie.db import connect, init_schema


@pytest.fixture()
def conn(tmp_path: Path):
    path = tmp_path / "theme.sqlite"
    c = connect(path)
    init_schema(c)
    ensure_bootstrap_admin(c)
    yield c
    c.close()


def test_theme_clair_par_defaut(conn) -> None:
    admin = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()["id"]
    assert get_user_theme(conn, admin) == "clair"


def test_set_theme_sombre_et_persiste(conn) -> None:
    admin = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()["id"]
    set_user_theme(conn, user_id=admin, theme="sombre")
    assert get_user_theme(conn, admin) == "sombre"
    user = authenticate(conn, "admin", "admin123")
    assert user is not None
    assert user["theme"] == "sombre"


def test_theme_invalide_refuse(conn) -> None:
    admin = conn.execute("SELECT id FROM users WHERE username='admin'").fetchone()["id"]
    with pytest.raises(AuthError):
        set_user_theme(conn, user_id=admin, theme="neon")


def test_http_bascule_theme(tmp_path) -> None:
    from pharmacie.app import create_app

    app = create_app(
        db_path=tmp_path / "th-http.sqlite",
        seed_dev=False,
        secret_key="test",
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    home = client.get("/")
    assert home.status_code == 200
    assert b'data-theme="clair"' in home.data or b"data-theme=clair" in home.data

    resp = client.post(
        "/theme",
        data={"theme": "sombre"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b'data-theme="sombre"' in resp.data
    # Persistance nouvelle requête
    again = client.get("/")
    assert b'data-theme="sombre"' in again.data


def test_css_theme_sombre_est_noir_avec_texte_clair() -> None:
    """Le thème sombre doit être un vrai noir (pas de chrome blanc)."""
    from pathlib import Path

    css = (Path(__file__).resolve().parents[1] / "pharmacie" / "static" / "style.css").read_text(
        encoding="utf-8"
    )
    assert 'html[data-theme="sombre"]' in css
    assert "--color-background: #000000" in css
    assert "--color-foreground: #ffffff" in css
    # Plus de fonds blancs en dur pour chrome / champs (doivent utiliser les variables)
    assert "background: rgba(255, 255, 255, 0.92)" not in css
    assert "background: #fff;" not in css.replace(" ", "")
    assert "background:var(--color-chrome)" in css.replace(" ", "") or "background: var(--color-chrome)" in css
    assert "background: var(--color-input)" in css


def test_http_theme_autorise_en_lecture_seule(tmp_path) -> None:
    from pharmacie.app import create_app

    app = create_app(
        db_path=tmp_path / "th-ro.sqlite",
        seed_dev=False,
        secret_key="test",
        readonly=True,
    )
    client = app.test_client()
    client.post("/login", data={"username": "admin", "password": "admin123"})
    resp = client.post(
        "/theme",
        data={"theme": "sombre"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b'data-theme="sombre"' in resp.data
    assert b"lecture" in resp.data.lower()

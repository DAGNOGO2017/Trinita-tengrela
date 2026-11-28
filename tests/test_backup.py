"""Sauvegardes locales — copie journalière + export (docs/besoin.md)."""

from pathlib import Path

from pharmacie.auth import ensure_bootstrap_admin
from pharmacie.backup import (
    BackupError,
    ensure_daily_backup,
    export_backup,
    list_backups,
)
from pharmacie.db import connect, init_schema
from pharmacie.timeutil import today_abidjan


def _db(tmp_path: Path) -> Path:
    path = tmp_path / "src.sqlite"
    conn = connect(path)
    init_schema(conn)
    ensure_bootstrap_admin(conn)
    conn.execute("INSERT INTO settings (key, value) VALUES ('marker', 'ok')")
    conn.commit()
    conn.close()
    return path


def test_copie_journaliere_cree_fichier(tmp_path: Path) -> None:
    src = _db(tmp_path)
    backup_dir = tmp_path / "backups"
    path = ensure_daily_backup(src, backup_dir)
    assert path is not None
    assert path.exists()
    assert today_abidjan().isoformat() in path.name
    # contenu lisible
    conn = connect(path)
    row = conn.execute(
        "SELECT value FROM settings WHERE key = 'marker'"
    ).fetchone()
    conn.close()
    assert row["value"] == "ok"


def test_copie_journaliere_idempotente_le_meme_jour(tmp_path: Path) -> None:
    src = _db(tmp_path)
    backup_dir = tmp_path / "backups"
    first = ensure_daily_backup(src, backup_dir)
    second = ensure_daily_backup(src, backup_dir)
    assert first == second
    assert len(list_backups(backup_dir)) == 1


def test_export_vers_chemin_choisi(tmp_path: Path) -> None:
    src = _db(tmp_path)
    dest = tmp_path / "usb" / "pharmacie-export.sqlite"
    out = export_backup(src, dest)
    assert out.exists()
    assert out == dest


def test_export_refuse_sans_source(tmp_path: Path) -> None:
    import pytest

    with pytest.raises(BackupError):
        export_backup(tmp_path / "missing.sqlite", tmp_path / "out.sqlite")

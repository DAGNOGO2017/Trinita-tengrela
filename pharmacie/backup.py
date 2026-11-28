"""Sauvegardes SQLite locales (copie journalière + export USB)."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from pharmacie.timeutil import ABIDJAN, today_abidjan


class BackupError(ValueError):
    """Erreur de sauvegarde."""


def _safe_copy(src: Path, dest: Path) -> None:
    """Copie cohérente via l'API backup SQLite."""
    if not src.exists():
        raise BackupError("Fichier de données introuvable")
    dest.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(str(src))
    try:
        target = sqlite3.connect(str(dest))
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()


def daily_backup_path(backup_dir: Path, day=None) -> Path:
    d = day or today_abidjan()
    return Path(backup_dir) / f"pharmacie-{d.isoformat()}.sqlite"


def ensure_daily_backup(db_path: Path | str, backup_dir: Path | str) -> Path:
    """
    Crée la copie du jour si elle n'existe pas encore.
    Idempotent pour une même date (Africa/Abidjan).
    """
    src = Path(db_path)
    bdir = Path(backup_dir)
    dest = daily_backup_path(bdir)
    if dest.exists():
        return dest
    _safe_copy(src, dest)
    return dest


def export_backup(db_path: Path | str, dest_path: Path | str) -> Path:
    """Export à la demande (ex. clé USB / téléchargement)."""
    dest = Path(dest_path)
    _safe_copy(Path(db_path), dest)
    return dest


def list_backups(backup_dir: Path | str) -> list[dict]:
    bdir = Path(backup_dir)
    if not bdir.exists():
        return []
    files = sorted(bdir.glob("pharmacie-*.sqlite"), reverse=True)
    out = []
    for f in files:
        stat = f.stat()
        out.append(
            {
                "name": f.name,
                "path": str(f),
                "size_bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(
                    stat.st_mtime, tz=ABIDJAN
                ).isoformat(timespec="seconds"),
            }
        )
    return out

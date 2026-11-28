"""Charge un fichier .env simple depuis la racine d'installation (sans dépendance)."""

from __future__ import annotations

from pathlib import Path


def load_dotenv(path: Path | str, *, override: bool = False) -> bool:
    """
    Lit KEY=VALUE (lignes # ignorées). N'écrase pas l'environnement existant
    sauf si override=True. Retourne True si le fichier a été lu.
    """
    import os

    file_path = Path(path)
    if not file_path.is_file():
        return False
    for raw in file_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if not key:
            continue
        if override or key not in os.environ:
            os.environ[key] = value
    return True

"""Chemins runtime (hôte source vs paquet Windows)."""

from pathlib import Path

from pharmacie.paths import bundle_root, install_root, is_frozen


def test_install_root_est_la_racine_du_depot() -> None:
    root = install_root()
    assert (root / "run.py").is_file()
    assert (root / "pharmacie").is_dir()


def test_bundle_root_contient_templates() -> None:
    root = bundle_root()
    assert (root / "pharmacie" / "templates").is_dir() or (
        root / "templates"
    ).is_dir()


def test_pas_frozen_en_dev() -> None:
    assert is_frozen() is False

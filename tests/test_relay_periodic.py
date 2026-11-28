"""Envoi périodique optionnel vers le relais — docs/besoin.md."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from pharmacie.relay_client import RelayConfig, start_periodic_relay_push


def test_periodic_ne_demarre_pas_sans_config(tmp_path: Path) -> None:
    handle = start_periodic_relay_push(
        tmp_path / "x.sqlite",
        RelayConfig(url=None, token=None),
        interval_seconds=1,
    )
    assert handle is None


def test_periodic_appelle_push(tmp_path: Path) -> None:
    db = tmp_path / "p.sqlite"
    db.write_bytes(b"data")
    cfg = RelayConfig(url="https://relais.example/upload", token="t")
    with patch("pharmacie.relay_client.push_sqlite_to_relay") as push:
        push.return_value = MagicMock(ok=True)
        handle = start_periodic_relay_push(db, cfg, interval_seconds=60)
        assert handle is not None
        # Déclencher une passe manuelle (évite d'attendre le timer)
        handle.tick_once()
        push.assert_called()
        handle.stop()

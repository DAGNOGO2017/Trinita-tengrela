"""Client d'envoi vers le relais — jamais bloquant pour le comptoir."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pharmacie.relay_client import RelayConfig, push_sqlite_to_relay


def test_sans_config_ne_fait_rien(tmp_path: Path) -> None:
    db = tmp_path / "p.sqlite"
    db.write_bytes(b"sqlite")
    result = push_sqlite_to_relay(db, RelayConfig(url=None, token=None))
    assert result.skipped is True
    assert result.ok is True


def test_echec_reseau_ne_leve_pas(tmp_path: Path) -> None:
    db = tmp_path / "p.sqlite"
    db.write_bytes(b"sqlite")
    cfg = RelayConfig(url="https://relais.example/upload", token="secret")
    with patch("pharmacie.relay_client.urlopen", side_effect=OSError("down")):
        result = push_sqlite_to_relay(db, cfg)
    assert result.ok is False
    assert result.skipped is False
    assert "down" in (result.error or "")


def test_succes_envoi(tmp_path: Path) -> None:
    db = tmp_path / "p.sqlite"
    db.write_bytes(b"sqlite-data")
    cfg = RelayConfig(url="https://relais.example/upload", token="secret")
    mock_resp = MagicMock()
    mock_resp.status = 204
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False
    with patch("pharmacie.relay_client.urlopen", return_value=mock_resp) as opener:
        result = push_sqlite_to_relay(db, cfg)
    assert result.ok is True
    assert result.skipped is False
    req = opener.call_args[0][0]
    assert req.get_full_url() == "https://relais.example/upload"
    assert req.get_header("Authorization") == "Bearer secret" or req.headers.get(
        "Authorization"
    ) == "Bearer secret"


def test_source_absente(tmp_path: Path) -> None:
    cfg = RelayConfig(url="https://relais.example/upload", token="t")
    result = push_sqlite_to_relay(tmp_path / "missing.sqlite", cfg)
    assert result.ok is False
    assert result.skipped is False

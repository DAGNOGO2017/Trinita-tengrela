"""Chargement .env à la racine d'installation."""

from pathlib import Path

from pharmacie.envfile import load_dotenv


def test_load_dotenv_lit_cles(tmp_path: Path, monkeypatch) -> None:
    env = tmp_path / ".env"
    env.write_text("TRINITA_SECRET=abc\n# comment\nTRINITA_PORT=8090\n", encoding="utf-8")
    monkeypatch.delenv("TRINITA_SECRET", raising=False)
    monkeypatch.delenv("TRINITA_PORT", raising=False)
    assert load_dotenv(env) is True
    import os

    assert os.environ["TRINITA_SECRET"] == "abc"
    assert os.environ["TRINITA_PORT"] == "8090"


def test_load_dotenv_ne_ecrase_pas(tmp_path: Path, monkeypatch) -> None:
    env = tmp_path / ".env"
    env.write_text("TRINITA_SECRET=fromfile\n", encoding="utf-8")
    monkeypatch.setenv("TRINITA_SECRET", "fromenv")
    load_dotenv(env)
    import os

    assert os.environ["TRINITA_SECRET"] == "fromenv"

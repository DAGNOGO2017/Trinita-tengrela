"""Présence des scripts de déploiement Windows — docs/deploiement-windows.md."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIN = ROOT / "packaging" / "windows"


def test_scripts_windows_presents() -> None:
    assert (WIN / "demarrer-hote.bat").is_file()
    assert (WIN / "installer-demarrage-auto.ps1").is_file()
    assert (WIN / "desinstaller-demarrage-auto.ps1").is_file()
    assert (WIN / "build-pyinstaller.ps1").is_file()
    assert (WIN / "INSTALLATION.txt").is_file()
    assert (ROOT / "docs" / "deploiement-windows.md").is_file()


def test_installation_txt_explique_double_clic() -> None:
    text = (WIN / "INSTALLATION.txt").read_text(encoding="utf-8", errors="replace")
    assert "demarrer-hote.bat" in text
    assert "TrinitaHote.exe" in text
    assert "installer-demarrage-auto.ps1" in text
    assert "8080" in text
    assert "vendeur" in text.lower() or "VENDEURS" in text


def test_build_copie_installation_txt() -> None:
    text = (WIN / "build-pyinstaller.ps1").read_text(encoding="utf-8", errors="replace")
    assert "INSTALLATION.txt" in text


def test_bat_lance_port_8080_et_navigateur() -> None:
    text = (WIN / "demarrer-hote.bat").read_text(encoding="utf-8", errors="replace")
    assert "8080" in text
    assert "TrinitaHote.exe" in text
    assert "127.0.0.1" in text


def test_build_inclut_templates_static() -> None:
    text = (WIN / "build-pyinstaller.ps1").read_text(encoding="utf-8", errors="replace")
    assert "pyinstaller" in text.lower()
    assert "pharmacie\\templates" in text or "pharmacie/templates" in text
    assert "pharmacie\\static" in text or "pharmacie/static" in text


def test_workflow_ci_windows_present() -> None:
    wf = ROOT / ".github" / "workflows" / "windows-build.yml"
    assert wf.is_file()
    text = wf.read_text(encoding="utf-8")
    assert "windows-latest" in text
    assert "build-pyinstaller.ps1" in text
    assert "TrinitaHote-windows" in text
    assert "upload-artifact" in text
    assert "consultations/**" in text

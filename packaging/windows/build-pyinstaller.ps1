# Construit TrinitaHote.exe (Python embarque) — a executer sur une machine Windows.
# Necessite : Python 3.12+, pip, et les deps du projet.
#
# Usage (depuis la racine du depot) :
#   powershell -ExecutionPolicy Bypass -File packaging\windows\build-pyinstaller.ps1

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creation du venv..."
    python -m venv .venv
}

& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m pip install "pyinstaller>=6.0,<7"

$out = Join-Path $root "packaging\out"
New-Item -ItemType Directory -Force -Path $out | Out-Null

& .\.venv\Scripts\pyinstaller.exe `
    --noconfirm `
    --clean `
    --name TrinitaHote `
    --onedir `
    --console `
    --distpath $out `
    --workpath (Join-Path $out "build") `
    --specpath (Join-Path $out "spec") `
    --add-data "pharmacie\templates;pharmacie\templates" `
    --add-data "pharmacie\static;pharmacie\static" `
    --collect-all pharmacie `
    --hidden-import waitress `
    --hidden-import pharmacie.app `
    --hidden-import consultations `
    --hidden-import consultations.routes `
    run.py

# Scripts + mode d'emploi a cote de l'exe
$dist = Join-Path $out "TrinitaHote"
Copy-Item (Join-Path $PSScriptRoot "demarrer-hote.bat") $dist -Force
Copy-Item (Join-Path $PSScriptRoot "installer-demarrage-auto.ps1") $dist -Force
Copy-Item (Join-Path $PSScriptRoot "desinstaller-demarrage-auto.ps1") $dist -Force
Copy-Item (Join-Path $PSScriptRoot "INSTALLATION.txt") $dist -Force

Write-Host ""
Write-Host "Paquet pret : $dist"
Write-Host "Installation clinique : voir INSTALLATION.txt (copier le dossier, double-clic demarrer-hote.bat)."

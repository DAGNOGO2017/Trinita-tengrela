@echo off
REM Demarre l'hote pharmacie Trinita (Waitress, port 8080).
REM A placer a la racine du paquet deploye, a cote de TrinitaHote.exe ou du depot.

setlocal
cd /d "%~dp0"

REM En dev : script dans packaging\windows → remonter a la racine du depot.
REM En paquet : TrinitaHote.exe present → rester ici (ne pas remonter vers le clone).
if not exist "TrinitaHote.exe" (
  if not exist ".venv\Scripts\python.exe" (
    if exist "%~dp0..\..\run.py" cd /d "%~dp0..\.."
  )
)

set "PORT=8080"
if not "%TRINITA_PORT%"=="" set "PORT=%TRINITA_PORT%"

if exist "TrinitaHote.exe" (
  start "" "TrinitaHote.exe"
) else if exist ".venv\Scripts\python.exe" (
  start "Trinita-hote" ".venv\Scripts\python.exe" run.py
) else if exist "python\python.exe" (
  start "Trinita-hote" "python\python.exe" run.py
) else (
  echo [Erreur] Ni TrinitaHote.exe, ni .venv, ni python embarque.
  echo Installez le paquet selon docs\deploiement-windows.md
  pause
  exit /b 1
)

REM Ouvre le navigateur sur l'hote (encaissement possible depuis cette machine)
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:%PORT%/"

endlocal

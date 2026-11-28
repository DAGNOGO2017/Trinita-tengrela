# Installe le demarrage automatique de l'hote Trinita avec Windows
# (raccourci dans le dossier Demarrage de l'utilisateur courant).
# Execution : clic droit > Executer avec PowerShell
# ou : powershell -ExecutionPolicy Bypass -File .\installer-demarrage-auto.ps1

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$bat = Join-Path $scriptDir "demarrer-hote.bat"
if (-not (Test-Path $bat)) {
    Write-Error "demarrer-hote.bat introuvable a cote de ce script."
}

$startup = [Environment]::GetFolderPath("Startup")
$lnkPath = Join-Path $startup "Trinita-hote.lnk"

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($lnkPath)
$shortcut.TargetPath = $bat
$shortcut.WorkingDirectory = (Split-Path -Parent $bat)
$shortcut.Description = "Clinique Trinita — hote pharmacie"
$shortcut.Save()

Write-Host "Demarrage auto installe :"
Write-Host "  $lnkPath"
Write-Host "L'hote se lancera a la prochaine ouverture de session Windows."

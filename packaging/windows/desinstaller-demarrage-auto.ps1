# Retire le raccourci de demarrage automatique Trinita.

$startup = [Environment]::GetFolderPath("Startup")
$lnkPath = Join-Path $startup "Trinita-hote.lnk"

if (Test-Path $lnkPath) {
    Remove-Item -Force $lnkPath
    Write-Host "Demarrage auto desinstalle : $lnkPath"
} else {
    Write-Host "Aucun raccourci Trinita-hote trouve dans le dossier Demarrage."
}

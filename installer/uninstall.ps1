# Uninstallation of AeroStudy AI. Your data is KEPT by default.
# Removes the Python environment (%LOCALAPPDATA%\AeroStudy) and the shortcuts. Deleting the
# data (%APPDATA%\AeroStudy) needs an explicit choice and a typed word, and goes through the
# application's own checks (it refuses any folder that does not look like AeroStudy's).
$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $PSScriptRoot
$AppLocal = Join-Path $env:LOCALAPPDATA 'AeroStudy'
$VPy = Join-Path $AppLocal 'venv\Scripts\python.exe'
$Data = if ($env:AEROSTUDY_DATA_DIR) { $env:AEROSTUDY_DATA_DIR } else { Join-Path $env:APPDATA 'AeroStudy' }
$French = (Get-UICulture).TwoLetterISOLanguageName -eq 'fr'
function T([string]$fr, [string]$en) { if ($French) { $fr } else { $en } }
$Word = T 'SUPPRIMER' 'DELETE'
# Read-Host ignores redirected input: answers piped in (automated tests) are read from stdin.
function Ask([string]$prompt) {
    if ([Console]::IsInputRedirected) { Write-Host "${prompt}: " -NoNewline; $answer = [Console]::In.ReadLine(); Write-Host $answer; "$answer" }
    else { Read-Host $prompt }
}

Write-Host (T 'Désinstallation d''AeroStudy AI' 'AeroStudy AI uninstallation') -ForegroundColor Magenta
Write-Host (T '  1) Désinstaller en GARDANT mes données (réglages, base, sauvegardes)  [par défaut]' '  1) Uninstall and KEEP my data (settings, database, backups)  [default]')
Write-Host (T '  2) TOUT supprimer, données comprises (exporte-les avant : Paramètres > Confidentialité)' '  2) Delete EVERYTHING, data included (export it first: Settings > Privacy)')
$choice = Ask (T 'Ton choix (1 ou 2)' 'Your choice (1 or 2)')
$wipe = $false
if ($choice -eq '2') {
    $typed = Ask (T "Tape $Word pour confirmer la suppression définitive de $Data" "Type $Word to confirm the permanent deletion of $Data")
    if ($typed -ceq $Word) { $wipe = $true }
    else { Write-Host (T 'Mot incorrect : tes données sont gardées.' 'Wrong word: your data is kept.') -ForegroundColor Yellow }
}

function Find-Running {
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe' OR Name='aerostudy.exe'" |
        Where-Object { $_.Name -eq 'aerostudy.exe' -or $_.CommandLine -match '-m aerostudy(\s|"|$)' }
}
while (Find-Running) {
    Write-Host (T 'AeroStudy est ouvert. Ferme-le, puis appuie sur Entrée.' 'AeroStudy is open. Close it, then press Enter.') -ForegroundColor Yellow
    Ask '' | Out-Null
}

$dataGone = $false
if ($wipe) {
    if (Test-Path $VPy) {
        & $VPy -m aerostudy.app.wipe   # same folder as $Data (AEROSTUDY_DATA_DIR, else %APPDATA%)
        $dataGone = ($LASTEXITCODE -eq 0)
        if (-not $dataGone) { Write-Host (T "Suppression incomplète ou refusée : vérifie $Data à la main." "Deletion incomplete or refused: check $Data by hand.") -ForegroundColor Red }
    } else {
        Write-Host (T "Environnement absent : le dossier ne peut pas être vérifié. Supprime $Data toi-même si tu le souhaites." "Environment missing: the folder cannot be checked. Delete $Data yourself if you wish.") -ForegroundColor Yellow
    }
}

foreach ($folder in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
    Remove-Item (Join-Path $folder 'AeroStudy AI.lnk') -ErrorAction SilentlyContinue
}
if ((Split-Path -Leaf $AppLocal) -eq 'AeroStudy' -and (Test-Path $AppLocal)) {
    Remove-Item -Recurse -Force $AppLocal -ErrorAction SilentlyContinue
}

if ($dataGone) { Write-Host (T 'AeroStudy et toutes ses données ont été supprimés.' 'AeroStudy and all its data were deleted.') -ForegroundColor Green }
elseif (-not $wipe) { Write-Host (T "AeroStudy est désinstallé. Tes données restent dans $Data (reprises à la réinstallation)." "AeroStudy is uninstalled. Your data stays in $Data (used again after reinstalling).") -ForegroundColor Green }
Write-Host (T "Le dossier du code ($Root) peut être supprimé à la main si tu le souhaites." "The code folder ($Root) can be deleted by hand if you wish.")
Ask (T 'Appuie sur Entrée pour fermer' 'Press Enter to close') | Out-Null

# Installation (and update) of AeroStudy AI for the current Windows user.
# - Python environment isolated in %LOCALAPPDATA%\AeroStudy\venv (your other Pythons are untouched)
# - your data (%APPDATA%\AeroStudy) is never modified here; the app backs the database up
#   before any migration
# - nothing is installed outside this environment; Ollama and Tesseract are only checked
# Run through Installer_AeroStudy.bat. Options for tests: -NoShortcuts -NoLaunch -VenvDir <dir>
param(
    [switch]$NoShortcuts,
    [switch]$NoLaunch,
    [string]$VenvDir = ''
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$AppLocal = Join-Path $env:LOCALAPPDATA 'AeroStudy'
$Venv = if ($VenvDir) { $VenvDir } else { Join-Path $AppLocal 'venv' }
$VPy = Join-Path $Venv 'Scripts\python.exe'
$VPyw = Join-Path $Venv 'Scripts\pythonw.exe'
$Icon = Join-Path $Root 'assets\aerostudy.ico'
$Data = if ($env:AEROSTUDY_DATA_DIR) { $env:AEROSTUDY_DATA_DIR } else { Join-Path $env:APPDATA 'AeroStudy' }
$French = (Get-UICulture).TwoLetterISOLanguageName -eq 'fr'

function T([string]$fr, [string]$en) { if ($French) { $fr } else { $en } }
# String interpolation uses the invariant culture (15.5): French writes 15,5.
function Num([double]$value) { $text = $value.ToString('0.0', [Globalization.CultureInfo]::InvariantCulture); if ($French) { $text.Replace('.', ',') } else { $text } }
function Step([string]$text) { Write-Host "`n==> $text" -ForegroundColor Cyan }
function Ok([string]$text) { Write-Host "    OK  $text" -ForegroundColor Green }
function Note([string]$text) { Write-Host "    !!  $text" -ForegroundColor Yellow }

New-Item -ItemType Directory -Force -Path $AppLocal | Out-Null
$Log = Join-Path $AppLocal 'install.log'
Start-Transcript -Path $Log -Force | Out-Null

Write-Host '==============================================' -ForegroundColor Magenta
Write-Host (T '         Installation d''AeroStudy AI' '         AeroStudy AI installation') -ForegroundColor Magenta
Write-Host '==============================================' -ForegroundColor Magenta

# Native programs write warnings on stderr: with 'Stop', PowerShell 5.1 would turn them into
# exceptions. Their exit code ($LASTEXITCODE) is what is checked instead.
function Invoke-Native([scriptblock]$Block) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { & $Block } finally { $ErrorActionPreference = $previous }
}

function Find-Running {
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe' OR Name='aerostudy.exe'" |
        Where-Object { $_.Name -eq 'aerostudy.exe' -or $_.CommandLine -match '-m aerostudy(\s|"|$)' }
}

try {
    Step (T '1/7 Vérification du système' '1/7 Checking the system')
    $build = [Environment]::OSVersion.Version.Build
    if ($build -lt 17763) { throw (T "Windows 10 (version 1809) ou plus récent est nécessaire (build $build)." "Windows 10 (version 1809) or later is required (build $build).") }
    if ($build -ge 22000) { Ok "Windows 11 (build $build)" } else { Ok "Windows 10 (build $build)" }
    $ramGb = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
    Ok (T "$(Num $ramGb) Go de mémoire" "$(Num $ramGb) GB of memory")
    if ($ramGb -lt 8) { Note (T 'Moins de 8 Go : l''IA locale sera lente ou impossible.' 'Less than 8 GB: the local AI will be slow or impossible.') }
    $drive = (Split-Path -Qualifier $AppLocal).TrimEnd(':')
    $freeGb = [math]::Round((Get-PSDrive -Name $drive).Free / 1GB, 1)
    if ($freeGb -lt 1) { throw (T "Il faut au moins 1 Go libre sur $($drive): (disponible : $(Num $freeGb) Go)." "At least 1 GB must be free on $($drive): (available: $freeGb GB).") }
    Ok (T "$(Num $freeGb) Go libres sur $($drive):" "$freeGb GB free on $($drive):")

    Step (T '2/7 Recherche de Python 3.13 (sans le modifier)' '2/7 Looking for Python 3.13 (left unchanged)')
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        throw (T 'Le lanceur « py » est introuvable. Installe Python 3.13 depuis https://www.python.org/downloads/windows/ (option « py launcher » cochée), puis relance.' 'The "py" launcher was not found. Install Python 3.13 from https://www.python.org/downloads/windows/ (with the "py launcher" option), then run again.')
    }
    $BasePy = Invoke-Native { & py -3.13 -c "import sys; print(sys.executable)" 2>$null }
    if ($LASTEXITCODE -ne 0 -or -not $BasePy) {
        throw (T 'Python 3.13 est introuvable (« py -3.13 »). Installe-le depuis https://www.python.org/downloads/windows/, puis relance.' 'Python 3.13 was not found ("py -3.13"). Install it from https://www.python.org/downloads/windows/, then run again.')
    }
    $BasePy = "$BasePy".Trim()
    Ok "Python 3.13 : $BasePy"

    Step (T '3/7 Données et version ouverte' '3/7 Data and open app')
    if (Test-Path (Join-Path $Data 'aerostudy.db')) { Ok (T "Données trouvées dans $Data : elles sont conservées." "Data found in ${Data}: it is kept.") }
    else { Ok (T 'Première installation.' 'First installation.') }
    while (Find-Running) {
        Note (T 'AeroStudy est ouvert. Ferme-le (tes données sont déjà enregistrées), puis appuie sur Entrée.' 'AeroStudy is open. Close it (your data is already saved), then press Enter.')
        Read-Host | Out-Null
    }

    Step (T '4/7 Environnement isolé' '4/7 Isolated environment')
    if (Test-Path $VPy) {
        $current = Invoke-Native { & $VPy -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null }
        if ($LASTEXITCODE -ne 0 -or "$current".Trim() -ne '3.13') {
            throw (T "Environnement incompatible dans $Venv. Conserve ce dossier sous un autre nom et relance l'installation." "Incompatible environment in $Venv. Keep this folder under a different name and run setup again.")
        }
    }
    if (-not (Test-Path $VPy)) {
        Invoke-Native { & $BasePy -m venv $Venv }
        if ($LASTEXITCODE -ne 0) { throw (T 'Création de l''environnement impossible.' 'Could not create the environment.') }
        Ok (T "Créé dans $Venv" "Created in $Venv")
    } else { Ok (T "Réutilisé : $Venv" "Reused: $Venv") }

    Step (T '5/7 Dépendances aux versions figées (téléchargées depuis PyPI la première fois)' '5/7 Pinned dependencies (downloaded from PyPI the first time)')
    $env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
    Invoke-Native { & $VPy -m pip install --require-hashes --only-binary ':all:' -r (Join-Path $Root 'requirements.txt') }
    if ($LASTEXITCODE -ne 0) { throw (T 'L''installation des dépendances a échoué (connexion Internet ?). Le détail est au-dessus.' 'Installing the dependencies failed (Internet connection?). Details above.') }
    # The application runs from this folder: a .pth file makes "python -m aerostudy" find it.
    $site = "$(Invoke-Native { & $VPy -c "import sysconfig; print(sysconfig.get_paths()['purelib'])" })".Trim()
    $src = Join-Path $Root 'src'
    [System.IO.File]::WriteAllText((Join-Path $site 'aerostudy.pth'), "$src`n", (New-Object System.Text.UTF8Encoding($false)))
    Ok (T "Dépendances installées ; code lu depuis $src (ne pas déplacer ce dossier)" "Dependencies installed; code read from $src (do not move this folder)")

    Step (T '6/7 Vérification' '6/7 Check')
    Invoke-Native { & $VPy -m aerostudy.app.doctor --check }
    if ($LASTEXITCODE -ne 0) { throw (T 'L''application ne peut pas démarrer dans cet environnement (voir au-dessus).' 'The application cannot start in this environment (see above).') }
    Ok (T 'L''application est prête' 'The application is ready')
    $ollama = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $ollama) { $ollama = Get-Item (Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe') -ErrorAction SilentlyContinue }
    if ($ollama) { Ok (T 'Ollama est installé' 'Ollama is installed') }
    else { Note (T 'Ollama absent : installe-le pour utiliser l''assistant local. Téléchargement : https://ollama.com/download' 'Ollama missing: install it to use the local assistant. Download: https://ollama.com/download') }
    $tesseract = Get-Command tesseract -ErrorAction SilentlyContinue
    if (-not $tesseract) { $tesseract = Get-Item (Join-Path $env:ProgramFiles 'Tesseract-OCR\tesseract.exe') -ErrorAction SilentlyContinue }
    if ($tesseract) {
        $tesseractExe = if ($tesseract -is [System.IO.FileInfo]) { $tesseract.FullName } else { $tesseract.Source }
        $langs = (Invoke-Native { & $tesseractExe --list-langs 2>&1 }) -join ' '
        if ($langs -match '\bfra\b') { Ok (T 'Tesseract installé, avec le français' 'Tesseract installed, with French') }
        else { Note (T 'Tesseract est installé sans la langue « fra » : ajoute-la pour lire les cours scannés.' 'Tesseract is installed without the "fra" language: add it to read scanned courses.') }
    } else { Note (T 'Tesseract absent : installe-le pour extraire le texte des cours scannés. Voir https://github.com/UB-Mannheim/tesseract/wiki' 'Tesseract missing: install it to extract text from scanned courses. See https://github.com/UB-Mannheim/tesseract/wiki') }

    Step (T '7/7 Raccourcis' '7/7 Shortcuts')
    if ($NoShortcuts) { Ok (T 'Ignorés (option -NoShortcuts)' 'Skipped (-NoShortcuts option)') }
    else {
        $shell = New-Object -ComObject WScript.Shell
        foreach ($folder in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
            $link = $shell.CreateShortcut((Join-Path $folder 'AeroStudy AI.lnk'))
            $link.TargetPath = $VPyw
            $link.Arguments = '-m aerostudy'
            $link.WorkingDirectory = $env:USERPROFILE
            $link.IconLocation = "$Icon,0"
            $link.Description = (T 'AeroStudy AI : réviser avec ses cours' 'AeroStudy AI: study with your own courses')
            $link.Save()
        }
        Ok (T 'Bureau et menu Démarrer' 'Desktop and Start menu')
    }

    Write-Host ("`n" + (T 'Installation terminée.' 'Installation finished.')) -ForegroundColor Green
    if (-not $NoLaunch) { Start-Process -FilePath $VPyw -ArgumentList '-m', 'aerostudy' -WorkingDirectory $env:USERPROFILE }
    Stop-Transcript | Out-Null
    exit 0
}
catch {
    Write-Host ("`n" + (T 'ÉCHEC : ' 'FAILED: ') + $_.Exception.Message) -ForegroundColor Red
    Write-Host ((T 'Rapport complet : ' 'Full log: ') + $Log) -ForegroundColor Yellow
    Write-Host (T 'Tes données n''ont pas été touchées.' 'Your data was not touched.') -ForegroundColor Yellow
    Stop-Transcript | Out-Null
    if (-not $NoLaunch) { Read-Host (T 'Appuie sur Entrée pour fermer' 'Press Enter to close') | Out-Null }
    exit 1
}

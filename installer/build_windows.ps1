# Run in a Windows checkout with the locked development dependencies and PyInstaller 6.22.3.
param([ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$BuildId)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
$Dist = if ($BuildId) { "dist/$BuildId" } else { 'dist' }
$Work = if ($BuildId) { "build/package/$BuildId" } else { 'build/package' }
$Migrations = "$PWD/src/aerostudy/database/migrations"
if (Test-Path -LiteralPath "$Dist/AeroStudy") {
    throw 'Preserve the previous package and choose a new -BuildId.'
}
# Resolve native imports from the selected Python, its wheels and Windows only.
$BasePython = & .venv/Scripts/python -c 'import sys; print(sys.base_prefix)'
if ($LASTEXITCODE -ne 0 -or -not $BasePython) { throw 'Cannot locate base Python' }
$OriginalPath = $env:PATH
try {
    $env:PATH = "$PWD/.venv/Scripts;$BasePython;$BasePython/DLLs;$env:SystemRoot/System32;$env:SystemRoot"
    & .venv/Scripts/python -m PyInstaller --onedir --windowed --name AeroStudy --noupx `
        --paths src --additional-hooks-dir "$PWD/installer/hooks" --specpath build --workpath $Work --distpath $Dist `
        --icon "$PWD/assets/aerostudy.ico" --collect-data aerostudy `
        --add-data "$Migrations/env.py:aerostudy/database/migrations" `
        --add-data "$Migrations/script.py.mako:aerostudy/database/migrations" `
        --add-data "$Migrations/versions/*.py:aerostudy/database/migrations/versions" `
        --copy-metadata alembic --copy-metadata sqlalchemy --copy-metadata pint `
        --hidden-import keyring.backends.Windows --hidden-import sqlalchemy.dialects.sqlite `
        --exclude-module pytest --exclude-module _pytest --exclude-module faster_whisper --exclude-module onnxruntime `
        --exclude-module ctranslate2 --exclude-module huggingface_hub `
        "$PWD/installer/package_entry.py"
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
} finally {
    $env:PATH = $OriginalPath
}
& .venv/Scripts/python installer/package_notices.py "$Work/AeroStudy" "$Dist/AeroStudy"
if ($LASTEXITCODE -ne 0) { throw 'Notice collection failed' }
& .venv/Scripts/python installer/prepare_folder.py "$Dist/AeroStudy"
if ($LASTEXITCODE -ne 0) { throw 'Folder installer preparation failed' }

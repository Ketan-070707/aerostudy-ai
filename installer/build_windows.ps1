# Run in a Windows checkout with the locked development dependencies and PyInstaller 6.22.3.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
if (Test-Path -LiteralPath 'dist/AeroStudy') {
    throw 'Archive the previous dist/AeroStudy folder before building.'
}
& .venv/Scripts/python -m PyInstaller --onedir --windowed --name AeroStudy --noupx `
    --paths src --specpath build --workpath build/package --distpath dist `
    --icon "$PWD/assets/aerostudy.ico" --collect-data aerostudy `
    --add-data "$PWD/src/aerostudy/database/migrations:aerostudy/database/migrations" `
    --copy-metadata alembic --copy-metadata sqlalchemy --copy-metadata pint `
    --hidden-import keyring.backends.Windows --hidden-import sqlalchemy.dialects.sqlite `
    --exclude-module pytest --exclude-module faster_whisper --exclude-module onnxruntime `
    --exclude-module ctranslate2 --exclude-module huggingface_hub `
    "$PWD/installer/package_entry.py"
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }

# Exercise a previously built application from a fresh working directory.
param([ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$BuildId)
$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
$Dist = if ($BuildId) { "dist/$BuildId" } else { 'dist' }
$Package = Join-Path $Root "$Dist/AeroStudy"
$Exe = (Resolve-Path -LiteralPath (Join-Path $Package 'AeroStudy.exe')).Path
if (Get-ChildItem -LiteralPath $Package -Recurse -File -Filter '*.pyc') {
    throw 'Python caches may contain local build paths. Rebuild before testing.'
}
$Work = if ($BuildId) { "build/package/$BuildId" } else { 'build/package' }
& "$Root/.venv/Scripts/python" "$Root/installer/package_notices.py" "$Root/$Work/AeroStudy" $Package --verify
if ($LASTEXITCODE -ne 0) { throw 'Notice verification failed' }
& "$Root/.venv/Scripts/python" "$Root/installer/check_profile_paths.py" $Package
if ($LASTEXITCODE -ne 0) { throw 'Profile path verification failed' }
$CheckDir = Join-Path $Root ('build/check-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $CheckDir | Out-Null
# A distribution must also start without the developer's Python or Qt on PATH.
$OriginalPath = $env:PATH
try {
    $env:PATH = "$env:SystemRoot/System32;$env:SystemRoot"
    $Process = Start-Process -FilePath $Exe -ArgumentList '--self-check' -WorkingDirectory $CheckDir -WindowStyle Hidden -PassThru
} finally {
    $env:PATH = $OriginalPath
}
if (-not $Process.WaitForExit(120000)) { throw 'Packaged self-check timed out' }
$Report = Get-Content -Raw -LiteralPath (Join-Path $CheckDir 'AeroStudy-check.txt')
if ($Process.ExitCode -ne 0 -or $Report -ne 'OK') { throw $Report }
Write-Output 'AeroStudy package check OK'

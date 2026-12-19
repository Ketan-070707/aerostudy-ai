# Exercise a previously built application from a fresh working directory.
$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
$Exe = (Resolve-Path -LiteralPath (Join-Path $Root 'dist/AeroStudy/AeroStudy.exe')).Path
$CheckDir = Join-Path $Root ('build/check-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $CheckDir | Out-Null
$Process = Start-Process -FilePath $Exe -ArgumentList '--self-check' -WorkingDirectory $CheckDir -WindowStyle Hidden -PassThru
if (-not $Process.WaitForExit(120000)) { throw 'Packaged self-check timed out' }
$Report = Get-Content -Raw -LiteralPath (Join-Path $CheckDir 'AeroStudy-check.txt')
if ($Process.ExitCode -ne 0 -or $Report -ne 'OK') { throw $Report }
Write-Output 'AeroStudy package check OK'

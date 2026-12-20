# Windows folder installation. Run only from a trusted, complete release directory.
param(
    [string]$Package = (Join-Path $PSScriptRoot 'AeroStudy'),
    [switch]$LocalOnly
)
$ErrorActionPreference = 'Stop'
$French = (Get-UICulture).TwoLetterISOLanguageName -eq 'fr'
function Get-SetupText([string]$Fr, [string]$En) {
    if ($French) { return $Fr }
    return $En
}

function Get-FileDigest([string]$File) {
    $Stream = [IO.File]::OpenRead($File)
    try { return [BitConverter]::ToString($Hasher.ComputeHash($Stream)).Replace('-', '') }
    finally { $Stream.Dispose() }
}

# Enumerate the actual tree. Never construct a filesystem path from a JSON key.
function Test-ReleaseTree([string]$Folder, [string]$CopyTo = '') {
    $Remaining = [Collections.Generic.HashSet[string]]::new([string[]]$Expected.Keys)
    $Pending = [Collections.Generic.Stack[string]]::new()
    $Pending.Push($Folder)
    while ($Pending.Count -gt 0) {
        $Dir = $Pending.Pop()
        foreach ($Path in [IO.Directory]::EnumerateFileSystemEntries($Dir)) {
            $Attributes = [IO.File]::GetAttributes($Path)
            if ($Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw (Get-SetupText 'Lien inattendu dans le paquet.' 'Unexpected link in package.')
            }
            if ($Attributes -band [IO.FileAttributes]::Directory) {
                $Pending.Push($Path)
                continue
            }
            $Name = $Path.Substring($Folder.Length + 1).Replace('\', '/')
            if (-not $Remaining.Remove($Name) -or (Get-FileDigest $Path) -ne $Expected[$Name]) {
                throw (Get-SetupText "Fichier inattendu ou modifié : $Name" "Unexpected or modified file: $Name")
            }
            if ($CopyTo) {
                $Target = [IO.Path]::Combine($CopyTo, $Name)
                [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Target)) | Out-Null
                [IO.File]::Copy($Path, $Target, $false)
            }
        }
    }
    if ($Remaining.Count) {
        throw (Get-SetupText 'Le paquet est incomplet.' 'Incomplete package.')
    }
}

$Package = (Get-Item -LiteralPath $Package).FullName.TrimEnd('\')
$Index = Join-Path $PSScriptRoot 'AeroStudy-files.json'
$Root = Join-Path $env:LOCALAPPDATA 'Programs\AeroStudy AI'
$Versions = Join-Path $Root 'versions'
$Hasher = [Security.Cryptography.SHA256]::Create()
try {
    $Expected = @{}
    $Manifest = [IO.File]::ReadAllText($Index) | ConvertFrom-Json
    foreach ($Entry in $Manifest.PSObject.Properties) {
        if ($Entry.Value -notmatch '^[a-f0-9]{64}$') {
            throw (Get-SetupText 'Inventaire invalide.' 'Invalid manifest.')
        }
        $Expected.Add($Entry.Name, $Entry.Value)
    }
    foreach ($Required in @('AeroStudy.exe', 'NOTICES/inventory.json')) {
        if (-not $Expected.ContainsKey($Required)) {
            throw (Get-SetupText 'Inventaire incomplet.' 'Incomplete manifest.')
        }
    }
    $Build = (Get-FileDigest $Index).Substring(0, 20)
    $Dest = Join-Path $Versions $Build
    if ($Root.StartsWith($Package + '\', [StringComparison]::OrdinalIgnoreCase) -or $Root -eq $Package) {
        throw (Get-SetupText 'Sépare le paquet et son installation.' 'Keep package and installation separate.')
    }
    Write-Host (Get-SetupText 'Vérification et installation…' 'Checking and installing…')
    if (-not (Test-Path -LiteralPath $Dest)) {
        $Stage = Join-Path $Versions ('stage-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $Stage | Out-Null
        Test-ReleaseTree $Package $Stage
        Test-ReleaseTree $Stage
        [IO.Directory]::Move($Stage, $Dest)
    } else {
        Test-ReleaseTree $Package
        Test-ReleaseTree $Dest
    }
} finally { $Hasher.Dispose() }

# Only change the shortcut once the installed copy has passed its isolated self-check.
$Exe = Join-Path $Dest 'AeroStudy.exe'
$Check = Join-Path $Root ('checks\' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Check | Out-Null
$Process = Start-Process -FilePath $Exe -ArgumentList '--self-check' -WorkingDirectory $Check -WindowStyle Hidden -PassThru
if (-not $Process.WaitForExit(120000) -or $Process.ExitCode -ne 0 -or
    [IO.File]::ReadAllText((Join-Path $Check 'AeroStudy-check.txt')) -cne 'OK') {
    throw (Get-SetupText 'Contrôle impossible. Raccourci inchangé.' 'Check failed. Shortcut unchanged.')
}
$Menu = if ($LocalOnly) { $Root } else { [Environment]::GetFolderPath('Programs') }
$Link = Join-Path $Menu 'AeroStudy AI (Windows).lnk'
$Shell = New-Object -ComObject WScript.Shell
$NewLink = Join-Path $Check 'candidate.lnk'
$Shortcut = $Shell.CreateShortcut($NewLink)
$Shortcut.TargetPath = $Exe
$Shortcut.WorkingDirectory = $Dest
$Shortcut.IconLocation = "$Exe,0"
$Shortcut.Save()
if (Test-Path -LiteralPath $Link) {
    $Previous = $Shell.CreateShortcut($Link).TargetPath
    if (-not $Previous.StartsWith($Versions + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw (Get-SetupText 'Raccourci existant non reconnu.' 'Unrecognized existing shortcut.')
    }
    [IO.File]::Replace($NewLink, $Link, (Join-Path $Check 'previous.lnk'))
} else {
    [IO.File]::Move($NewLink, $Link)
}
Write-Host (Get-SetupText "Installation terminée. Ouvre $Link" "Installation complete. Open $Link")

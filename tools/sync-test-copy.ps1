# Mirrors this repo's OCR-AGOT folder into a local CK3 test mod ("OCR AGOT LOCAL TEST" in the launcher).
# Run after changing mod files:
#   powershell -ExecutionPolicy Bypass -File .\tools\sync-test-copy.ps1
# Load order in the playset: A Game of Thrones, OCR Support, OCR AGOT LOCAL TEST.
# Disable the Steam Workshop "OCR AGOT" while testing; it is the old 2024 version.

$ErrorActionPreference = 'Stop'

$source  = Join-Path (Split-Path $PSScriptRoot -Parent) 'OCR-AGOT'
$modDir  = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Paradox Interactive\Crusader Kings III\mod'
$target  = Join-Path $modDir 'OCR-AGOT-local-test'
$modFile = Join-Path $modDir 'OCR-AGOT-local-test.mod'

if (-not (Test-Path $source)) { throw "Source folder not found: $source" }
if (-not (Test-Path $modDir)) { throw "CK3 mod folder not found: $modDir" }

# /MIR copies changes and removes files that no longer exist in the repo.
# /XF keeps the test copy's own descriptor.mod out of the mirror.
robocopy $source $target /MIR /XF descriptor.mod /NFL /NDL /NJH /NP | Out-Host
if ($LASTEXITCODE -ge 8) { throw "robocopy failed with exit code $LASTEXITCODE" }

$descriptor = @(
    'version="local"'
    'tags={'
    "`t`"Graphics`""
    "`t`"Utilities`""
    '}'
    'name="OCR AGOT LOCAL TEST"'
    'supported_version="1.19.*"'
)
$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllLines((Join-Path $target 'descriptor.mod'), $descriptor, $utf8)
[System.IO.File]::WriteAllLines($modFile, ($descriptor + ('path="' + ($target -replace '\\', '/') + '"')), $utf8)

Write-Host "Synced to $target"

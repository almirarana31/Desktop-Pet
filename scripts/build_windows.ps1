param([string]$Wheelhouse)

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
if ($Wheelhouse) { $Wheelhouse = (Resolve-Path -LiteralPath $Wheelhouse).Path }

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Executable exited with code $LASTEXITCODE" }
}

Push-Location -LiteralPath $project
try {
    Invoke-Checked 'py' @('-3.12', '-m', 'venv', '.venv')
    $python = Join-Path $project '.venv/Scripts/python.exe'
    $install = @('-m', 'pip', 'install', '-r', 'requirements.txt')
    if ($Wheelhouse) { $install += @('--no-index', '--find-links', $Wheelhouse) }
    Invoke-Checked $python $install
    Invoke-Checked $python @('scripts/build_release.py')
} finally {
    Pop-Location
}

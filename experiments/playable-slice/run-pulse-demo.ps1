param([string]$Scratch='D:\pulse-stage1-20261124',[int]$Port=8787,[string]$Database='')
$ErrorActionPreference='Stop'
$env:PYTHON=Join-Path $Scratch 'venv-isolated\Scripts\python.exe'
$env:GAME_PULSE_INSTALL=Join-Path $Scratch 'build-cv-fix\install'
$env:GAME_PME_DIR=Join-Path $Scratch 'pme-pinned\packages\renderer\dist'
$env:GAME_PORT=[string]$Port
$env:PYTHONNOUSERSITE='1'; $env:PYTHONDONTWRITEBYTECODE='1'
if($Database){$env:GAME_DB_PATH=[IO.Path]::GetFullPath($Database)}
if(-not (Test-Path $env:PYTHON)){throw 'Missing isolated native Python'}
$artifact=Join-Path $env:GAME_PME_DIR 'patient-monitor.iife.js'
if((Get-FileHash $artifact -Algorithm SHA256).Hash.ToLower() -ne '4899f6454a770362b3db426ab10cfa73e18f5b03a33b315b864d31429af287f4'){throw 'PME bundle integrity failed'}
Push-Location $PSScriptRoot
try {node server.mjs} finally {Pop-Location}

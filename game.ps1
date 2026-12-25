
param(
    [ValidateSet('doctor','start','test')][string]$Command='doctor',
    [string]$DependencyRoot='',
    [string]$PythonPath='',
    [string]$PulseInstall='',
    [string]$PmeDir='',
    [int]$Port=8787,
    [string]$Database='',
    [switch]$FixtureOnly,
    [switch]$BrowserTests,
    [int]$TestPort=18788,
    [string]$EvidenceDir=''
)
$ErrorActionPreference='Stop'
$Root=$PSScriptRoot
$App=Join-Path $Root 'experiments\playable-slice'
if(-not $DependencyRoot){
    $DependencyRoot=$env:GAME_DEPENDENCIES_ROOT
    if(-not $DependencyRoot){$DependencyRoot='D:\pulse-stage1-20261124'}
}
if(-not $PythonPath){
    if($FixtureOnly){$PythonPath='python'}else{$PythonPath=Join-Path $DependencyRoot 'venv-isolated\Scripts\python.exe'}
}
if(-not $PulseInstall){$PulseInstall=Join-Path $DependencyRoot 'build-cv-fix\install'}
if(-not $PmeDir){$PmeDir=Join-Path $DependencyRoot 'pme-pinned\packages\renderer\dist'}
$Node=(Get-Command node.exe -ErrorAction Stop).Source
$Python=(Get-Command $PythonPath -ErrorAction Stop).Source
$keys=@('GAME_PULSE_INSTALL','GAME_PME_DIR','GAME_PORT','GAME_DB_PATH','PYTHON','PYTHONDONTWRITEBYTECODE','PYTHONNOUSERSITE','LOCALAPPDATA','PME_PACKAGE_JSON','PLAYWRIGHT_BROWSERS_PATH','GAME_TEST_ORIGIN','PME_TEST_OUT')
$before=@{}
foreach($key in $keys){$before[$key]=[Environment]::GetEnvironmentVariable($key,'Process')}
function Require-Hash($File,$Expected){
    if(-not (Test-Path -LiteralPath $File -PathType Leaf)){throw "Missing required artifact: $File"}
    if((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Expected){throw "Pinned artifact integrity failed: $File"}
    Write-Host "Verified: $File"
}
function Run-Checked($Exe,[string[]]$Arguments){
    # Native programs may write ordinary progress to stderr.
    $old=$ErrorActionPreference;$ErrorActionPreference='Continue'
    try{& $Exe @Arguments;$rc=$LASTEXITCODE}finally{$ErrorActionPreference=$old}
    if($rc -ne 0){throw "Command failed ($rc): $Exe $($Arguments -join ' ')"}
}
function Doctor {
    $version=& $Python -c "import sys,struct; print(str(sys.version_info.major)+'.'+str(sys.version_info.minor)+':'+str(struct.calcsize('P')*8))"
    if($LASTEXITCODE -ne 0 -or $version -ne '3.11:64'){throw 'Use 64-bit Python 3.11 for the verified environment'}
    $nodeVersion=& $Node --version
    if($LASTEXITCODE -ne 0 -or [int]($nodeVersion.TrimStart('v').Split('.')[0]) -lt 24){throw 'Node 24 or newer is required'}
    Write-Host "Python $version; Node $nodeVersion"
    if(-not $FixtureOnly){
        Require-Hash (Join-Path $PulseInstall 'bin\PyPulse.cp311-win_amd64.pyd') '98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86'
        Require-Hash (Join-Path $PulseInstall 'bin\states\StandardMale@0s.json') '796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91'
        Require-Hash (Join-Path $PmeDir 'patient-monitor.iife.js') '4899f6454a770362b3db426ab10cfa73e18f5b03a33b315b864d31429af287f4'
        $env:GAME_PULSE_INSTALL=[IO.Path]::GetFullPath($PulseInstall)
        $env:GAME_PME_DIR=[IO.Path]::GetFullPath($PmeDir)
        Push-Location (Join-Path $Root 'experiments\gate-a')
        try{Run-Checked $Python @((Join-Path $Root 'tools\pulse\probe_runtime.py'))}finally{Pop-Location}
    }else{
        Remove-Item Env:GAME_PULSE_INSTALL,Env:GAME_PME_DIR -ErrorAction SilentlyContinue
        Write-Host 'Fixture-only mode: no native physiology or PME. Existing Pulse encounters cannot advance.'
    }
}
try{
    $env:PYTHON=$Python;$env:PYTHONDONTWRITEBYTECODE='1';$env:PYTHONNOUSERSITE='1'
    Doctor
    if($Command -eq 'doctor'){return}
    if($Command -eq 'start'){
        $env:GAME_PORT=[string]$Port
        if($Database){$env:GAME_DB_PATH=[IO.Path]::GetFullPath($Database)}
        elseif($before['GAME_DB_PATH']){Write-Host "Using explicitly configured GAME_DB_PATH"}
        if(Test-Path (Join-Path $Root 'experiments\platform-shell-spike\dist\workspace.html')){
            Write-Host "Clinical game: http://127.0.0.1:$Port/workspace/"
        }else{Write-Host "Build experiments/platform-shell-spike to enable the clinical game."}
        Write-Host "Original engineering player: http://127.0.0.1:$Port/"
        Push-Location $App
        try{Run-Checked $Node @('server.mjs')}finally{Pop-Location}
        return
    }
    # Unit suites each allocate their own temporary DB.
    Push-Location $Root
    try{
        Run-Checked $Python @('-m','unittest','discover','-s','experiments/gate-a','-v')
        Run-Checked $Python @('contracts/generate_types.py','--check')
        Run-Checked $Python @('-m','unittest','discover','-s','platform_tests','-v')
        Run-Checked $Node @('--test','platform_tests/contracts.test.mjs')
    }finally{Pop-Location}
    Push-Location $App
    try{
        Run-Checked $Python @('-m','unittest','discover','-p','test_*.py','-v')
        Run-Checked $Node @('--test','*.test.mjs')
    }finally{Pop-Location}
    if(-not $BrowserTests){return}
    if($FixtureOnly){throw 'The native browser suites require Pulse and PME'}
    $package=Join-Path $DependencyRoot 'pme-pinned\package.json'
    if(-not (Test-Path $package)){throw 'Missing pinned PME Playwright package'}
    if(Get-NetTCPConnection -LocalPort $TestPort -State Listen -ErrorAction SilentlyContinue){throw "Test port $TestPort already in use"}
    if(-not $EvidenceDir){$EvidenceDir=Join-Path $env:TEMP ('medical-game-qa-'+[guid]::NewGuid().ToString('N'))}
    $EvidenceDir=[IO.Path]::GetFullPath($EvidenceDir)
    if(Test-Path $EvidenceDir){throw "Evidence directory already exists: $EvidenceDir"}
    New-Item -ItemType Directory $EvidenceDir | Out-Null
    $env:PLAYWRIGHT_BROWSERS_PATH=Join-Path $env:LOCALAPPDATA 'ms-playwright'
    $env:LOCALAPPDATA=$EvidenceDir
    $env:GAME_DB_PATH=Join-Path $EvidenceDir 'isolated.sqlite3'
    $env:GAME_PORT=[string]$TestPort
    $env:GAME_TEST_ORIGIN="http://127.0.0.1:$TestPort"
    $env:PME_PACKAGE_JSON=$package
    $proc=Start-Process -FilePath $Node -ArgumentList 'server.mjs' -WorkingDirectory $App -RedirectStandardOutput (Join-Path $EvidenceDir 'server.log') -RedirectStandardError (Join-Path $EvidenceDir 'server-error.log') -WindowStyle Hidden -PassThru
    try{
        $ready=$false
        for($i=0;$i -lt 30;$i++){
            if($proc.HasExited){throw 'Isolated test server exited'}
            try{$r=Invoke-WebRequest -UseBasicParsing -Uri $env:GAME_TEST_ORIGIN -TimeoutSec 2;if($r.StatusCode -eq 200){$ready=$true;break}}catch{Start-Sleep -Milliseconds 300}
        }
        if(-not $ready){throw 'Isolated server did not start'}
        Push-Location $App
        try{
            foreach($test in @(@('pme','test-pme-browser.mjs'),@('stage4','test-stage4-browser.mjs'))){
                $env:PME_TEST_OUT=Join-Path $EvidenceDir $test[0]
                New-Item -ItemType Directory $env:PME_TEST_OUT | Out-Null
                Run-Checked $Node @($test[1])
            }
        }finally{Pop-Location}
        Write-Host "Browser evidence: $EvidenceDir"
    }finally{
        if(-not $proc.HasExited){Stop-Process -Id $proc.Id; $proc.WaitForExit()}
    }
}finally{
    foreach($key in $keys){[Environment]::SetEnvironmentVariable($key,$before[$key],'Process')}
}

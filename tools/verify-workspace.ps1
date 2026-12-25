param(
    [switch]$Native,
    [switch]$BrowserTests,
    [string]$DependencyRoot='',
    [string]$PythonPath='',
    [string]$PulseInstall='',
    [string]$PmeDir='',
    [string]$EvidenceDir=''
)
$ErrorActionPreference='Stop'
$Root=Split-Path -Parent $PSScriptRoot
$Workspace=Join-Path $Root 'experiments\platform-shell-spike'
if(-not $DependencyRoot){$DependencyRoot=$env:GAME_DEPENDENCIES_ROOT;if(-not $DependencyRoot){$DependencyRoot='D:\pulse-stage1-20261124'}}
if(-not $PythonPath){$PythonPath=if($Native){Join-Path $DependencyRoot 'venv-isolated\Scripts\python.exe'}else{'python'}}
if(-not $PulseInstall){$PulseInstall=Join-Path $DependencyRoot 'build-cv-fix\install'}
if(-not $PmeDir){$PmeDir=Join-Path $DependencyRoot 'pme-pinned\packages\renderer\dist'}
$Python=(Get-Command $PythonPath -ErrorAction Stop).Source
$Npm=(Get-Command npm.cmd -ErrorAction Stop).Source
if(-not (Test-Path -LiteralPath (Join-Path $Workspace 'node_modules') -PathType Container)){throw 'Workspace dependencies missing. Run npm ci in experiments/platform-shell-spike first.'}
$keys=@('GAME_TEST_PYTHON','PYTHON','PYTHONDONTWRITEBYTECODE','PYTHONNOUSERSITE','GAME_PULSE_INSTALL','GAME_PME_DIR','WORKSPACE_TEST_NATIVE','WORKSPACE_TEST_SYNTHETIC_ONLY','GAME_PROOF_DIR','WORKSPACE_EVIDENCE_DIR','GAME_WFDB_PYTHON','WORKSPACE_TEST_PULSE_ONLY')
$before=@{}; foreach($key in $keys){$before[$key]=[Environment]::GetEnvironmentVariable($key,'Process')}
function Run-Npm([string[]]$Arguments){
    $old=$ErrorActionPreference;$ErrorActionPreference='Continue'
    try{& $Npm @Arguments;$rc=$LASTEXITCODE}finally{$ErrorActionPreference=$old}
    if($rc -ne 0){throw "npm $($Arguments -join ' ') failed (exit $rc)"}
}
try {
    $env:GAME_TEST_PYTHON=$Python;$env:PYTHON=$Python;$env:PYTHONDONTWRITEBYTECODE='1';$env:PYTHONNOUSERSITE='1'
    if($Native){
        & (Join-Path $Root 'game.ps1') doctor -DependencyRoot $DependencyRoot -PythonPath $Python -PulseInstall $PulseInstall -PmeDir $PmeDir
        $env:GAME_PULSE_INSTALL=[IO.Path]::GetFullPath($PulseInstall);$env:GAME_PME_DIR=[IO.Path]::GetFullPath($PmeDir)
        $env:WORKSPACE_TEST_NATIVE='1';$env:WORKSPACE_TEST_SYNTHETIC_ONLY='1'
    }else{
        Remove-Item Env:GAME_PULSE_INSTALL,Env:GAME_PME_DIR,Env:WORKSPACE_TEST_NATIVE,Env:WORKSPACE_TEST_SYNTHETIC_ONLY -ErrorAction SilentlyContinue
    }
    # These are process-only changes. Recorded-reference browser paths are
    # deliberately excluded from this fictional/synthetic verification command.
    Remove-Item Env:GAME_WFDB_PYTHON,Env:WORKSPACE_TEST_PULSE_ONLY -ErrorAction SilentlyContinue
    Push-Location $Workspace
    try{
        Run-Npm @('run','build')
        Run-Npm @('test')
        Run-Npm @('run','test:clinical-projections')
        if($BrowserTests){
            if(-not $EvidenceDir){$EvidenceDir=Join-Path $env:TEMP ('clinical-workspace-proof-'+[guid]::NewGuid().ToString('N'))}
            $EvidenceDir=[IO.Path]::GetFullPath($EvidenceDir)
            if(Test-Path -LiteralPath $EvidenceDir){throw "Evidence directory already exists: $EvidenceDir"}
            New-Item -ItemType Directory $EvidenceDir | Out-Null
            $env:WORKSPACE_EVIDENCE_DIR=$EvidenceDir;$env:GAME_PROOF_DIR=$EvidenceDir
            $checks=@('test:clinical-browser','test:workspace-browser','test:drafts-browser','test:interview-browser','test:developer-lab-browser','test:citation-limit-browser','test:timeline-search-browser','test:clinical-cancellation-browser','test:evidence-annotations-browser','test:thyroid-browser','test:nutrition-browser','test:study-export-browser','test:thirteen-family-browser','test:focused-judgment-browser','test:workspace-keyboard-browser','test:library-scale-browser','test:overlap-practice-browser','test:gui-presentation-browser')
            if($Native){$checks+=@('test:physiology-browser')}
            $results=@()
            foreach($test in $checks){
                Write-Host "BEGIN $test $(Get-Date -Format o)"
                try{Run-Npm @('run',$test);$status='PASS';$detail=''}catch{$status='FAIL';$detail=$_.Exception.Message}
                $results+=[PSCustomObject]@{test=$test;status=$status;detail=$detail;finished=(Get-Date -Format o)}
                Write-Host "$status $test $(Get-Date -Format o)"
                $results|ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $EvidenceDir 'workspace-results.json') -Encoding utf8
            }
            Write-Host "Workspace browser evidence: $EvidenceDir"
            if(@($results|Where-Object status -eq 'FAIL').Count){throw 'One or more workspace browser suites failed; consult workspace-results.json.'}
        }
        if($BrowserTests){Write-Host 'Workspace build, unit, projection and requested browser verification passed.'}else{Write-Host 'Workspace build, unit and projection verification passed (browser tests not requested).'}
    }finally{Pop-Location}
}finally{
    foreach($key in $keys){[Environment]::SetEnvironmentVariable($key,$before[$key],'Process')}
}

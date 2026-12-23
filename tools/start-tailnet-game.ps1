param(
    [ValidateRange(1024,65535)][int]$GamePort = 8787,
    [ValidateRange(1024,65535)][int]$GatewayPort = 18789,
    [ValidateRange(1024,65535)][int]$ServePort = 8451
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$App = Join-Path $Root 'experiments\playable-slice'
$Tailscale = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
$Node = (Get-Command node.exe -ErrorAction Stop).Source
if (-not (Test-Path -LiteralPath $Tailscale)) { throw 'Tailscale was not found.' }
if (@($GamePort, $GatewayPort, $ServePort | Select-Object -Unique).Count -ne 3) { throw 'Ports must be distinct.' }

$status = & $Tailscale status --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $status.BackendState -ne 'Running') { throw 'Tailscale must be connected.' }
$dns = ([string]$status.Self.DNSName).TrimEnd('.')
$userId = [string]$status.Self.UserID
$login = [string]$status.User.PSObject.Properties[$userId].Value.LoginName
if ($dns -notmatch '^[a-zA-Z0-9.-]+\.ts\.net$' -or -not $login) { throw 'A named Tailscale device owner is required.' }
$origin = "https://${dns}:$ServePort"
$target = "http://127.0.0.1:$GatewayPort"
$config = & $Tailscale serve status --json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect Tailscale Serve.' }
$key = "${dns}:$ServePort"
$existing = if ($config.Web) { $config.Web.PSObject.Properties[$key] }
$tcp = if ($config.TCP) { $config.TCP.PSObject.Properties[[string]$ServePort] }
$funnel = if ($config.AllowFunnel) { $config.AllowFunnel.PSObject.Properties[$key] }
if (($tcp -or $existing) -and (-not $existing -or $existing.Value.Handlers.'/'.Proxy -ne $target -or ($funnel -and $funnel.Value))) {
    throw "Tailscale port $ServePort is already configured for another service."
}
if (Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in @($GamePort, $GatewayPort) }) {
    throw "A game or gateway port is already in use. No processes were stopped."
}

$logs = Join-Path $env:LOCALAPPDATA 'MedicalDiagnosticsGame\service'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$run = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8)
$gameProcess = $null
$gatewayProcess = $null
try {
    $env:GAME_PORT = [string]$GamePort
    $env:GAME_TAILNET_ORIGIN = $origin
    $env:GAME_TAILNET_LOGIN = $login
    $env:GAME_TAILNET_GATEWAY_PORT = [string]$GatewayPort
    $gameScript = Join-Path $Root 'game.ps1'
    $gameProcess = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-File',"`"$gameScript`"",'-Command','start','-Port',"$GamePort") -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs "$run-game.log") -RedirectStandardError (Join-Path $logs "$run-game-error.log") -PassThru
    $ready = $false
    for ($i=0; $i -lt 90; $i++) {
        $gameProcess.Refresh()
        if ($gameProcess.HasExited) { throw "Game exited. See $logs." }
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$GamePort/api/model-lab" -TimeoutSec 2
            if ($r.StatusCode -eq 200) { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $ready) { throw "Game did not become ready. See $logs." }
    $gatewayProcess = Start-Process -FilePath $Node -ArgumentList "`"$(Join-Path $App 'tailnet-gateway.mjs')`"" -WorkingDirectory $App -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs "$run-gateway.log") -RedirectStandardError (Join-Path $logs "$run-gateway-error.log") -PassThru
    $ready = $false
    for ($i=0; $i -lt 30; $i++) {
        $gatewayProcess.Refresh()
        if ($gatewayProcess.HasExited) { throw "Gateway exited. See $logs." }
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri "$target/api/model-lab" -Headers @{'Tailscale-User-Login'=$login} -TimeoutSec 2
            if ($r.StatusCode -eq 200) { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $ready) { throw "Gateway did not become ready. See $logs." }
    if (-not $existing) {
        & $Tailscale serve --bg --yes "--https=$ServePort" $target
        if ($LASTEXITCODE -ne 0) { throw 'Tailscale Serve configuration failed.' }
    }
    Write-Output "Game ready. Tailnet address: $origin/"
    Write-Output "Game launcher PID $($gameProcess.Id), gateway PID $($gatewayProcess.Id). Logs $logs"
} catch {
    foreach ($p in @($gatewayProcess, $gameProcess)) {
        if ($p) {
            $p.Refresh()
            if (-not $p.HasExited) { & taskkill.exe /PID $p.Id /T /F | Out-Null }
        }
    }
    throw
} finally {
    Remove-Item Env:GAME_TAILNET_ORIGIN,Env:GAME_TAILNET_LOGIN,Env:GAME_TAILNET_GATEWAY_PORT -ErrorAction SilentlyContinue
}

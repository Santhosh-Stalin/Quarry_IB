# Host Quarry for claude.ai from this PC: web server + Tailscale Funnel + start at login.
#   host_setup.ps1 [-App <install folder>] [-Port 8080]      set everything up (safe to run again)
#   host_setup.ps1 -Remove                                   stop it and take it out again
# Exit codes: 0 done, 2 wrong -App folder, 3 Tailscale missing, 4 Tailscale not signed in, 5 server did not start, 6 funnel failed.
param([string]$App = (Split-Path $PSScriptRoot -Parent), [int]$Port = 8080, [switch]$Remove,
      [switch]$SkipFunnel, [string]$TaskName = "QuarryServer", [string]$TailscaleExe = "", [switch]$NoPause)
$ErrorActionPreference = "Stop"
# run from the installer\ folder, or given it as -App: the real install folder is the one with python\ in it
if (-not (Test-Path (Join-Path $App "python\python.exe"))) {
    $up = Split-Path $App -Parent
    if ($up -and (Test-Path (Join-Path $up "python\python.exe"))) { $App = $up }
}
$py = Join-Path $App "python\python.exe"
$srv = Join-Path $App "server\ib_server.py"
$envFile = Join-Path $App ".env"
$info = Join-Path $App "connector-info.txt"
$log = Join-Path $App "logs\server.log"

function Find-Tailscale {
    if ($TailscaleExe) { return $TailscaleExe }
    $c = Get-Command tailscale -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    foreach ($p in "$env:ProgramFiles\Tailscale\tailscale.exe", "${env:ProgramFiles(x86)}\Tailscale\tailscale.exe") {
        if (Test-Path $p) { return $p }
    }
    return $null
}

function Stop-Server {
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*$srv*--http*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}


function Invoke-Setup {
if ($Remove) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Stop-Server
    $ts = Find-Tailscale
    if ($ts -and -not $SkipFunnel) { try { & $ts funnel $Port off 2>&1 | Out-Null } catch {} }
    Write-Host "Quarry hosting removed."
    return 0
}

if (-not (Test-Path $py)) {
    Write-Host "Quarry's Python was not found at $py. Pass the Quarry install folder with -App."
    return 2
}

# 1. Tailscale
$ts = Find-Tailscale
if (-not $ts -and -not $SkipFunnel) {
    Write-Host "Tailscale not found; trying to install it with winget..."
    try { winget install --id Tailscale.Tailscale -e --silent --accept-source-agreements --accept-package-agreements | Out-Null } catch {}
    $ts = Find-Tailscale
}
if (-not $ts) {
    Write-Host "Tailscale is not installed. Install it from https://tailscale.com/download, sign in, then run this again."
    return 3
}

# 2. this PC's public name
$st = & $ts status --json | ConvertFrom-Json
if ($st.BackendState -ne "Running") {
    Write-Host "Tailscale is not signed in (state: $($st.BackendState)). Open Tailscale, sign in, then run this again."
    return 4
}
$hostName = $st.Self.DNSName.TrimEnd(".")

# 3. .env: keep a good existing token, otherwise make a new one
$lines = @()
if (Test-Path $envFile) { $lines = @(Get-Content $envFile) }
$token = ($lines | Where-Object { $_ -match "^MCP_API_KEY=" } | Select-Object -First 1)
if ($token) { $token = $token.Substring(12).Trim() }
if (-not $token -or $token.Length -lt 32) {
    $b = New-Object byte[] 36
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create(); $rng.GetBytes($b); $rng.Dispose()
    $token = [Convert]::ToBase64String($b).TrimEnd("=").Replace("+", "-").Replace("/", "_")
}
$keep = @($lines | Where-Object { $_ -notmatch "^(MCP_API_KEY|MCP_PUBLIC_HOST)=" })
$new = @("MCP_API_KEY=$token", "MCP_PUBLIC_HOST=$hostName") + $keep
[IO.File]::WriteAllText($envFile, ($new -join "`r`n") + "`r`n", (New-Object Text.UTF8Encoding($false)))

# 4. start at login, and start now
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
Stop-Server
$cmd = "& '$py' '$srv' --http --port $Port *>> '$log'"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $App `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command `"$cmd`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $set `
    -Description "Quarry question bank server for claude.ai" | Out-Null
Start-ScheduledTask -TaskName $TaskName

$up = $false
foreach ($i in 1..90) {
    Start-Sleep -Seconds 1
    $c = New-Object Net.Sockets.TcpClient
    try { $c.Connect("127.0.0.1", $Port); $up = $true } catch {} finally { $c.Close() }
    if ($up) { break }
}
if (-not $up) { Write-Host "The server did not start. See $log"; return 5 }

# 5. publish it
$funnelNote = "Funnel was skipped."
if (-not $SkipFunnel) {
    $o = Join-Path $env:TEMP "quarry_funnel_out.txt"; $e = Join-Path $env:TEMP "quarry_funnel_err.txt"
    $p = Start-Process -FilePath $ts -ArgumentList "funnel", "--bg", "$Port" -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput $o -RedirectStandardError $e
    $done = $p.WaitForExit(30000)
    $out = ((Get-Content $o -Raw -ErrorAction SilentlyContinue), (Get-Content $e -Raw -ErrorAction SilentlyContinue)) -join "`n"
    if (-not $done) { try { $p.Kill() } catch {} }
    $worked = $out -match "Funnel started|Available on the internet"
    if (-not $worked -and (-not $done -or $p.ExitCode -ne 0)) {
        Write-Host $out.Trim()
        Write-Host ""
        Write-Host "Tailscale Funnel is not turned on for this account yet."
        Write-Host "1. Open the link above (if there is none, go to login.tailscale.com/admin/dns and turn on HTTPS certificates), allow Funnel, and wait a few seconds."
        Write-Host "2. Run this script again."
        return 6
    }
    $funnelNote = $out.Trim()
}

# 6. what to type into claude.ai
@"
Quarry is hosted on this PC.

Add (or update) the connector in claude.ai:
  URL:    https://$hostName/mcp
  Token:  $token      (sent as the bearer token)

The server starts by itself when you sign in to Windows. It only works while this PC is on and online.
Log: $log
$funnelNote
"@ | Set-Content -Path $info -Encoding UTF8
Write-Host (Get-Content $info -Raw)
return 0
}

$runLog = Join-Path $env:TEMP "quarry_host_setup.log"
try { Start-Transcript -Path $runLog -Force | Out-Null } catch {}
try { $code = [int](@(Invoke-Setup)[-1]) }
catch { Write-Host "ERROR: $($_.Exception.Message)"; Write-Host $_.ScriptStackTrace; $code = 1 }
Write-Host "exit code: $code"
Write-Host "A copy of this output is saved in $runLog"
try { Stop-Transcript | Out-Null } catch {}
if (-not $NoPause -and $Host.Name -eq "ConsoleHost") { Read-Host "Press Enter to close this window" | Out-Null }
exit $code

# One tagging worker. Start several of these in separate windows to tag papers in parallel.
#   powershell -ExecutionPolicy Bypass -File pipeline\tag_worker.ps1 -Id 1
# A worker repeatedly claims one untagged paper (an atomic lock folder data\<id>\.claim), tags it with a
# fresh headless Claude Code session, and moves on. A failed paper (for example a dropped network
# connection) is released and retried up to 3 times; a claim older than 90 minutes is treated as dead.
# The last worker to finish runs pipeline\tag_finish.ps1 (validate everything, cross-check, summary).
param([int]$Id = 1, [string]$Model = "sonnet",   # -Model haiku uses less of the plan limit
      [string]$Only = "*")                       # paper id pattern, e.g. -Only "MAA-HL-*"

Set-Location (Split-Path $PSScriptRoot -Parent)   # project root, wherever the folder lives
New-Item -ItemType Directory -Force logs | Out-Null

# every ingested paper, written ones first (they show flow bugs cheaply), then multiple choice
$order = @(Get-ChildItem data -Directory | Where-Object { (Test-Path "$($_.FullName)\questions.json") -and $_.Name -like $Only } |
  Sort-Object @{Expression={ if ($_.Name -match "P1A") { 1 } else { 0 } }}, Name | ForEach-Object { $_.Name })
$maxAttempts = 3
# Mathematics has its own shorter prompt
function Prompt-For($pid_) {
  $file = if ($pid_ -like "MAA-*") { "tag-paper-maa.md" } else { "tag-paper.md" }
  return (Get-Content ".claude\commands\$file" -Raw) -replace '(?s)^---.*?---\s*', ''
}

function Try-Claim($pid_) {
  $claim = "data\$pid_\.claim"
  if (Test-Path $claim) {
    if (((Get-Date) - (Get-Item $claim).LastWriteTime).TotalMinutes -gt 90) { Remove-Item $claim -Recurse -Force }
  }
  try { New-Item -ItemType Directory -Path $claim -ErrorAction Stop | Out-Null } catch { return $false }
  "worker $Id  $(Get-Date -Format s)" | Set-Content "$claim\owner.txt"
  return $true
}

function Attempts($pid_) {
  $f = "data\$pid_\.attempts"
  if (Test-Path $f) { return [int](Get-Content $f) } else { return 0 }
}

Write-Host "worker $Id started $(Get-Date -Format HH:mm:ss)" -ForegroundColor Cyan
$idle = 0
:main while ($true) {
  if (Test-Path "logs\STOP") { Write-Host "logs\STOP found: worker ${Id} stops after its current paper" -ForegroundColor Yellow; break }
  $did = $false
  foreach ($pid_ in $order) {
    if (-not (Test-Path "data\$pid_\questions.json")) { continue }
    if (Test-Path "data\$pid_\topics.json") { continue }
    if (Test-Path "data\$pid_\.failed") { continue }
    if (-not (Try-Claim $pid_)) { continue }
    if (Test-Path "data\$pid_\topics.json") { Remove-Item "data\$pid_\.claim" -Recurse -Force; continue }

    $n = (Attempts $pid_) + 1
    $n | Set-Content "data\$pid_\.attempts"
    Write-Host ""
    Write-Host "=== worker ${Id} tagging ${pid_} (attempt ${n})  $(Get-Date -Format HH:mm:ss)" -ForegroundColor Cyan
    $prompt = (Prompt-For $pid_).Replace('$ARGUMENTS', $pid_)
    $out = $prompt | claude -p --model $Model --strict-mcp-config --allowedTools "Read,Write,Edit,Bash(python:*)" --max-turns 80 2>&1 | Out-String
    $out | Set-Content -Encoding utf8 "logs\tag_$pid_.attempt$n.log"
    Write-Host $out

    if (Test-Path "data\$pid_\topics.json") {
      Write-Host "worker ${Id} finished ${pid_}" -ForegroundColor Green
    } elseif ($out -match "hit your .{0,30}limit|usage limit reached") {
      # not the paper's fault: give the attempt back and stop, so nothing gets marked failed
      ($n - 1) | Set-Content "data\$pid_\.attempts"
      Remove-Item "data\$pid_\.claim" -Recurse -Force -ErrorAction SilentlyContinue
      Write-Host "usage limit reached: worker ${Id} stops. Start it again after the reset." -ForegroundColor Yellow
      break main
    } else {
      Write-Host "!! worker ${Id} - ${pid_} not tagged (attempt ${n})" -ForegroundColor Yellow
      if ($n -ge $maxAttempts) {
        "gave up after $n attempts" | Set-Content "data\$pid_\.failed"
      } elseif ($out -match 'API Error|ENOTFOUND|ECONNREFUSED|Connection refused|rate limit|usage limit|overloaded') {
        Write-Host "   network or usage error: waiting 3 minutes before retrying" -ForegroundColor Yellow
        Start-Sleep -Seconds 180
      }
    }
    Remove-Item "data\$pid_\.claim" -Recurse -Force -ErrorAction SilentlyContinue
    $did = $true
    break   # re-scan the queue from the top after every paper
  }
  if (-not $did) {
    # nothing claimable. If other workers still hold claims, wait a little in case one releases a paper.
    $held = Get-ChildItem data -Directory -Filter "???-*-*" | Where-Object { Test-Path "$($_.FullName)\.claim" }
    if (-not $held) { break }
    $idle++
    if ($idle -gt 40) { break }
    Start-Sleep -Seconds 30
  } else { $idle = 0 }
}

Write-Host "worker $Id has nothing left to do" -ForegroundColor Cyan
$held = Get-ChildItem data -Directory -Filter "???-*-*" | Where-Object { Test-Path "$($_.FullName)\.claim" }
if (-not $held) { & "$PSScriptRoot\tag_finish.ps1" }

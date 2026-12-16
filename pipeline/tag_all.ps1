# Tag every untagged paper with Claude Code, one fresh headless session per paper, then validate.
# Safe to stop and restart: papers that already have data\<id>\topics.json are skipped.
# Each session gets the instructions from .claude\commands\tag-paper.md and may only Read, Write, Edit
# and run python commands.
Set-Location (Split-Path $PSScriptRoot -Parent)   # project root, wherever the folder lives
New-Item -ItemType Directory -Force logs | Out-Null

# every ingested paper, written ones first (they show flow bugs cheaply), then multiple choice
$order = @(Get-ChildItem data -Directory | Where-Object { Test-Path "$($_.FullName)\questions.json" } |
  Sort-Object @{Expression={ if ($_.Name -match "P1A") { 1 } else { 0 } }}, Name | ForEach-Object { $_.Name })

$template = Get-Content ".claude\commands\tag-paper.md" -Raw
$body = $template -replace '(?s)^---.*?---\s*', ''
$started = Get-Date
$results = @()

foreach ($id in $order) {
  if (-not (Test-Path "data\$id\questions.json")) { Write-Host "skip $id (not ingested)"; continue }
  if (Test-Path "data\$id\topics.json") { Write-Host "skip $id (already tagged)"; $results += "$id : already tagged"; continue }
  Write-Host ""
  Write-Host "=== tagging $id   $(Get-Date -Format HH:mm:ss)" -ForegroundColor Cyan
  $prompt = $body.Replace('$ARGUMENTS', $id)
  $log = "logs\tag_$id.log"
  $prompt | claude -p --allowedTools "Read,Write,Edit,Bash(python:*)" --max-turns 80 2>&1 | Tee-Object -FilePath $log
  if (Test-Path "data\$id\topics.json") {
    $results += "$id : tagged"
  } else {
    $results += "$id : NOT TAGGED (see $log)"
    Write-Host "!! $id produced no topics.json; see $log" -ForegroundColor Yellow
  }
}

Write-Host ""
Write-Host "=== validating all tags" -ForegroundColor Cyan
python -I -X utf8 pipeline\categorize.py apply --data data --taxonomy taxonomy 2>&1 | Tee-Object -FilePath "logs\apply_all.log"
Write-Host ""
Write-Host "=== mechanical cross-check of tags against question text" -ForegroundColor Cyan
python -I -X utf8 pipeline\check_tags.py --top 3 2>&1 | Tee-Object -FilePath "logs\check_tags.log"

$elapsed = [int]((Get-Date) - $started).TotalMinutes
$summary = @("Tagging run finished after $elapsed minutes") + $results
$summary | Set-Content "logs\tag_summary.txt"
Write-Host ""
Write-Host ($summary -join "`n") -ForegroundColor Green
Write-Host ""
Write-Host "Done. Summary saved in logs\tag_summary.txt. You can close this window." -ForegroundColor Green

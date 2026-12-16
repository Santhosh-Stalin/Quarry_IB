# Final step after tagging: validate every paper's tags, cross-check them against the question text,
# and write logs\tag_summary.txt. Run automatically by the last worker; safe to run again by hand.
Set-Location (Split-Path $PSScriptRoot -Parent)   # project root, wherever the folder lives
New-Item -ItemType Directory -Force logs | Out-Null

Write-Host ""
Write-Host "=== validating all tags" -ForegroundColor Cyan
$apply = python -I -X utf8 pipeline\categorize.py apply --data data --taxonomy taxonomy 2>&1 | Out-String
$apply | Set-Content -Encoding utf8 "logs\apply_all.log"
Write-Host $apply

Write-Host "=== mechanical cross-check of tags against question text" -ForegroundColor Cyan
$check = python -I -X utf8 pipeline\check_tags.py --top 3 2>&1 | Out-String
$check | Set-Content -Encoding utf8 "logs\check_tags.log"
Write-Host $check

$lines = @("Tagging finished $(Get-Date -Format s)")
foreach ($d in (Get-ChildItem data -Directory -Filter "PHY-*" | Sort-Object Name)) {
  if (-not (Test-Path "$($d.FullName)\questions.json")) { continue }
  if (Test-Path "$($d.FullName)\topics.json") { $lines += "tagged    $($d.Name)" }
  elseif (Test-Path "$($d.FullName)\.failed") { $lines += "FAILED    $($d.Name)  ($(Get-Content "$($d.FullName)\.failed"))" }
  else { $lines += "UNTAGGED  $($d.Name)" }
}
$lines | Set-Content -Encoding utf8 "logs\tag_summary.txt"
Write-Host ($lines -join "`n") -ForegroundColor Green
Write-Host ""
Write-Host "Done. Summary in logs\tag_summary.txt. You can close this window." -ForegroundColor Green

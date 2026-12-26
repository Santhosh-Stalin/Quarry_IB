# Build the Quarry installer: powershell -ExecutionPolicy Bypass -File installer\build.ps1
# Needs Python 3.11 (for pip) and Inno Setup 6 on this PC. Output: installer\output\QuarrySetup.exe
param([switch]$NoData)   # -NoData: system-only edition without the question bank, papers or IB guides
$ErrorActionPreference = "Stop"
$ver = "3.11.9"
$here = $PSScriptRoot
$build = Join-Path $here "build"
$py = Join-Path $build "python"
$zip = Join-Path $build "python-$ver-embed-amd64.zip"

New-Item -ItemType Directory -Force $build | Out-Null
if (-not (Test-Path $zip)) {
    Invoke-WebRequest "https://www.python.org/ftp/python/$ver/python-$ver-embed-amd64.zip" -OutFile $zip
}
if (Test-Path $py) { Remove-Item $py -Recurse -Force }
Expand-Archive $zip -DestinationPath $py -Force

# let the embedded Python see site-packages (it ignores everything not listed in its ._pth file)
$pth = Join-Path $py "python311._pth"
Set-Content $pth -Encoding ascii -Value @("python311.zip", ".", "Lib\site-packages", "import site")

python -m pip install --target "$py\Lib\site-packages" -r (Join-Path $here "..\requirements-installer.txt") --no-warn-script-location --disable-pip-version-check
if ($LASTEXITCODE) { throw "pip failed" }
Get-ChildItem $py -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force

# the bundled Python must start the server on its own
& "$py\python.exe" -c "import sys; sys.path.insert(0, r'$here\..\server'); import ib_server; print('bundled python ok:', sys.version.split()[0])"
if ($LASTEXITCODE) { throw "bundled Python cannot import the server" }

$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 not found (winget install JRSoftware.InnoSetup)" }
$name = if ($NoData) { "QuarrySetup-System" } else { "QuarrySetup" }
if ($NoData) { & $iscc /DNoData=1 (Join-Path $here "quarry.iss") } else { & $iscc (Join-Path $here "quarry.iss") }
if ($LASTEXITCODE) { throw "Inno Setup failed" }
Get-Item (Join-Path $here "output\$name.exe") | Select-Object FullName, @{n = "MB"; e = { [int]($_.Length / 1MB) } }

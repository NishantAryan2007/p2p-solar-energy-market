# Mirrors CI. Run from backend:
#   .\check.ps1          quick: uses your current environment
#   .\check.ps1 -Clean   exact CI copy: fresh environment with the latest packages (slower)
param([switch]$Clean)

if ($Clean) {
    $venv = Join-Path $env:TEMP "microgrid_ci_venv"
    if (Test-Path $venv) { Remove-Item $venv -Recurse -Force }
    Write-Host "Creating clean environment (about a minute)..."
    python -m venv $venv
    & "$venv\Scripts\python.exe" -m pip install -q -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { Write-Host "Install failed" -ForegroundColor Red; exit 1 }
    $py = "$venv\Scripts\python.exe"
    $ruff = "$venv\Scripts\ruff.exe"
} else {
    $py = "python"
    $ruff = "ruff"
}

Write-Host "1/3 ruff check"
& $ruff check .
if ($LASTEXITCODE -ne 0) { Write-Host "Lint failed" -ForegroundColor Red; exit 1 }

Write-Host "2/3 ruff format check"
& $ruff format --check .
if ($LASTEXITCODE -ne 0) { Write-Host "Not formatted. Fix with: ruff format ." -ForegroundColor Red; exit 1 }

Write-Host "3/3 tests"
& $py -m pytest -q
if ($LASTEXITCODE -ne 0) { Write-Host "Tests failed" -ForegroundColor Red; exit 1 }

Write-Host "All checks passed. Safe to push." -ForegroundColor Green
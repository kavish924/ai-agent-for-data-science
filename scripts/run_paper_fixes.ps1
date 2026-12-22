# Runs every open evaluation step of the paper (Spec 10 AC-70). Start it again after a stop:
# finished work is kept. Logic and tests: backend/eval/paper_fixes.py
#   powershell -ExecutionPolicy Bypass -File scripts\run_paper_fixes.ps1 [--list] [--only STEP ...]
$backend = Join-Path (Split-Path -Parent $PSScriptRoot) "backend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = Join-Path $backend ".venv/bin/python" }
if (-not (Test-Path $python)) {
    Write-Host "Python environment not found in $backend\.venv (see docs\eval-ollama.md, Part 3)."
    exit 2
}
Push-Location $backend
try { & $python -m eval.paper_fixes @args; $code = $LASTEXITCODE } finally { Pop-Location }
exit $code

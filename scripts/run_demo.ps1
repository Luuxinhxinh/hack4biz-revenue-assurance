$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "mvp\backend"
$FrontendDir = Join-Path $RootDir "mvp\frontend"
$VenvPython = Join-Path $RootDir "mvp\.venv\Scripts\python.exe"

Write-Host "== RevAssure AI Demo Launcher (Windows) ==" -ForegroundColor Green

if (-not (Test-Path $VenvPython)) {
    Write-Host "[1/4] Creating Python virtualenv at mvp\.venv ..." -ForegroundColor Cyan
    python -m venv (Join-Path $RootDir "mvp\.venv")
}

Write-Host "[2/4] Installing pinned backend dependencies ..." -ForegroundColor Cyan
& $VenvPython -m pip install -q -r (Join-Path $BackendDir "requirements.txt")

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "[3/4] Installing frontend dependencies (npm install) ..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    npm install
    Pop-Location
} else {
    Write-Host "[3/4] Frontend node_modules already present." -ForegroundColor Cyan
}

Write-Host "[4/4] Starting FastAPI (:8000) and Next.js (:3000) ..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -PassThru

$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "-p", "3000" `
    -WorkingDirectory $FrontendDir `
    -PassThru

Write-Host "Backend API : http://127.0.0.1:8000/docs"
Write-Host "Frontend UI : http://127.0.0.1:3000"
Write-Host "Press Ctrl+C to stop both servers."

try {
    Wait-Process -Id $BackendProc.Id, $FrontendProc.Id
} finally {
    if ($BackendProc -and -not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force }
    if ($FrontendProc -and -not $FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force }
}

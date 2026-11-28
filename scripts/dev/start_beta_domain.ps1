$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$BackendPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$ReactRoot = Join-Path $ProjectRoot "frontend\react_app"

Write-Host "Starting portfolio & WC2026 services for harold.draftanalytica.com..."
Write-Host "Frontend (Vercel / local): https://harold.draftanalytica.com -> http://localhost:3000"
Write-Host "Backend API:               https://api-wc2026.draftanalytica.com -> http://localhost:8000"

Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "cd '$ProjectRoot'; & '$BackendPython' -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000 --reload"
)

Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "cd '$ReactRoot'; npm run dev"
)

Write-Host "Services launched in separate PowerShell windows."
Write-Host "If .env.local changed, this restart is required for Next.js to pick up NEXT_PUBLIC_API_BASE_URL."

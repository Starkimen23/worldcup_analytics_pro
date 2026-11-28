param(
    [string]$FrontendOrigin = "https://harold.draftanalytica.com",
    [string]$BackendUrl = "https://api-wc2026.draftanalytica.com"
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$RootEnvPath = Join-Path $ProjectRoot ".env"
$ReactEnvPath = Join-Path $ProjectRoot "frontend\react_app\.env.local"
$CorsOrigins = "$FrontendOrigin,http://localhost:3000,http://127.0.0.1:3000"

function Set-EnvLine {
    param(
        [string[]]$Lines,
        [string]$Key,
        [string]$Value
    )
    $prefix = "$Key="
    $found = $false
    $updated = foreach ($line in $Lines) {
        if ($line.StartsWith($prefix)) {
            $found = $true
            "$prefix$Value"
        } else {
            $line
        }
    }
    if (-not $found) {
        $updated += "$prefix$Value"
    }
    return $updated
}

if (Test-Path $RootEnvPath) {
    $rootLines = Get-Content $RootEnvPath
} else {
    $rootLines = @()
}

$rootLines = Set-EnvLine $rootLines "CORS_ALLOWED_ORIGINS" $CorsOrigins
$rootLines = Set-EnvLine $rootLines "CORS_ORIGINS" $CorsOrigins
$rootLines = Set-EnvLine $rootLines "BETA_AUTH_ENABLED" "false"
$rootLines = Set-EnvLine $rootLines "JWT_EXPIRE_MINUTES" "1440"
$rootLines | Set-Content $RootEnvPath -Encoding UTF8

"NEXT_PUBLIC_API_BASE_URL=$BackendUrl" | Set-Content $ReactEnvPath -Encoding UTF8

Write-Host "OK root .env updated without changing JWT_SECRET_KEY"
Write-Host "OK frontend/react_app/.env.local -> NEXT_PUBLIC_API_BASE_URL=$BackendUrl"
Write-Host "Restart uvicorn and npm run dev after changing env files."

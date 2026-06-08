$ErrorActionPreference = "SilentlyContinue"

$Checks = @(
    @{ Name = "Public backend health"; Url = "https://api-wc2026.draftanalytica.com/health" },
    @{ Name = "Public frontend"; Url = "https://wc2026.draftanalytica.com" },
    @{ Name = "Local backend health"; Url = "http://localhost:8000/health" },
    @{ Name = "Local frontend"; Url = "http://localhost:3000" }
)

foreach ($check in $Checks) {
    $url = $check.Url
    try {
        $response = Invoke-WebRequest -Uri $url -Method Get -UseBasicParsing -TimeoutSec 12
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) {
            Write-Host "[OK]   $($check.Name): $url ($($response.StatusCode))"
        } else {
            Write-Host "[FAIL] $($check.Name): $url ($($response.StatusCode))"
        }
    } catch {
        Write-Host "[FAIL] $($check.Name): $url"
        Write-Host "       $($_.Exception.Message)"
    }
}

Write-Host ""
Write-Host "Expected frontend env:"
Write-Host "NEXT_PUBLIC_API_BASE_URL=https://api-wc2026.draftanalytica.com"

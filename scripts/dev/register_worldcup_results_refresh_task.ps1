param(
    [string]$TaskName = "DraftAnalytica-WC2026-Results-Refresh",
    [int]$IntervalHours = 12,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$PythonPath = if (Test-Path $VenvPython) { $VenvPython } else { "python" }
$RefreshScript = Join-Path $RepoRoot "scripts\refresh_worldcup_results_if_due.py"
$ScriptArgs = "`"$RefreshScript`" --interval-hours $IntervalHours"

if ($Force) {
    $ScriptArgs += " --force"
}

$Action = New-ScheduledTaskAction -Execute $PythonPath -Argument $ScriptArgs -WorkingDirectory $RepoRoot
$Trigger = New-ScheduledTaskTrigger `
    -Once `
    -At ((Get-Date).AddMinutes(5)) `
    -RepetitionInterval (New-TimeSpan -Hours $IntervalHours) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

$Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel LeastPrivilege

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Principal $Principal `
    -Description "Actualiza resultados WC2026 de Draft Analytica desde Wikipedia/open data cada $IntervalHours horas." `
    -Force | Out-Null

Write-Host "Registered scheduled task: $TaskName"
Write-Host "Command: $PythonPath $ScriptArgs"

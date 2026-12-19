<#
.SYNOPSIS
    Launch the Fleet Vehicle Damage Inspection & Repair Dispatch platform
    (FastAPI ML backend on port 8000 + Next.js frontend on port 3000 or next free port).
#>
param(
    [switch]$Dev
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at $VenvPython. Run setup first."
    exit 1
}

if (-not (Test-Path $BackendDir)) {
    Write-Error "Backend directory not found at $BackendDir."
    exit 1
}

if (-not (Test-Path $FrontendDir)) {
    Write-Error "Frontend directory not found at $FrontendDir."
    exit 1
}

$BunCmd = Get-Command bun -ErrorAction SilentlyContinue
if (-not $BunCmd) {
    Write-Error "'bun' executable was not found in PATH. Install Bun to start the Next.js frontend."
    exit 1
}

function Test-TcpPortInUse {
    param([int]$Port)
    $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    return (($listeners | Where-Object { $_.Port -eq $Port }).Count -gt 0)
}

$BackendPort = 8000
if (Test-TcpPortInUse -Port $BackendPort) {
    Write-Warning "Port $BackendPort is already in use. FastAPI backend may fail to bind unless existing process on :$BackendPort is this backend."
}

$FrontendPort = $null
foreach ($candidate in 3000..3010) {
    if (-not (Test-TcpPortInUse -Port $candidate)) {
        $FrontendPort = $candidate
        break
    }
}
if ($null -eq $FrontendPort) {
    Write-Error "No free frontend port found in range 3000..3010."
    exit 1
}

if ($FrontendPort -ne 3000) {
    Write-Host "Port 3000 is already in use; launching Next.js frontend on http://localhost:$FrontendPort instead." -ForegroundColor Yellow
}

Write-Host "Starting Fleet Vehicle Damage Inspection Platform..." -ForegroundColor Cyan

# Start FastAPI ML backend on port 8000
$BackendArgs = "-NoExit", "-Command", "Set-Location '$BackendDir'; & '$VenvPython' -m uvicorn app.main:app --host 0.0.0.0 --port $BackendPort"
$BackendProc = Start-Process -FilePath "powershell.exe" -ArgumentList $BackendArgs -WorkingDirectory $BackendDir -PassThru

# Choose production start if built unless -Dev is explicitly requested
$BuildIdPath = Join-Path $FrontendDir ".next\BUILD_ID"
$FrontendScript = if (-not $Dev -and (Test-Path $BuildIdPath)) { "start" } else { "dev" }

$FrontendArgs = "-NoExit", "-Command", "Set-Location '$FrontendDir'; `$env:PORT = '$FrontendPort'; bun run $FrontendScript -- --port $FrontendPort"
$FrontendProc = Start-Process -FilePath "powershell.exe" -ArgumentList $FrontendArgs -WorkingDirectory $FrontendDir -PassThru

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host " Fleet Damage Inspection & Repair Dispatch Platform Started " -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Host " Frontend Dashboard : http://localhost:$FrontendPort  (bun run $FrontendScript -- --port $FrontendPort, PID $($FrontendProc.Id))"
Write-Host " FastAPI Backend    : http://localhost:$BackendPort  (uvicorn, PID $($BackendProc.Id))"
Write-Host " API Documentation  : http://localhost:$BackendPort/docs"
Write-Host ""
Write-Host " Power BI Live Sync:" -ForegroundColor Yellow
Write-Host "   1. Open powerbi\FleetDamageAnalytics.pbip in Power BI Desktop."
Write-Host "   2. Use Anonymous access for http://localhost:$BackendPort endpoints."
Write-Host "   3. Click 'Refresh' in Power BI Desktop after analyzing a batch."
Write-Host "============================================================" -ForegroundColor Green

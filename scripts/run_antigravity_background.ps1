# Antigravity Windows Background Process Launcher
# This script starts all services silently in the background.

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Resolve-Path "$ScriptDir\.."

# Kill existing processes on the same ports to avoid EADDRINUSE errors
Write-Output "Cleaning up any existing server instances..."
Get-Process -Name "python", "node" -ErrorAction SilentlyContinue | Where-Object { 
    $_.Path -like "*python*" -or $_.Path -like "*node*" 
} | Stop-Process -Force -ErrorAction SilentlyContinue

# Start FastAPI backend API in background
Write-Host "Starting Backend API Server (Port 8000) in background..." -ForegroundColor Cyan
Start-Process -FilePath "py" -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory "$ProjectDir\backend" -WindowStyle Hidden

# Start Core Daemon Alexa mic listener in background
Write-Host "Starting Core Daemon (Alexa Mic Listener) in background..." -ForegroundColor Cyan
Start-Process -FilePath "py" -ArgumentList "-m core.daemon" -WorkingDirectory $ProjectDir -WindowStyle Minimized

# Start React Frontend in background
Write-Host "Starting React UI Server (Port 3000) in background..." -ForegroundColor Cyan
Start-Process -FilePath "npm.cmd" -ArgumentList "run dev" -WorkingDirectory "$ProjectDir\ui" -WindowStyle Hidden

Write-Host "`nAll Antigravity services successfully launched!" -ForegroundColor Green
Write-Host "--------------------------------------------------------" -ForegroundColor White
Write-Host "• Spatial UI Dashboard: http://localhost:3000" -ForegroundColor Yellow
Write-Host "• FastAPI Backend API:  http://127.0.0.1:8000" -ForegroundColor Yellow
Write-Host "• Biometric Mic Listen: Active in background. Speak 'Hey Antigravity' to wake!" -ForegroundColor Yellow
Write-Host "--------------------------------------------------------" -ForegroundColor White
Write-Host "To stop background servers, run: Stop-Process -Name py, node" -ForegroundColor DarkGray

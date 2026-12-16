param(
    [string]$BindHost = "127.0.0.1",
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000
)

Set-Location $PSScriptRoot

Write-Host "Starting ProofOps AI Full-Stack Platform..." -ForegroundColor Cyan
Write-Host "  Frontend Web App : http://$BindHost`:$FrontendPort" -ForegroundColor Green
Write-Host "  Backend API      : http://$BindHost`:$BackendPort" -ForegroundColor Green
Write-Host "  API Swagger Docs : http://$BindHost`:$BackendPort/docs" -ForegroundColor Green

$backendProc = Start-Process -FilePath "$PSScriptRoot\backend\.venv\Scripts\uvicorn.exe" `
    -ArgumentList "app.main:app", "--app-dir", "$PSScriptRoot\backend", "--host", $BindHost, "--port", "$BackendPort" `
    -PassThru -NoNewWindow

$env:FRONTEND_HOST = $BindHost
$env:FRONTEND_PORT = "$FrontendPort"
$env:BACKEND_HOST = $BindHost
$env:BACKEND_PORT = "$BackendPort"

try {
    & node "$PSScriptRoot\frontend\server.js"
} finally {
    if ($backendProc -and !$backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
}

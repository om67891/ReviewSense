# Run Playwright E2E + Axe Accessibility (T06 + T07) against real running Backend + Frontend
$ErrorActionPreference = "Stop"

$root = (Get-Location).Path
$e2eDb = Join-Path $root "backend\reviewsense_e2e.db"
if (Test-Path $e2eDb) { Remove-Item $e2eDb -Force }

$env:DATABASE_URL = "sqlite:///$($e2eDb -replace '\\','/')"
$env:DEMO_SEED_ON_STARTUP = "true"
$env:EMBEDDED_WORKER = "true"
$env:INTERNAL_API_URL = "http://127.0.0.1:8000"

$backendProc = Start-Process -FilePath "$root\backend\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory "$root\backend" -PassThru -NoNewWindow

$frontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "start", "--", "--port", "3000" `
    -WorkingDirectory "$root\frontend" -PassThru -NoNewWindow

try {
    Write-Host "Waiting for backend (/ready) and frontend (:3000)..."
    $ready = $false
    for ($i = 0; $i -lt 40; $i++) {
        try {
            $b = Invoke-WebRequest -Uri "http://127.0.0.1:8000/ready" -UseBasicParsing -TimeoutSec 2
            $f = Invoke-WebRequest -Uri "http://127.0.0.1:3000" -UseBasicParsing -TimeoutSec 2
            if ($b.StatusCode -eq 200 -and $f.StatusCode -eq 200) {
                $ready = $true
                break
            }
        } catch {
            Start-Sleep -Milliseconds 750
        }
    }
    if (-not $ready) { throw "Backend or frontend failed to start within timeout." }

    Write-Host "Running Playwright E2E + Axe Accessibility tests..."
    Push-Location "$root\frontend"
    npx playwright test --reporter=list
    $exitCode = $LASTEXITCODE
    Pop-Location
    if ($exitCode -ne 0) { exit $exitCode }
}
finally {
    if ($frontendProc -and -not $frontendProc.HasExited) { Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue }
    if ($backendProc -and -not $backendProc.HasExited) { Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue }
    # Clean up any leftover node child process bound to port 3000
    Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue | ForEach-Object {
        Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
    }
    if (Test-Path $e2eDb) { Remove-Item $e2eDb -Force -ErrorAction SilentlyContinue }
}

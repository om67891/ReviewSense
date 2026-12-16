# ReviewSense Local QA & Build Script (T01-T08)
$ErrorActionPreference = "Stop"

Write-Host "=== [1/4] Backend Ruff Lint ==="
Push-Location backend
.\.venv\Scripts\ruff.exe check app tests

Write-Host "=== [2/4] Backend Non-Live Pytest + Coverage ==="
.\.venv\Scripts\python.exe -m pytest tests -m "not live" --cov=app --cov-report=term-missing
Pop-Location

Write-Host "=== [3/4] Frontend Typecheck, Lint, Vitest, Production Build ==="
Push-Location frontend
npm run typecheck
npm run lint
npm run test
npm run build
Pop-Location

Write-Host "=== [4/4] Anonymized Sample & Benchmark Fixtures Present ==="
@("backend\tests\fixtures\verified_demo_redmi_anonymized.json", "backend\tests\fixtures\legacy_redmi_anonymized.csv", "backend\tests\fixtures\eval_reviews_anonymized.json") | ForEach-Object {
    if (-not (Test-Path $_)) { throw "Missing required fixture: $_" }
}
Write-Host "All local QA checks and fixtures verified."

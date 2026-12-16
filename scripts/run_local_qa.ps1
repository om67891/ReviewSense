# ReviewSense 2.0 Local QA & Build Script (T01-T08)
$ErrorActionPreference = "Stop"

Write-Host "=== [1/5] Backend Ruff Lint ==="
Push-Location backend
.\.venv\Scripts\ruff.exe check app tests

Write-Host "=== [2/5] Backend Pytest + Coverage ==="
.\.venv\Scripts\pytest.exe --cov=app --cov-report=term-missing
Pop-Location

Write-Host "=== [3/5] Frontend Typecheck, Lint, Vitest, Production Build ==="
Push-Location frontend
npm run typecheck
npm run lint
npm run test
npm run build
Pop-Location

Write-Host "=== [4/5] Legacy Checksums Unchanged Verification ==="
backend\.venv\Scripts\python.exe -c "import json, hashlib, pathlib; m=json.loads(pathlib.Path('legacy/CHECKSUMS.json').read_text()); assert all(hashlib.sha256(pathlib.Path(k).read_bytes()).hexdigest()==v['sha256'] for k,v in m.items()); print('All', len(m), 'original assets match SHA-256 baseline.')"

Write-Host "=== [5/5] Complete ==="

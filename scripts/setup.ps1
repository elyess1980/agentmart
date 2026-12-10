# AgentMart setup script for Windows PowerShell.
# Run once after cloning: .\scripts\setup.ps1
# Requires: Python 3.12 and uv (https://docs.astral.sh/uv/getting-started/installation/)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Write-Step { param($text) Write-Host "`n==> $text" -ForegroundColor Cyan }
function Write-Ok   { param($text) Write-Host "    OK: $text" -ForegroundColor Green }
function Write-Warn { param($text) Write-Host "    WARN: $text" -ForegroundColor Yellow }
function Write-Fail { param($text) Write-Host "    FAIL: $text" -ForegroundColor Red; exit 1 }

Write-Host "`nAgentMart setup" -ForegroundColor White
Write-Host "===============" -ForegroundColor White

# ------------------------------------------------------------------
# 1. Prerequisites
# ------------------------------------------------------------------
Write-Step "Checking prerequisites"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Fail "uv is not installed. Install it from https://docs.astral.sh/uv/getting-started/installation/ then rerun this script."
}
Write-Ok "uv found"

$pyver = uv python find 3.12 2>$null
if (-not $pyver) {
    Write-Fail "Python 3.12 not found. Run: uv python install 3.12"
}
Write-Ok "Python 3.12 found"

# ------------------------------------------------------------------
# 2. Install dependencies
# ------------------------------------------------------------------
Write-Step "Installing dependencies"
uv sync --quiet
Write-Ok "Dependencies installed"

# ------------------------------------------------------------------
# 3. Create .env from .env.example
# ------------------------------------------------------------------
Write-Step "Checking .env"

if (Test-Path ".env") {
    Write-Ok ".env already exists, keeping it"
} else {
    if (-not (Test-Path ".env.example")) {
        Write-Fail ".env.example is missing. Clone the repository again."
    }
    Copy-Item ".env.example" ".env"
    Write-Warn ".env created from .env.example"
    Write-Warn "Open .env and fill in LLM_API_KEY before using the LLM verifier."
}

# ------------------------------------------------------------------
# 4. Create the database and the first buyer
# ------------------------------------------------------------------
Write-Step "Initialising the database"
$init = uv run python -m scripts.init_db 2>&1
Write-Host $init

if ($init -match "API key:") {
    Write-Host ""
    Write-Host "    *** Copy the API key above and keep it safe. ***" -ForegroundColor Yellow
    Write-Host "    *** It will not be shown again.               ***" -ForegroundColor Yellow
}

# ------------------------------------------------------------------
# 5. Quick self-test
# ------------------------------------------------------------------
Write-Step "Running the test suite"
$result = uv run pytest -q --tb=no 2>&1
$lines = $result -split "`n"
$summary = $lines | Where-Object { $_ -match "passed" } | Select-Object -Last 1
if ($summary) {
    Write-Ok $summary.Trim()
} else {
    Write-Warn "Could not parse test output. Run: uv run pytest -q"
}

# ------------------------------------------------------------------
# 6. Done
# ------------------------------------------------------------------
Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor White
Write-Host "  Start the API  : uv run python -m api"
Write-Host "  Run the demo   : uv run python -m scripts.demo"
Write-Host "  Run the tests  : uv run pytest -q"
Write-Host "  Quality report : uv run python -m evals.suites.answer_metrics"
Write-Host ""
Write-Host "API will be available at http://127.0.0.1:8000" -ForegroundColor Cyan
Write-Host "Interactive docs at      http://127.0.0.1:8000/docs" -ForegroundColor Cyan

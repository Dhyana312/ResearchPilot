# ResearchPilot Setup Script (Windows PowerShell)
# Creates Python 3.12 virtual environment and installs dependencies strictly inside .venv

$ErrorActionPreference = "Stop"

Write-Host "=== ResearchPilot Setup ===" -ForegroundColor Cyan

# Locate Python 3.12
$pythonCmd = $null
try {
    $py312 = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
    if ($LASTEXITCODE -eq 0 -and $py312) {
        $pythonCmd = $py312.Trim()
    }
} catch {}

if (-not $pythonCmd) {
    $candidate = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
    if (Test-Path $candidate) {
        $pythonCmd = $candidate
    } else {
        Write-Error "Python 3.12 was not found. Please install Python 3.12.10 before running setup."
    }
}

Write-Host "Using Python: $pythonCmd" -ForegroundColor Green
& $pythonCmd --version

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment (.venv)..." -ForegroundColor Cyan
    & $pythonCmd -m venv .venv
}

Write-Host "Upgrading pip and installing requirements..." -ForegroundColor Cyan
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Add your GEMINI_API_KEY in .env or inside Settings." -ForegroundColor Yellow
}

Write-Host "Setup complete! Launch with: .\run.ps1" -ForegroundColor Green

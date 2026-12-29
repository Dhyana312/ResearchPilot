# ResearchPilot Launch Script (Windows PowerShell)
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    Write-Error "Virtual environment not found. Run .\setup.ps1 first."
}

Write-Host "Starting ResearchPilot on http://localhost:8501 ..." -ForegroundColor Cyan
& .\.venv\Scripts\python.exe -m streamlit run app.py

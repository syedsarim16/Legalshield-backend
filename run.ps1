# Starts the LegalShield API locally. Creates the virtual environment on first run.
#   .\run.ps1              listens on http://127.0.0.1:8000 and your Wi-Fi address
#   .\run.ps1 -Port 8001
param([int]$Port = 8000)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

if (-not (Test-Path $python)) {
    Write-Host 'Creating virtual environment...'
    py -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 is required (https://www.python.org/downloads/).' }
    & $python -m pip install -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw 'Installing dependencies failed.' }
}

if (-not (Test-Path '.env')) {
    Copy-Item '.env.example' '.env'
    Write-Warning 'Created .env from .env.example. Add your SMTP settings so verification emails can be sent.'
}

Write-Host "API:  http://127.0.0.1:$Port"
Write-Host "Docs: http://127.0.0.1:$Port/docs"
& $python -m uvicorn app.main:app --reload --host 0.0.0.0 --port $Port

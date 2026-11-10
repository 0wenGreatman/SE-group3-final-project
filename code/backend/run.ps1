$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    throw 'Run ./setup.ps1 first.'
}
docker compose up -d --wait
if ($LASTEXITCODE -ne 0) { throw 'Could not start local MySQL and Mailpit.' }
& ./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-proxy-headers

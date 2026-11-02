$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Check-Exit([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed. See the output above." }
}

if (-not (Test-Path -LiteralPath '.env')) {
    $rootSecret = [guid]::NewGuid().ToString('N')
    $appSecret = [guid]::NewGuid().ToString('N')
    $config = [IO.File]::ReadAllText((Join-Path $PSScriptRoot '.env.example')).Replace('replace-local-root-password', $rootSecret).Replace('replace-local-app-password', $appSecret)
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot '.env'), $config, [Text.UTF8Encoding]::new($false))
}
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    python -m venv .venv
    Check-Exit 'Virtual environment creation'
}
& ./.venv/Scripts/python.exe -m pip install -r requirements.lock.txt
Check-Exit 'Dependency installation'
docker compose up -d --wait
Check-Exit 'Local MySQL and Mailpit startup'
& ./.venv/Scripts/python.exe -m app.cli migrate
Check-Exit 'Database migration'
& ./.venv/Scripts/python.exe -m app.cli seed
Check-Exit 'Development seed'
Write-Host 'Ready. Run ./run.ps1, then start the frontend with npm run dev.'

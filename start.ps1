$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (!(Test-Path ".venv\Scripts\python.exe") -or !(Test-Path "frontend\dist\index.html")) { throw "Run setup.ps1 first." }
$python = (Resolve-Path ".venv\Scripts\python.exe").Path
if (!$env:ADMIN_PASSWORD) {
    $admin = Read-Host "Set administrator password (12+ characters)" -AsSecureString
    $env:ADMIN_PASSWORD = [System.Net.NetworkCredential]::new("", $admin).Password
}
if (!$env:ENGINEER_PASSWORD) {
    $engineer = Read-Host "Set engineer password (12+ characters, different from admin)" -AsSecureString
    $env:ENGINEER_PASSWORD = [System.Net.NetworkCredential]::new("", $engineer).Password
}
Push-Location backend
try {
    Write-Host "Open http://127.0.0.1:8000 in Chrome. Press Ctrl+C to stop."
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
} finally { Pop-Location }

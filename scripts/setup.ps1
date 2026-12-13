$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create Python environment' }
}
& .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed' }
if (-not (Test-Path -LiteralPath 'backend\.env')) {
    $jwtSecret = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
    $teacherCode = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(24))"
    $envContent = Get-Content -Raw -LiteralPath 'backend\.env.example'
    $envContent = $envContent.Replace('replace-with-a-random-secret-at-least-32-characters', $jwtSecret.Trim()).Replace('replace-with-a-private-teacher-invite', $teacherCode.Trim())
    Set-Content -LiteralPath 'backend\.env' -Value $envContent -Encoding UTF8
    Write-Host 'Created backend/.env. Teacher invitation code is stored there; keep it private.'
}
Push-Location frontend
try {
    npm install
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed' }
} finally { Pop-Location }
Write-Host 'Setup complete. Start MongoDB and Ollama, pull the models, then run scripts/start.ps1.'

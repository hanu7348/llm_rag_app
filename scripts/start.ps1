$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Run scripts/setup.ps1 first.' }
$backendPath = Join-Path $projectRoot 'backend'
$frontendPath = Join-Path $projectRoot 'frontend'
$localOllama = Join-Path $projectRoot '.runtime\ollama\ollama.exe'
if (Test-Path -LiteralPath $localOllama) {
    $ollamaReady = $false
    try { $null = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2; $ollamaReady = $true } catch {}
    if (-not $ollamaReady) {
        $env:OLLAMA_MODELS = Join-Path $projectRoot '.runtime\models'
        $env:OLLAMA_HOST = '127.0.0.1:11434'
        $env:OLLAMA_NUM_PARALLEL = '1'
        $env:OLLAMA_MAX_LOADED_MODELS = '1'
        $runtimePath = Join-Path $projectRoot '.runtime'
        $ollamaProcess = Start-Process -FilePath $localOllama -ArgumentList 'serve' -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runtimePath 'ollama.log') -RedirectStandardError (Join-Path $runtimePath 'ollama-error.log')
        Set-Content -LiteralPath (Join-Path $runtimePath 'ollama.pid') -Value $ollamaProcess.Id
    }
}
$apiProcess = Start-Process -FilePath $pythonPath -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory $backendPath -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $backendPath 'server.log') -RedirectStandardError (Join-Path $backendPath 'server-error.log')
Write-Host "API process: $($apiProcess.Id). UI: http://localhost:5173. Ctrl+C stops this session."
Push-Location $frontendPath
try { npm run dev } finally {
    Pop-Location
    if (-not $apiProcess.HasExited) { Stop-Process -Id $apiProcess.Id }
}

param([string]$TextModel = 'qwen3.5:4b', [string]$VisionModel = 'qwen3.5:4b')
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$projectRoot = Split-Path -Parent $PSScriptRoot
$runtimePath = Join-Path $projectRoot '.runtime'
$ollamaPath = Join-Path $runtimePath 'ollama'
$ollamaExe = Join-Path $ollamaPath 'ollama.exe'
New-Item -ItemType Directory -Force -Path $ollamaPath | Out-Null
$env:OLLAMA_MODELS = Join-Path $runtimePath 'models'
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
if (-not (Test-Path -LiteralPath $ollamaExe)) {
    $archivePath = Join-Path $runtimePath 'ollama-windows-amd64.zip'
    Write-Host 'Downloading official Ollama standalone runtime (approximately 1.8 GB)...'
    & curl.exe -L --fail --retry 3 -o $archivePath 'https://github.com/ollama/ollama/releases/download/v0.40.21/ollama-windows-amd64.zip'
    if ($LASTEXITCODE -ne 0) { throw 'Ollama download failed' }
    Write-Host 'Extracting Ollama...'
    Expand-Archive -LiteralPath $archivePath -DestinationPath $ollamaPath -Force
    Remove-Item -LiteralPath $archivePath
}
$running = $false
try { $null = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3; $running = $true } catch {}
if (-not $running) {
    $ollamaProcess = Start-Process -FilePath $ollamaExe -ArgumentList 'serve' -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runtimePath 'ollama.log') -RedirectStandardError (Join-Path $runtimePath 'ollama-error.log')
    Set-Content -LiteralPath (Join-Path $runtimePath 'ollama.pid') -Value $ollamaProcess.Id
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try { $null = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2; $running = $true; break } catch { Start-Sleep -Seconds 1 }
    }
    if (-not $running) { throw 'Ollama failed to start. Check .runtime/ollama-error.log.' }
}
foreach ($modelName in @($TextModel, $VisionModel, 'nomic-embed-text')) {
    Write-Host "Downloading model: $modelName"
    & $ollamaExe pull $modelName
    if ($LASTEXITCODE -ne 0) { throw "Model download failed: $modelName" }
}
Write-Host "Local models ready. Set LLM_MODEL=$TextModel and OCR_MODEL=$VisionModel in backend/.env."

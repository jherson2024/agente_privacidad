# Arranca Ollama (con los modelos guardados en esta carpeta) y la aplicación Flask.
$ErrorActionPreference = "Stop"
$proyecto = $PSScriptRoot
$ollama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"

if (-not (Test-Path $ollama)) {
    Write-Host "No se encontró Ollama. Instálalo con: winget install --id Ollama.Ollama -e" -ForegroundColor Red
    exit 1
}

# Detener cualquier Ollama que use otra carpeta de modelos (por ejemplo, el de la bandeja del sistema).
Get-Process -Name "ollama app", "ollama" -ErrorAction SilentlyContinue | Stop-Process -Force -Confirm:$false
Start-Sleep -Seconds 2

# Iniciar el servidor de Ollama usando los modelos de .\ollama_models
$env:OLLAMA_MODELS = Join-Path $proyecto "ollama_models"
Start-Process -FilePath $ollama -ArgumentList "serve" -WindowStyle Hidden
Write-Host "Esperando a Ollama..."
for ($i = 0; $i -lt 20; $i++) {
    try { Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:11434/api/version" -TimeoutSec 2 | Out-Null; break }
    catch { Start-Sleep -Seconds 1 }
}

# Descargar el modelo si todavía no está
if (-not (& $ollama list | Select-String "qwen3:1.7b" -Quiet)) { & $ollama pull qwen3:1.7b }

# Iniciar la aplicación con el entorno virtual del proyecto
Set-Location $proyecto
Write-Host "Abriendo http://127.0.0.1:5000" -ForegroundColor Green
& (Join-Path $proyecto ".venv\Scripts\python.exe") app.py

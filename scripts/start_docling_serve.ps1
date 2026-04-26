param(
    [int]$Port = 5001,
    [string]$HostAddress = "127.0.0.1"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$venvRoot = Join-Path $repoRoot ".external-tools\docling-serve-venv"
$exePath = Join-Path $venvRoot "Scripts\docling-serve.exe"
$logPath = Join-Path $repoRoot "tmp\docling-serve.log"

if (-not (Test-Path $exePath)) {
    throw "Docling Serve no está instalado. Instálalo primero en $venvRoot."
}

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $logPath) | Out-Null

$existing = Get-CimInstance Win32_Process -Filter "name = 'python.exe'" |
    Where-Object { $_.CommandLine -like "*docling-serve*" -and $_.CommandLine -like "*--port $Port*" }

if ($existing) {
    Write-Host "Docling Serve ya parece estar corriendo en el puerto $Port."
    return
}

$command = @"
`$env:PYTHONUTF8='1'
`$env:PYTHONIOENCODING='utf-8'
`$env:NO_COLOR='1'
`$env:DOCLING_SERVE_MAX_SYNC_WAIT='600'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new()
& '$exePath' run --host $HostAddress --port $Port --enable-ui *> '$logPath'
"@

Start-Process -FilePath powershell -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", $command -WorkingDirectory $repoRoot -WindowStyle Hidden
Write-Host "Docling Serve arrancando en http://$HostAddress`:$Port. Log: $logPath"

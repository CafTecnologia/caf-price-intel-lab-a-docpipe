$ErrorActionPreference = "Stop"

$processes = Get-CimInstance Win32_Process -Filter "name = 'python.exe'" |
    Where-Object { $_.CommandLine -like "*docling-serve*" }

if (-not $processes) {
    Write-Host "No encontré procesos de Docling Serve activos."
    return
}

foreach ($process in $processes) {
    Stop-Process -Id $process.ProcessId -Force
    Write-Host "Docling Serve detenido: PID $($process.ProcessId)"
}

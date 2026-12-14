# Chế độ dev: Vite dev server (hot reload) + cửa sổ Orbit (pywebview) trỏ vào Vite.
# Chạy tại D:\chatbot:  ./scripts/dev.ps1     (đóng cửa sổ Orbit là dừng cả hai)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
Push-Location (Join-Path $root "frontend")
if (-not (Test-Path node_modules)) { npm install --no-fund --no-audit }
Pop-Location
$vite = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" -WorkingDirectory (Join-Path $root "frontend") -PassThru -WindowStyle Hidden
try {
  # chờ Vite sẵn sàng
  $deadline = (Get-Date).AddSeconds(30)
  while ((Get-Date) -lt $deadline) {
    try { Invoke-WebRequest -UseBasicParsing http://localhost:5173 -TimeoutSec 1 | Out-Null; break } catch { Start-Sleep -Milliseconds 300 }
  }
  Push-Location (Join-Path $root "backend")
  & $py -m orbit --dev
  Pop-Location
} finally {
  # dừng Vite (cả cây tiến trình con)
  & taskkill /PID $vite.Id /T /F | Out-Null
}

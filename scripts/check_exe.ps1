# Kiểm chứng tự động Orbit.exe (nghiệm thu 0.1 #6). Mọi bước chờ đều có timeout; không chờ vô hạn.
#   ./scripts/check_exe.ps1            → dùng ORBIT_HOME tạm trong .orbit\exe-check (không đụng %LOCALAPPDATA%)
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $root "dist\Orbit\Orbit.exe"
$timeoutSec = 60
$home_ = Join-Path $root ".orbit\exe-check"
$env:ORBIT_HOME = $home_
Remove-Item -Recurse -Force $home_ -ErrorAction SilentlyContinue
$crash = Join-Path $home_ "logs\crash.log"
$fail = @()
$started = @()

function Wait-Until([scriptblock]$cond, [int]$sec) {
  $deadline = (Get-Date).AddSeconds($sec)
  while ((Get-Date) -lt $deadline) { if (& $cond) { return $true }; Start-Sleep -Milliseconds 500 }
  return $false
}

if (-not (Test-Path $exe)) { Write-Host "FAIL: không có $exe"; exit 1 }
$info = Join-Path $root "dist\Orbit\_internal\build_info.json"
if (Test-Path $info) {
  $b = [System.IO.File]::ReadAllBytes($info)
  if ($b.Length -ge 3 -and $b[0] -eq 0xEF -and $b[1] -eq 0xBB -and $b[2] -eq 0xBF) { $fail += "build_info.json có BOM" } else { Write-Host "OK   build_info.json không BOM" }
}

# Lần 1: phải có cửa sổ "Orbit"
$p1 = Start-Process $exe -PassThru; $started += $p1
$ok = Wait-Until { $p1.Refresh(); $p1.HasExited -or $p1.MainWindowTitle -ne "" } $timeoutSec
$p1.Refresh()
if ($p1.HasExited) { $fail += "lần 1 tự thoát (exit $($p1.ExitCode))" }
elseif ($p1.MainWindowTitle -ne "Orbit") { $fail += "lần 1: cửa sổ '$($p1.MainWindowTitle)' (không phải 'Orbit') sau ${timeoutSec}s" }
else { Write-Host "OK   lần 1: cửa sổ 'Orbit' (pid $($p1.Id))" }

# Backend trong exe trả lời
if (-not $p1.HasExited) {
  $port = $null
  [void](Wait-Until { $script:port = (Get-NetTCPConnection -OwningProcess $p1.Id -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1).LocalPort; $script:port } 20)
  try {
    $h = Invoke-RestMethod "http://127.0.0.1:$port/api/health" -TimeoutSec 5
    if ($h.ok) { Write-Host "OK   backend :$port, module: $($h.modules -join ', ')" } else { $fail += "health không ok" }
  } catch { $fail += "không gọi được /api/health: $_" }
}

# Lần 2: phải tự thoát, không tạo cửa sổ thứ hai
$p2 = Start-Process $exe -PassThru; $started += $p2
if ($p2.WaitForExit($timeoutSec * 1000)) { Write-Host "OK   lần 2 tự thoát (exit $($p2.ExitCode))" } else { $fail += "lần 2 không thoát sau ${timeoutSec}s" }
$wins = @(Get-Process Orbit -ErrorAction SilentlyContinue | Where-Object MainWindowTitle -eq "Orbit").Count
if ($wins -eq 1) { Write-Host "OK   chỉ 1 cửa sổ Orbit" } else { $fail += "có $wins cửa sổ Orbit" }

# Đóng cửa sổ → app tắt hẳn
if (-not $p1.HasExited) {
  [void]$p1.CloseMainWindow()
  if ($p1.WaitForExit($timeoutSec * 1000)) { Write-Host "OK   đóng cửa sổ → process thoát" } else { $fail += "đóng cửa sổ nhưng process vẫn chạy sau ${timeoutSec}s" }
}

if (Test-Path $crash) { $fail += "có crash.log:`n" + (Get-Content $crash -Raw) } else { Write-Host "OK   không có crash.log" }

# Dọn: chỉ dừng các process do script này khởi động
foreach ($p in $started) { if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } }

if ($fail.Count) { $fail | ForEach-Object { Write-Host "FAIL $_" }; exit 1 }
Write-Host "PASS nghiệm thu #6"
exit 0

# Tạo shortcut Orbit ở Start Menu và Desktop (trỏ tới dist\Orbit\Orbit.exe).
# Windows không cho script tự ghim lên taskbar: sau khi chạy, chuột phải shortcut / app đang mở → "Pin to taskbar".
param([string]$Exe = (Join-Path (Split-Path -Parent $PSScriptRoot) "dist\Orbit\Orbit.exe"))
$ErrorActionPreference = "Stop"
if (-not (Test-Path $Exe)) { throw "Không thấy $Exe. Chạy ./scripts/build.ps1 trước." }
$Exe = (Resolve-Path $Exe).Path
$shell = New-Object -ComObject WScript.Shell
$targets = @(
  (Join-Path ([Environment]::GetFolderPath("Programs")) "Orbit.lnk"),
  (Join-Path ([Environment]::GetFolderPath("Desktop")) "Orbit.lnk")
)
foreach ($lnkPath in $targets) {
  $lnk = $shell.CreateShortcut($lnkPath)
  $lnk.TargetPath = $Exe
  $lnk.WorkingDirectory = Split-Path -Parent $Exe
  $lnk.IconLocation = "$Exe,0"
  $lnk.Description = "Orbit — trợ lý cá nhân đa bot"
  $lnk.Save()
  Write-Host "Đã tạo: $lnkPath"
}
Write-Host "Ghim taskbar: mở Orbit → chuột phải icon trên taskbar → Pin to taskbar."

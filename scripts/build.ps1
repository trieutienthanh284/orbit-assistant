# Build Orbit.exe (PyInstaller onedir, --windowed, icon) → dist\Orbit\Orbit.exe
# Chạy tại D:\chatbot:  ./scripts/build.ps1
# Công cụ ngoài (npm, PyInstaller) ghi log ra stderr; PowerShell 5.1 coi đó là lỗi nếu để "Stop".
# Mỗi bước tự kiểm tra $LASTEXITCODE và throw khi hỏng.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Chưa có .venv. Chạy: py -3.12 -m venv .venv; .venv\Scripts\python -m pip install -e 'backend[dev]'" }

Write-Host "==> Build frontend"
Push-Location frontend
if (-not (Test-Path node_modules)) { npm ci --no-fund --no-audit }
npm run build
if ($LASTEXITCODE -ne 0) { throw "frontend build lỗi" }
Pop-Location

if (-not (Test-Path assets\orbit.ico)) { node scripts/make_icon.mjs }

Write-Host "==> Ghi build_info.json"
New-Item -ItemType Directory -Force build | Out-Null
# Ghi UTF-8 KHÔNG BOM (Set-Content -Encoding utf8 của PowerShell 5.1 luôn thêm BOM).
$info = @{ repo_root = $root; built_at = (Get-Date).ToString("s") } | ConvertTo-Json
[System.IO.File]::WriteAllText((Join-Path $root "build\build_info.json"), $info, [System.Text.UTF8Encoding]::new($false))

Write-Host "==> PyInstaller"
& $py -m PyInstaller --noconfirm --clean --windowed --onedir `
  --name Orbit --icon "$root\assets\orbit.ico" `
  --distpath dist --workpath build\pyinstaller --specpath build `
  --add-data "$root\frontend\dist;frontend\dist" `
  --add-data "$root\backend\modules;backend\modules" `
  --add-data "$root\backend\orbit\migrations;orbit\migrations" `
  --add-data "$root\config\settings.example.yaml;config" `
  --add-data "$root\assets\orbit.ico;assets" `
  --add-data "$root\build\build_info.json;." `
  --collect-submodules uvicorn `
  --collect-submodules websockets `
  --collect-data tzdata `
  --hidden-import google_auth_oauthlib.flow `
  --hidden-import google.oauth2.credentials `
  --hidden-import aiosqlite `
  --hidden-import sqlalchemy.dialects.sqlite.aiosqlite `
  --paths "$root\backend" `
  "$root\scripts\orbit_launcher.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller lỗi" }

# __pycache__ trong modules không cần trong bản build
Get-ChildItem dist\Orbit -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
Write-Host "==> Xong: dist\Orbit\Orbit.exe"
Write-Host "    Tạo shortcut Start Menu + Desktop: ./scripts/create_shortcut.ps1"

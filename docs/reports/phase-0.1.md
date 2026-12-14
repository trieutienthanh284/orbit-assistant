# Báo cáo Giai đoạn 0.1 — Khung app
## Kết quả: Hoàn thành

## Đã làm
- Backend FastAPI + SQLite (SQLAlchemy 2 async + aiosqlite, WAL), bộ chạy migration theo module, migration core `001_init.sql` (đủ bảng core mục 9).
- Module runtime: manifest (pydantic), nạp động `backend/modules/<id>/`, bỏ qua `_*`, module lỗi không làm sập app; `_template` tự lấy id/tên/handle theo tên thư mục.
- 5 bot giữ chỗ: Mercury (điều phối, không có phòng riêng), Saturn, Venus, Jupiter, Terra.
- Conversation: phòng Sảnh + phòng riêng mỗi bot, tin nhắn, phân trang 50 tin (`before=<id>`), đếm chưa đọc.
- Mercury 0.1: @mention → bot (nhiều bot theo thứ tự); không @ → bot vừa trả lời trong 10 phút; còn lại → chip chọn bot.
- REST `/api/bots|rooms|rooms/{id}/messages|prefs|panel/today|health`, WebSocket `/ws` (`message_created`, `bot_typing`).
- Giao diện React + TS + Vite + Tailwind v4, font Be Vietnam Pro offline:
  - 3 cột 264px | co giãn (nội dung ≤ 860px) | 320px; panel phải tự ẩn khi < 1280px, bật/tắt được.
  - Theme tối "không gian" (nền #0B0D14, sao mờ ở sidebar) + theme sáng; lưu trong DB.
  - Avatar hành tinh SVG tự vẽ (Mercury xám có hố, Terra lam/lục, Saturn có vành, Venus hồng, Jupiter dải màu + vết đỏ) + badge icon chức năng.
  - Bong bóng người dùng violet #8B5CF6; tin bot có avatar, tên màu nhấn, giờ; vạch ngày; card viền trái 3px theo màu bot; footer nguồn.
  - Composer: popover `@` (↑↓ Enter/Tab, Esc), Enter gửi, Shift+Enter xuống dòng, chip thao tác nhanh.
  - Danh sách ảo hoá (react-virtuoso), cuộn lên tải thêm, skeleton "đang xử lý…".
- Icon app tự thiết kế (hành tinh + quỹ đạo + vệ tinh): `assets/logo.svg`, `assets/icon.svg` → `assets/orbit.ico` (16, 20, 24, 32, 40, 48, 64, 128, 256 px).
- Desktop: pywebview (WebView2), 1400×880 (tối thiểu 1100×700), single-instance bằng named mutex + focus cửa sổ cũ; `--headless`, `--dev`.
- `scripts/build.ps1` (PyInstaller onedir --windowed + icon), `create_shortcut.ps1`, `dev.ps1`, `check_exe.ps1`, `make_icon.mjs`.
- Sửa crash BOM của `build_info.json`; mọi file cấu hình đọc `utf-8-sig`; cấu hình hỏng không làm crash; `crash.log` cho exe.

## Nghiệm thu (✅/❌ từng tiêu chí, kèm cách đã kiểm chứng)
1. ✅ `./scripts/dev.ps1` mở cửa sổ Orbit, có hot reload — chạy thật: process python có cửa sổ tiêu đề "Orbit" (pywebview, không phải trình duyệt), Vite 5173 trả 200, proxy `/api/health` qua Vite OK, trang có `/@vite/client` (HMR); chụp cửa sổ bằng PrintWindow thấy giao diện; đóng cửa sổ → Vite cũng dừng.
2. ✅ Bố cục đúng mục 5; đổi sáng/tối và khởi động lại vẫn nhớ — e2e đo sidebar 264px, panel 320px, có avatar SVG; e2e đổi theme → tải lại vẫn `light`; pytest `test_prefs_persist_across_restart` (app mới trên cùng DB). Đã tự xem ảnh chụp tối/sáng.
3. ✅ Copy `_template` → `modules/demo` có phòng Demo — pytest `test_copy_template_adds_room_without_code_change` (bot "Demo", `@demo`, phòng `dm:demo`, trả lời được).
4. ✅ `@ven` gợi ý Venus; Venus trả lời giữ chỗ; phòng riêng không cần @ — e2e (popover, Enter chọn, gửi, có tin của Venus; phòng Saturn gửi không @ và bấm chip).
5. ✅ 300 tin cuộn mượt, khởi động lại vẫn còn — e2e seed 300 tin: chỉ < 60 phần tử được render, cuộn lên tới "Tin nhắn mẫu số 1" < 15 giây; pytest đọc lại đủ 300 tin theo thứ tự sau khi khởi động lại.
6. ✅ `./scripts/build.ps1` → `Orbit.exe` có icon, single-instance — `scripts/check_exe.ps1` PASS: `build_info.json` không BOM, lần 1 có cửa sổ "Orbit", backend trả 5 module, lần 2 tự thoát (exit 0), chỉ 1 cửa sổ, đóng cửa sổ → process thoát, không có `crash.log`; timeout 60s mỗi bước.

Test tự động: pytest 23 ✅ · ruff ✅ · vitest 10 ✅ · tsc ✅ · e2e Playwright 8 ✅ · `check_secrets --all` sạch.

## Checklist nghiệm thu tay cho người dùng
- [ ] Double-click `D:\chatbot\dist\Orbit\Orbit.exe`: cửa sổ Orbit mở, icon hành tinh tím trên thanh tiêu đề và taskbar.
- [ ] Double-click lần nữa: không mở cửa sổ thứ hai, cửa sổ cũ được đưa lên trước.
- [ ] Ở Sảnh gõ `@ven` → chọn Venus → gửi; vào phòng Saturn bấm chip "Lịch hôm nay".
- [ ] Bấm nút ☀/☾ ở góc dưới sidebar, đóng rồi mở lại app: theme vẫn giữ.
- [ ] Chạy `./scripts/create_shortcut.ps1`, rồi chuột phải icon Orbit trên taskbar → Pin to taskbar.

## Cách chạy / build (lệnh chính xác)
```powershell
cd D:\chatbot
./scripts/dev.ps1                       # dev: cửa sổ Orbit + hot reload
./scripts/build.ps1                     # → dist\Orbit\Orbit.exe
./scripts/check_exe.ps1                 # kiểm chứng exe (timeout 60s)
./scripts/create_shortcut.ps1           # shortcut Start Menu + Desktop
cd backend; ..\.venv\Scripts\python -m pytest -q; ..\.venv\Scripts\ruff check .
cd ..\frontend; npm test; npm run e2e
```

## Quyết định đã tự đưa ra / thay đổi so với spec (kèm lý do)
- Saturn: icon `calendar-clock`, màu `#EAB308` theo bảng mục 3 (ví dụ manifest mục 4.3 ghi khác).
- Manifest được bỏ trống id/name/handle → lấy theo tên thư mục (để copy `_template` là chạy).
- Thêm type card nội bộ `bot_chips` (chip chọn bot của Mercury).
- Ô "Tìm…" 0.1 lọc phòng/bot; tìm trong tin nhắn để sau.
- Tailwind v4 + component tự viết, chưa dùng shadcn/ui CLI; Vitest 3.
- Icon app dùng bản nét đậm riêng (`icon.svg`) để rõ ở 16px và trên taskbar sáng.
- Chống BOM: script ghi file không BOM; Python đọc `utf-8-sig`; file `.ps1` giữ BOM cho PowerShell 5.1.
- Chi tiết: `docs/DECISIONS.md`.

## Vấn đề tồn đọng / rủi ro
- Mercury chưa phân loại tin không @ bằng từ khoá/Gemini (thuộc 0.2).
- Card renderer mới có `text`, `notice`, `bot_chips`; các type khác hiện card tạm (0.2 làm đủ + trang `/#/cards`).
- Panel phải chưa có dữ liệu thật (Calendar ở giai đoạn 1; nguồn/chờ xử lý ở 0.2).
- Bản exe ~ thư mục onedir; chưa ký số nên SmartScreen có thể cảnh báo lần đầu.
- Tài khoản GitHub: người dùng mất 2FA; push đang dựa vào credential Git đã lưu.

## Người dùng cần làm
- Chạy `./scripts/create_shortcut.ps1` trong PowerShell của bạn rồi ghim taskbar (Windows không cho script tự ghim).
- Điền `GEMINI_API_KEY`, `ORS_API_KEY`, `NOMINATIM_EMAIL` vào `D:\chatbot\.env` (cần cho 0.2).
- Khôi phục 2FA GitHub sớm.

## Commit: ead68e6 · Repo: https://github.com/trieutienthanh284/orbit-assistant

# PROGRESS — Orbit

Ký hiệu: `- [ ]` chưa làm · `- [~]` đang làm · `- [x]` xong · `- [!]` bị chặn: lý do.
Cập nhật sau mỗi checkpoint, kèm commit hash. Chạy tiếp: "Tiếp tục theo docs/PROGRESS.md".

## Bước 0 — Thiết lập
- [x] Kiểm tra công cụ: Python 3.12 (`py -3.12`), Node LTS 24, Git 2.52, gh (đã cài)
- [x] gh: chưa `gh auth login` được (người dùng mất 2FA); dùng credential Git đã lưu làm GH_TOKEN cho từng lệnh
- [x] Clone repo về `D:\chatbot`
- [x] Quét gitleaks toàn bộ lịch sử: 1 phát hiện, đã xác minh là dương tính giả (chuỗi giả trong test cũ, commit `0f21aa3`); không có dữ liệu cá nhân
- [x] Đổi tên repo `orbit-assistant` + public + description/topics (người dùng xác nhận dương tính giả, 15/12)
- [x] File riêng tư: `docs/private/PERSONAL_CONTEXT.md`, `config/profile.local.yaml`, `config/naming_rules.local.yaml`, `.env` (đã kiểm tra bị ignore)
- [x] `.env.example`
- [x] `scripts/check_secrets.py` + pre-commit/commit-msg hook
- [x] `docs/PROGRESS.md`, `docs/DECISIONS.md`
- [x] Commit + push Bước 0
- [x] Gửi danh sách việc làm song song

## Giai đoạn 0.1 — Khung app
- [x] Backend FastAPI + SQLite + migration core (`014a53f`)
- [x] Manifest cho 5 bot (trả lời giữ chỗ) + `_template`
- [x] UI 3 cột theo mục 5 (tối/sáng, avatar hành tinh SVG, @mention) (`30f2275`)
- [x] Lịch sử lưu và tải lại (phân trang 50, virtualization)
- [x] Cửa sổ pywebview, single-instance, `--headless`
- [x] Logo `assets/logo.svg` + `assets/icon.svg` → `assets/orbit.ico` (16–256px)
- [x] `Orbit.exe` (PyInstaller) + `scripts/create_shortcut.ps1` (người dùng tự chạy: Start Menu nằm trong %APPDATA%)
- [x] Sửa crash BOM `build_info.json` + đọc utf-8-sig + `crash.log` + `scripts/check_exe.ps1`
- Nghiệm thu:
  - [x] 1. `./scripts/dev.ps1` mở cửa sổ Orbit, hot reload (cửa sổ pywebview 'Orbit' + Vite HMR; đóng cửa sổ dừng cả Vite)
  - [x] 2. Bố cục đúng mục 5; sáng/tối nhớ sau khởi động lại (e2e + pytest)
  - [x] 3. Thêm `modules/demo` (copy `_template`) → có phòng Demo (pytest)
  - [x] 4. `@ven` gợi ý Venus; Venus trả lời giữ chỗ; phòng riêng không cần @ (e2e)
  - [x] 5. Seed 300 tin, cuộn tải thêm mượt; khởi động lại vẫn còn (e2e + pytest)
  - [x] 6. `./scripts/build.ps1` → `Orbit.exe` có icon, single-instance (`scripts/check_exe.ps1` PASS)
- [x] Báo cáo `docs/reports/phase-0.1.md` (`ead68e6`)
- [x] Giao diện mặc định gọn 1100×700 theo yêu cầu người dùng (spec v0.3): sidebar 232px/dải icon, panel ngăn trượt; e2e 10 ✅

## Giai đoạn 0.2 — Lõi dịch vụ
- [x] Module loader + `_template` + test không import chéo (`orbit/core/isolation.py`)
- [x] Bus + capability (`orbit/core/bus.py`, JSON Schema qua `/api/capabilities`)
- [~] LLM wrapper (structured output, retry, `llm_usage`) xong; chọn model qua models.list đã có code + test — chạy thật khi có `GEMINI_API_KEY`
- [x] Mercury (từ khóa → Gemini)
- [x] Block schema đủ type + card renderer + trang `/#/cards`
- [x] Vòng đời task + ngữ cảnh (F3)
- [x] Source Gateway + card duyệt nguồn
- [x] Terra: hồ sơ, địa chỉ nhà, nguồn, báo lỗi, token
- [x] geo (Nominatim + ORS + công thức mục 8)
- Nghiệm thu:
  - [x] 1. Demo gọi capability qua bus; test bắt vi phạm import chéo
  - [x] 2. Mercury định tuyến (có key: test với Gemini giả; chờ key thật để thử tay) / Terra báo thiếu key
  - [x] 3. Prompt chỉ chứa task đang mở; task đóng thành chip
  - [x] 4. Nguồn thử nghiệm: duyệt / thu hồi / báo lỗi đúng loại
  - [x] 5. Geocode địa chỉ nhà → `profile_confirm`; "@terra tôi chuyển nhà…"
  - [x] 6. Unit test công thức di chuyển + ước tính thô
- [x] Báo cáo `docs/reports/phase-0.2.md` (`8959b35`)

## Giai đoạn 1 — Saturn
- [ ] Hướng dẫn Phụ lục B (🛑 người dùng tự làm) → `secrets/google_client_secret.json`
- [~] Tạo lịch phụ "Orbit Test" ngay sau lần đăng nhập OAuth đầu tiên (người dùng đã đồng ý 15/12/2026) — code xong (`_ensure_test_calendar`), tự chạy khi đăng nhập
- [~] 1.1 OAuth + xem lịch (hôm nay/tuần/thứ 7, ngày lễ, sự kiện rảnh), panel phải dùng dữ liệu thật, xử lý `invalid_grant` — xong trên Google giả; chờ `google_client_secret.json` để đăng nhập thật
- [~] 1.2 Thêm sự kiện F5: đặt tên/màu/nhắc, extendedProperties, trùng giờ, hoàn tác, `sch_event_log`, test mock 3 nhóm — xong trên mock; chờ thử tay trên lịch "Orbit Test"
- [~] 1.3 Tự xếp lịch F6: 3 phương án + di chuyển, bản nháp 3 sự kiện, test hợp đồng capability — xong trên mock; chờ thử tay
- [ ] Báo cáo `docs/reports/phase-1.md`

## Giai đoạn 2 — Venus
- [x] 1. Khảo sát `docs/sources/moveek.md`, `momo.md` (robots, endpoint, cấu trúc `data-*`; trang `/phim/` trả 406 cho User-Agent của app → dùng trang khu vực + trang rạp)
- [x] 2. Adapter Moveek (`modules/cinema/sources/moveek.py`) + test parser trên fixtures local (không commit, tự bỏ qua khi thiếu) + Moveek giả cho test luồng
- [x] 3. `cin_cinemas`: tọa độ từ trang khu vực, địa chỉ từ JSON-LD trang rạp, cache 30 ngày (không cần geocode)
- [x] 4. F7 đầy đủ: khung giờ, "quanh tôi" 2,5 km, điểm gốc từ câu/nhà, sắp giờ → khoảng cách, giá vé, giờ kết thúc, footer nguồn, "Xem thêm suất"; đã thử với dữ liệu thật
- [~] 5. Dự phòng MoMo: adapter có, nhưng lịch chiếu MoMo cần vượt bot-guard → báo `blocked`, Terra hiện lỗi, Venus nói rõ; không vượt chặn
- [x] 6. [📅 Thêm vào lịch] → `schedule.create_event_draft` → bản nháp Saturn có đi/về (F9)
- [x] Báo cáo `docs/reports/phase-2.md`

## Giai đoạn 3 — Jupiter
- [ ] 1. Khảo sát Google Hotels, Agoda, Booking
- [ ] 2. Adapter từng nguồn
- [ ] 3. Gộp trùng; sắp nhóm giá → điểm → khoảng cách
- [ ] 4. Bán kính 10 km / nhiều địa điểm
- [ ] 5. Ngày từ `schedule.free_windows`
- [ ] 6. `room_table` phân trang, sắp xếp, link
- [ ] 7. [📅 Thêm vào lịch] (F9)
- [ ] Báo cáo `docs/reports/phase-3.md`

## Bàn giao
- [ ] Build `Orbit.exe` bản cuối
- [ ] README "Hướng dẫn sử dụng"
- [ ] Tag `v1.0.0`
- [ ] `docs/reports/final.md`

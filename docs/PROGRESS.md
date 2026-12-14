# PROGRESS — Orbit

Ký hiệu: `- [ ]` chưa làm · `- [~]` đang làm · `- [x]` xong · `- [!]` bị chặn: lý do.
Cập nhật sau mỗi checkpoint, kèm commit hash. Chạy tiếp: "Tiếp tục theo docs/PROGRESS.md".

## Bước 0 — Thiết lập
- [x] Kiểm tra công cụ: Python 3.12 (`py -3.12`), Node LTS 24, Git 2.52, gh (đã cài)
- [!] `gh auth login` — bị chặn: người dùng mất 2FA GitHub. Git vẫn push được nhờ credential đã lưu.
- [x] Clone repo về `D:\chatbot`
- [x] Quét gitleaks toàn bộ lịch sử: 1 phát hiện, đã xác minh là dương tính giả (chuỗi giả trong test cũ, commit `0f21aa3`); không có dữ liệu cá nhân
- [!] Đổi tên repo `orbit-assistant` + chuyển public + description/topics — chờ người dùng xác nhận phát hiện gitleaks là dương tính giả, và chờ `gh` có quyền
- [x] File riêng tư: `docs/private/PERSONAL_CONTEXT.md`, `config/profile.local.yaml`, `config/naming_rules.local.yaml`, `.env` (đã kiểm tra bị ignore)
- [x] `.env.example`
- [x] `scripts/check_secrets.py` + pre-commit/commit-msg hook
- [x] `docs/PROGRESS.md`, `docs/DECISIONS.md`
- [x] Commit + push Bước 0
- [ ] Gửi danh sách việc làm song song

## Giai đoạn 0.1 — Khung app
- [ ] Backend FastAPI + SQLite + migration core
- [ ] Manifest cho 5 bot (trả lời giữ chỗ)
- [ ] UI 3 cột theo mục 5 (tối/sáng, avatar hành tinh SVG, @mention)
- [ ] Lịch sử lưu và tải lại
- [ ] Cửa sổ pywebview, single-instance, `--headless`
- [ ] Logo `assets/logo.svg` + `assets/orbit.ico`
- [ ] `Orbit.exe` (PyInstaller) + shortcut Start Menu/Desktop
- Nghiệm thu:
  - [ ] 1. `./scripts/dev.ps1` mở cửa sổ Orbit, hot reload
  - [ ] 2. Bố cục đúng mục 5; sáng/tối nhớ sau khởi động lại
  - [ ] 3. Thêm `modules/demo` (copy `_template`) → có phòng Demo
  - [ ] 4. `@ven` gợi ý Venus; Venus trả lời giữ chỗ; phòng riêng không cần @
  - [ ] 5. Seed 300 tin, cuộn tải thêm mượt; khởi động lại vẫn còn
  - [ ] 6. `./scripts/build.ps1` → `Orbit.exe` có icon, single-instance
- [ ] Báo cáo `docs/reports/phase-0.1.md`

## Giai đoạn 0.2 — Lõi dịch vụ
- [ ] Module loader + `_template` + test không import chéo
- [ ] Bus + capability
- [ ] LLM wrapper (structured output, retry, `llm_usage`); chọn model qua models.list
- [ ] Mercury (từ khóa → Gemini)
- [ ] Block schema đủ type + card renderer + trang `/#/cards`
- [ ] Vòng đời task + ngữ cảnh (F3)
- [ ] Source Gateway + card duyệt nguồn
- [ ] Terra: hồ sơ, địa chỉ nhà, nguồn, báo lỗi, token
- [ ] geo (Nominatim + ORS + công thức mục 8)
- Nghiệm thu:
  - [ ] 1. Demo gọi capability qua bus; test bắt vi phạm import chéo
  - [ ] 2. Mercury định tuyến (có key) / Terra báo thiếu key
  - [ ] 3. Prompt chỉ chứa task đang mở; task đóng thành chip
  - [ ] 4. Nguồn thử nghiệm: duyệt / thu hồi / báo lỗi đúng loại
  - [ ] 5. Geocode địa chỉ nhà → `profile_confirm`; "@terra tôi chuyển nhà…"
  - [ ] 6. Unit test công thức di chuyển + ước tính thô
- [ ] Báo cáo `docs/reports/phase-0.2.md`

## Giai đoạn 1 — Saturn
- [ ] Hướng dẫn Phụ lục B (🛑 người dùng tự làm) → `secrets/google_client_secret.json`
- [ ] 1.1 OAuth + xem lịch (hôm nay/tuần/thứ 7, ngày lễ, sự kiện rảnh), panel phải dùng dữ liệu thật, xử lý `invalid_grant`
- [ ] 1.2 Thêm sự kiện F5: đặt tên/màu/nhắc, extendedProperties, trùng giờ, hoàn tác, `sch_event_log`, test mock 3 nhóm
- [ ] 1.3 Tự xếp lịch F6: 3 phương án + di chuyển, bản nháp 3 sự kiện, test hợp đồng capability
- [ ] Báo cáo `docs/reports/phase-1.md`

## Giai đoạn 2 — Venus
- [ ] 1. Khảo sát `docs/sources/moveek.md`, `momo.md`
- [ ] 2. Adapter Moveek + test parser (fixtures không commit)
- [ ] 3. `cin_cinemas` geocode + cache 30 ngày
- [ ] 4. F7 đầy đủ
- [ ] 5. Adapter dự phòng MoMo
- [ ] 6. [📅 Thêm vào lịch] → bản nháp Saturn (F9)
- [ ] Báo cáo `docs/reports/phase-2.md`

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

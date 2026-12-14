# CLAUDE.md — Orbit (trợ lý cá nhân đa bot, chạy local trên Windows)

## Đọc trước khi làm bất cứ việc gì
1. `docs/PROJECT_SPEC.md`: đặc tả đầy đủ, nguồn sự thật duy nhất.
2. `docs/private/PERSONAL_CONTEXT.md`: thông tin cá nhân (chỉ có trên máy, **không bao giờ commit**).
3. `docs/PROGRESS.md` và `docs/DECISIONS.md`: đang làm tới đâu, đã quyết định gì.

## Cách làm việc (chạy tự động)
- Chạy một mạch theo lộ trình mục 12 của spec. Không hỏi xác nhận kế hoạch.
- Chỉ dừng ở các **điểm dừng 🛑** liệt kê trong mục 13. Ở điểm dừng: hướng dẫn người dùng từng bước, rồi làm tiếp việc khác không bị chặn (nếu còn).
- Việc nhỏ mà spec chưa quy định: tự quyết theo hướng gần spec nhất, ghi một dòng vào `docs/DECISIONS.md`.
- Mỗi checkpoint:
  1. Chạy test (pytest, ruff, vitest, e2e).
  2. Chạy `python scripts/check_secrets.py`.
  3. Commit và push.
  4. Cập nhật `docs/PROGRESS.md`.
- Hết giai đoạn: ghi báo cáo vào `docs/reports/` và in nguyên văn ra.
- Người dùng nhắn "Tiếp tục theo docs/PROGRESS.md" thì đọc lại các file trên, `git log -5`, `git status`, rồi làm tiếp mục chưa xong đầu tiên.

## Giao tiếp
Trao đổi với người dùng bằng **tiếng Việt**. Tên biến, hàm, file bằng tiếng Anh. Chữ trên giao diện bằng tiếng Việt.

## Quy tắc kiến trúc (bắt buộc)
- Module nằm trong `backend/modules/<id>/`. Module **không import module khác**; chỉ giao tiếp qua `bus.request/publish` và capability. Có test kiểm tra quy tắc này.
- Thêm module mới = copy `backend/modules/_template/` và khai báo `manifest.yaml`. Không sửa module cũ.
- Module trả về **block JSON** (mục 4.5). Block có dữ liệu ngoài phải có `meta.sources` (tên nguồn + thời điểm lấy).
- Mọi truy cập web bên ngoài của app đi qua `core/sources.py` (duyệt nguồn, rate limit, cache, health). Không vượt captcha hay chặn truy cập.
- Gemini chỉ dùng để hiểu ý, trích tham số (structured output) và tóm tắt. Lọc, sắp xếp, tính toán, định dạng do code làm. Không gửi HTML thô cho LLM.
- Chỉ ghi Google Calendar sau khi người dùng xác nhận bản nháp. Test tự động dùng mock, không ghi vào lịch thật.
- Lưu thời gian dạng UTC, hiển thị theo `Asia/Ho_Chi_Minh`.

## Repo PUBLIC: bảo mật & quyền riêng tư
- Không bao giờ commit: `.env`, `secrets/`, `config/settings.yaml`, `config/*.local.yaml`, `docs/private/`, `.orbit/`, `*.db`, log, `dist/`, `build/`, `node_modules/`, fixtures HTML/JSON của trang bên thứ ba.
- Không đưa dữ liệu cá nhân vào code, test, docs, commit message: địa chỉ, email, lịch thật, môn học. Ví dụ và test dùng dữ liệu giả.
- `check_secrets.py` là pre-commit hook. Script báo lỗi thì sửa nguyên nhân, **không** dùng `--no-verify`.
- Lỡ đẩy bí mật lên: dừng ngay (🛑), báo người dùng thu hồi/đổi key. Không tự viết lại lịch sử khi chưa được đồng ý.

## Lệnh thường dùng (PowerShell, tại `D:\chatbot`)
- Dev: `./scripts/dev.ps1` · Headless (để test e2e): `python -m orbit --headless`
- Test: `cd backend; pytest -q` · `ruff check backend` · `cd frontend; npm test` · `npm run e2e`
- Build exe: `./scripts/build.ps1` → `dist\Orbit\Orbit.exe` · Shortcut: `./scripts/create_shortcut.ps1`

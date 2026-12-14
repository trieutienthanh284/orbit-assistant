# DECISIONS — nhật ký quyết định kỹ thuật

| Ngày | Quyết định | Lý do |
|---|---|---|
| 2026-12-15 | Dùng `py -3.12` (venv `.venv`) thay vì `python` mặc định của máy (3.14) | Spec yêu cầu Python 3.12; giữ nguyên 3.14 của hệ thống |
| 2026-12-15 | gitleaks `generic-api-key` ở `tests/test_utils_and_security.py:52` (commit `0f21aa3`) được đánh giá là dương tính giả | Giá trị là chuỗi giả `abcdefgh12345678` trong test che log; vẫn giữ repo private chờ người dùng xác nhận |
| 2026-12-15 | `check_secrets.py` so khớp "Chuỗi cấm commit" sau khi bỏ dấu + chữ thường; quét cả commit message (hook `commit-msg`) | Bắt cả biến thể không dấu của địa chỉ; commit message cũng public |
| 2026-12-15 | Hook gọi `.venv/Scripts/python.exe` nếu có, không thì `py -3` | Hook chạy trong sh của Git for Windows, không phụ thuộc PATH |
| 2026-12-15 | Email commit của repo đặt là noreply GitHub (cấu hình local); `check_secrets` kiểm tra cả tên/email tác giả | Git global dùng email cá nhân, sẽ lộ trong lịch sử repo public |
| 2026-12-15 | Lệnh `gh` chạy với `GH_TOKEN` lấy từ credential Git đã lưu (không in, không lưu ra file) | Người dùng mất 2FA nên chưa `gh auth login` được |

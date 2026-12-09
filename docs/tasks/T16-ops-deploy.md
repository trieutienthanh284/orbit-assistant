# T16 — Vận hành: chạy 24/7, log, đóng gói

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| Vận hành | T08 (làm sớm được); khuyến nghị sau T15 | **Kết thúc bằng: anh chọn nơi chạy** | PyPI + web để khảo sát | M |

## Làm
1. `Dockerfile` + `docker-compose.yml` (mount `data/`, `config/settings.yaml`, đọc `.env` từ máy chủ — không copy bí mật vào image).
2. Log ra file xoay vòng trong `logs/` (vẫn che bí mật), lệnh `/status` (uptime, phiên bản, module, dịch vụ, lỗi gần nhất).
3. Tắt an toàn (đóng DB, scheduler), tự khởi động lại khi lỗi (restart policy).
4. `docs/DEPLOY.md`: so sánh nơi chạy (máy cá nhân luôn bật, VPS giá rẻ, gói miễn phí của nhà cung cấp đám mây...) —
   chi phí, độ khó, giới hạn; cách cập nhật khi `main` có code mới; sao lưu `data/`.
5. `docs/LIVE-CHECKLIST.md`: danh sách thử thật từng kênh sau khi triển khai.

## Tiêu chí hoàn thành
- [ ] Build image thành công trong môi trường task (nếu có Docker; không có thì ghi rõ và kiểm tra cú pháp).
- [ ] pytest, ruff, check_secrets xanh. Báo cáo `CHỜ ANH CHỌN NƠI CHẠY` kèm khuyến nghị.

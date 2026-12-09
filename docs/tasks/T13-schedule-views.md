# T13 — Bộ hẹn giờ + module `schedule`: xem lịch & bản tin buổi sáng

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #schedule | T12 | — | Chỉ PyPI | M |

## Làm
1. `services/scheduler/` — dịch vụ `SCHEDULER` (job hằng ngày/hằng tuần/cuối tháng theo múi giờ của bot,
   module tự đăng ký job; start/close theo vòng đời dịch vụ của T02 — nếu T02 chưa xong, tự thêm vòng đời tối thiểu
   và ghi vào báo cáo). Thiết kế sẵn để giai đoạn 2 (nhắc nhở, báo cáo cuối tháng) dùng lại.
2. `modules/schedule/`:
   - `/lich homnay`, `/lich tuan`, `/lich ngay <dd/mm>`: embed theo ngày, giờ địa phương, đánh dấu sự kiện trùng giờ.
   - Bản tin buổi sáng (mặc định 07:00, cấu hình `schedule.options.digest_time`) đăng vào #schedule.
   - Khối nguồn: "Google Calendar (<calendar_id>) — lấy lúc …".
3. `schedule.enabled: true` trong `settings.example.yaml`.

## Tiêu chí hoàn thành
- [ ] Test offline với `InMemoryCalendar`: định dạng ngày/tuần, phát hiện trùng, job đăng ký đúng giờ.
- [ ] pytest, ruff, check_secrets xanh. Báo cáo có "Thử thật".

# Bảng task

> Nguồn sự thật về tiến độ. Mỗi task do **một khung chat Claude Code** thực hiện, theo đúng card trong `docs/tasks/`.
> Task tự cập nhật dòng của mình khi kết thúc. Chat tổng đọc bảng này + báo cáo để sinh prompt task kế tiếp.

Trạng thái: ⬜ chưa làm · ⏭️ tiếp theo · ✅ xong · ⚠️ xong một phần · ⛔ bị chặn · ⏸️ chờ anh duyệt/chọn

## Giai đoạn 1 — Ba kênh cốt lõi

| ID | Task | Phòng ban | Phụ thuộc | Cổng (cần anh) | Trạng thái | Báo cáo |
|---|---|---|---|---|---|---|
| T01 | Nền móng: repo, kiến trúc module, Gemini, ghi nguồn, bảo mật | Nền móng | — | — | ✅ 08/12/2026 | [T01](tasks/reports/T01.md) |
| T02 | [Lưu trữ SQLite + danh bạ nguồn + logic cổng duyệt](tasks/T02-storage-source-gate.md) | Hạ tầng tra cứu | T01 | — | ⏭️ | |
| T03 | [Giao diện duyệt nguồn trên Discord + `/sources`](tasks/T03-approval-ui.md) | Hạ tầng tra cứu | T02 | — | ⬜ | |
| T04 | [Bộ tải HTTP dùng chung](tasks/T04-http-fetcher.md) | Hạ tầng tra cứu | T02 | — | ⬜ | |
| T05 | [Hiểu câu hỏi tiếng Việt → truy vấn](tasks/T05-query-parser.md) | Hạ tầng tra cứu | T01 | — | ⬜ | |
| T06 | [Khảo sát nguồn suất chiếu → ADR-001](tasks/T06-cinema-source-spike.md) | #cinema-booking | — | Duyệt nguồn phim | ⬜ | |
| T07 | [Adapter & bộ gộp suất chiếu](tasks/T07-cinema-adapters.md) | #cinema-booking | T04, T06 + duyệt | — | ⬜ | |
| T08 | [Module `cinema`](tasks/T08-cinema-module.md) | #cinema-booking | T03, T05, T07 | — | ⬜ | |
| T09 | [Khảo sát nguồn phòng → ADR-002](tasks/T09-room-source-spike.md) | #room-booking | — | Duyệt nguồn phòng (+ khóa API) | ⬜ | |
| T10 | [Adapter & bộ gộp phòng](tasks/T10-room-adapters.md) | #room-booking | T04, T09 + duyệt | — | ⬜ | |
| T11 | [Module `room`](tasks/T11-room-module.md) | #room-booking | T03, T05, T10 | — | ⬜ | |
| T12 | [Dịch vụ Google Calendar + bản giả lập](tasks/T12-calendar-service.md) | #schedule | T01 | (Dùng thật: OAuth Google) | ⬜ | |
| T13 | [Bộ hẹn giờ + xem lịch + bản tin sáng](tasks/T13-schedule-views.md) | #schedule | T12 | — | ⬜ | |
| T14 | [Tự điền lịch + cảnh báo trùng](tasks/T14-schedule-autofill.md) | #schedule | T13 | — | ⬜ | |
| T15 | [Xếp lịch thông minh](tasks/T15-smart-scheduling.md) | #schedule | T14 | — | ⬜ | |
| T16 | [Vận hành: chạy 24/7, log, đóng gói](tasks/T16-ops-deploy.md) | Vận hành | T08 (khuyến nghị sau T15) | Chọn nơi chạy | ⬜ | |

### Thứ tự đề xuất
`T02 → T03 → T04 → T05 → T06 ⏸️ → T07 → T08 → T09 ⏸️ → T10 → T11 → T12 → T13 → T14 → T15 → T16`

Chạy song song được (nếu muốn nhanh hơn, mỗi task vẫn là một khung chat riêng):
- **T05**, **T06**, **T09**, **T12** không phụ thuộc nhau và không phụ thuộc T02–T04.
- Không chạy song song hai task cùng sửa phần dùng chung (`core/`, `bootstrap.py`) — ví dụ T02 và T03.

## Giai đoạn 2 — Mở rộng (card chi tiết sẽ viết trước khi bắt đầu)

| ID | Task | Ý chính |
|---|---|---|
| T17 | Hồ sơ sở thích & tiêu chí mặc định | Dịch vụ `preferences` + module `profile`; `cinema`/`room` tự điền khu vực, rạp, hạng ghế, ngân sách |
| T18 | Dịch vụ Google Sheets | Ghi/đọc bảng chỉ số, dùng chung OAuth với Calendar |
| T19 | Module `meter`: đọc số qua ảnh | Ảnh đồng hồ điện/công-tơ-mét → Gemini đọc số → anh xác nhận → Sheets; phát sự kiện `odometer.updated`, `electricity.updated` |
| T20 | Module `maintenance` | Nghe `odometer.updated`; chạm ngưỡng → tìm khe cuối tuần (dùng `slots.py` của T15) → đề xuất lịch bảo dưỡng |
| T21 | Module `reminders` | Nhắc nhở định kỳ do anh tạo, lưu bền trong SQLite, dùng `SCHEDULER` |
| T22 | Module `reports` | Ngày cuối tháng: biểu đồ tiêu thụ điện từ Sheets gửi lên Discord |

## Giai đoạn 3 — Nâng cao (định hướng)
T23 bộ định tuyến hội thoại (Gemini function calling) · T24 khoảng cách thực tế (geocoding) cho "quanh tôi" ·
T25 dashboard trạng thái & quota API.

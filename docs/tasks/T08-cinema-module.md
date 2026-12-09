# T08 — Module `cinema` (kênh #cinema-booking)

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #cinema-booking | T03, T05, T07 | — | Chỉ PyPI | M |

## Mục tiêu
Anh nhắn tự nhiên trong #cinema-booking và nhận danh sách suất chiếu đúng định dạng yêu cầu.

## Làm
`modules/cinema/` (`module.py` mỏng, logic trong `handlers.py`, định dạng trong `formatters.py`):
1. Tin nhắn trong kênh (lọc bằng `should_handle`) → hiện "đang gõ" → `QueryParser` → nếu không phải truy vấn phim
   hoặc thiếu tên phim → hỏi lại ngắn gọn.
2. `CinemaAggregator` (cổng duyệt tự bật khi cần) → lọc theo khung giờ & khu vực → sắp theo giờ.
   Khu vực: rạp có quận/địa chỉ khớp khu vực anh nêu lên trước, còn lại trong thành phố theo sau.
3. Định dạng **đúng yêu cầu**, mỗi suất một dòng:
   `🎬 <Tên phim> – 🕗 20:15 (2D phụ đề) – 📍 <Rạp>, <Quận>` + link đặt vé (gom gọn theo rạp nếu quá dài);
   dòng đầu tóm tắt truy vấn đã hiểu (ngày, khung giờ, khu vực, các giả định); cuối là khối **Nguồn dữ liệu**.
4. Không có suất phù hợp → nói rõ + gợi ý suất gần nhất ngoài khung giờ hoặc ngày khác (nếu nguồn trả về).
   Nguồn lỗi → vẫn trả phần có được + ghi nguồn nào lỗi.
5. Tùy chọn module: `max_results` (mặc định 20). Bật `cinema.enabled: true` trong `settings.example.yaml` khi xong.

## Tiêu chí hoàn thành
- [ ] Test offline end-to-end của handler với parser giả + aggregator giả, gồm đúng câu mẫu trong yêu cầu:
      *"Tối nay từ 8 giờ đổ đi tôi cần xem phim XXX, tôi đang ở vị trí Y"*.
- [ ] Test định dạng (đúng mẫu, có khối nguồn, chia tin nhắn < 2000 ký tự).
- [ ] pytest, ruff, check_secrets xanh. Báo cáo có mục "Thử thật".

# T09 — Khảo sát nguồn phòng nghỉ (spike) → ADR-002

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #room-booking | — (chạy song song được) | **Kết thúc bằng: anh duyệt nguồn (+ có thể cần khóa API)** | Web các dịch vụ | M |

## Mục tiêu
Chọn cách lấy **giá phòng + phòng trống** khách sạn/homestay theo khu vực & ngày, hợp lệ và khả thi cho dùng cá nhân.

## Làm
1. Khảo sát: SerpApi Google Hotels (gói miễn phí theo tháng), Agoda (chương trình đối tác), Booking.com Demand API
   (đối tác), Traveloka, Airbnb, các lựa chọn khác nếu thấy.
2. Với mỗi lựa chọn: cách đăng ký, chi phí & hạn mức, dữ liệu có (tên, loại hình, giá/đêm, tổng giá, địa chỉ,
   đánh giá, link), có lọc theo ngày & số khách không, điều khoản, độ phủ Hà Nội.
3. Lấy response mẫu (từ tài liệu chính thức nếu không có khóa) → cắt gọn → `tests/fixtures/rooms/<source>/`.
4. `docs/decisions/ADR-002-room-sources.md` (`Proposed`): so sánh, đề xuất chính + dự phòng, `SourceSpec`,
   tên biến bí mật cần có (ví dụ `SERPAPI_API_KEY`) và cách lấy.

## Mạng
Như T06: ưu tiên WebFetch/WebSearch; thiếu tên miền thì ghi rõ trong "Cần anh làm", không đoán dữ liệu.

## Tiêu chí hoàn thành
- [ ] ADR-002 + fixture (hoặc lý do không có).
- [ ] Báo cáo `✅ Hoàn thành — CHỜ DUYỆT NGUỒN`, nêu rõ anh cần đăng ký/khóa gì.

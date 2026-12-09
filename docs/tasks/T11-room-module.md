# T11 — Module `room` (kênh #room-booking)

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #room-booking | T03, T05, T10 | — | Chỉ PyPI | M |

## Làm
`modules/room/` (handlers/formatters tách riêng):
1. Tin nhắn trong #room-booking → `QueryParser` → thiếu ngày/khu vực → hỏi lại ngắn → `RoomAggregator`.
2. Trình bày **dễ nhìn nhất trên cả điện thoại**: Discord embed, mỗi chỗ ở một mục:
   tiêu đề `1. <Tên> · ★4.5`, nội dung `💰 650.000đ/đêm (tổng 1.300.000đ) · 📍 <Địa chỉ> · [Xem/đặt](link)`.
   Sắp theo giá tăng dần (đổi được bằng nút: giá / đánh giá); dòng đầu tóm tắt truy vấn đã hiểu;
   chân là khối **Nguồn dữ liệu**. Không gửi được embed → dự phòng dạng văn bản cùng cấu trúc
   `Tên – Giá phòng – Địa chỉ`.
3. Tùy chọn module: `max_results` (mặc định 10). Bật `room.enabled: true` trong `settings.example.yaml` khi xong.

## Tiêu chí hoàn thành
- [ ] Test offline handler (parser giả + aggregator giả) với câu mẫu
      *"Tìm homestay Tây Hồ 2 đêm từ thứ 6, dưới 800k/đêm, 2 người"*; test định dạng & giới hạn embed.
- [ ] pytest, ruff, check_secrets xanh. Báo cáo có mục "Thử thật".

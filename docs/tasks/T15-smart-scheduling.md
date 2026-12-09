# T15 — Xếp lịch thông minh theo lịch trống

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #schedule | T14 | — | Chỉ PyPI | M |

## Mục tiêu
*"Tôi cần 1 lịch bảo dưỡng xe khoảng 2 tiếng, di chuyển 30 phút, tại <địa chỉ>, trong tuần này"* → bot tìm khe
trống, đề xuất, ghi Calendar, báo lại.

## Làm
1. Thuật toán **thuần** `find_free_slots(busy, window, duration, travel_before, travel_after, allowed_hours,
   granularity=15 phút) -> list[Slot]` + xếp hạng (sớm nhất, đúng ngày/khung anh muốn, tránh đêm khuya).
   Đặt trong `services/calendar/slots.py` để giai đoạn 2 (bảo dưỡng xe) dùng lại.
2. Ý định `find_slot` (T14 đã phân loại) → trích `SlotRequest` (thời lượng, di chuyển, địa điểm, khoảng ngày, ràng buộc).
3. Đề xuất 3 khe bằng nút → chọn → tạo sự kiện chính (+ khối "Di chuyển" trước/sau nếu
   `schedule.options.create_travel_blocks`, mặc định true) → báo lại tóm tắt + link.

## Tiêu chí hoàn thành
- [ ] Test thuật toán phong phú (ranh giới, sự kiện chồng nhau, cả ngày, qua đêm, không có khe).
- [ ] Test luồng đầy đủ với LLM giả + `InMemoryCalendar`.
- [ ] pytest, ruff, check_secrets xanh. Báo cáo có "Thử thật".

# T14 — Tự điền lịch từ tin nhắn + cảnh báo trùng giờ

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #schedule | T13 | — | Chỉ PyPI | M |

## Làm
Trong `modules/schedule/`:
1. Tin nhắn thường trong #schedule → Gemini phân loại ý định: `add_event` / `find_slot` (để T15) / `view` / khác.
2. `add_event`: trích `EventDraft` (tiêu đề, bắt đầu, kết thúc hoặc thời lượng, địa điểm, ghi chú) — schema thô +
   bước chuyển đổi thuần có test, "bây giờ" được tiêm vào (giống T05).
3. Kiểm tra trùng bằng `find_conflicts` → thẻ xác nhận: nội dung sự kiện + cảnh báo trùng (liệt kê sự kiện bị trùng).
   Nút **✅ Thêm · ✏️ Sửa (modal) · ❌ Hủy** (+ **Vẫn thêm** khi có trùng). Chỉ chủ sở hữu bấm.
4. Sau khi tạo: báo lại kèm link sự kiện. `find_slot` chưa làm thì trả lời "sắp có" (T15).

## Tiêu chí hoàn thành
- [ ] Test offline (LLM giả + `InMemoryCalendar`): trích xuất, trùng/không trùng, từng nút, modal sửa.
- [ ] pytest, ruff, check_secrets xanh. Báo cáo có "Thử thật".

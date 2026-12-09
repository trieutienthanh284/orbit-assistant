# T10 — Adapter & bộ gộp phòng nghỉ

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #room-booking | T04, T09 + **ADR-002 đã duyệt** | Prompt ghi nguồn đã duyệt; khóa API nằm ở máy anh/env, không cần trong task | Chỉ PyPI | L |

## Làm
`services/rooms/` — dịch vụ `ROOMS`:
- Model `Lodging`: name, type (hotel/homestay/apartment/khác), price_per_night_vnd, total_price_vnd, address,
  district, rating, reviews, url, source_key. `RoomQuery`: city, area, check_in, check_out, guests, budget_max_vnd.
- `LodgingSource` (Protocol) + adapter cho từng nguồn đã duyệt (qua `HttpFetcher`), đọc khóa từ `Secrets`
  (thêm trường + tên biến rỗng vào `.env.example`). Thiếu khóa → nguồn tự tắt, báo rõ, không làm hỏng nguồn khác.
- Quy đổi tiền về VND nếu nguồn trả ngoại tệ (ghi rõ tỷ giá/giả định vào kết quả).
- `RoomAggregator.search(query, ctx) -> RoomResult(lodgings, provenance, errors)`; đăng ký `SourceSpec`; ADR-002 → `Accepted`.

## Tiêu chí hoàn thành
- [ ] Test offline từ fixture; test thiếu khóa; test lọc ngân sách & gộp trùng.
- [ ] pytest, ruff, check_secrets xanh. Không test nào gọi mạng thật.

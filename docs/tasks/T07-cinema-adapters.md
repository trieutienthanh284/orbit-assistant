# T07 — Adapter & bộ gộp suất chiếu

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #cinema-booking | T04, T06 + **ADR-001 đã được duyệt** | Prompt phải ghi danh sách nguồn đã duyệt | Chỉ PyPI | L |

## Mục tiêu
Lấy suất chiếu từ các nguồn đã duyệt về **một định dạng chung**.

## Làm
`services/cinema/` — dịch vụ `CINEMA`:
- Model: `Cinema` (name, chain, address, district, city, url), `Showtime` (movie_title, cinema, start có tz,
  format, language, booking_url, source_key).
- `ShowtimeQuery` (title, city, start, end, area) — tạo từ `LookupQuery` của T05.
- `CinemaSource` (Protocol): `spec: SourceSpec`, `async search(query, fetcher, ctx) -> list[Showtime]`.
- Một adapter cho mỗi nguồn **đã duyệt** (ghi trong prompt), parse bằng fixture của T06; mọi request qua `HttpFetcher`.
- Khớp tên phim không dấu/không phân biệt hoa thường (`normalize_vi`, `title_matches`) — tiếng Việt & tên gốc.
- `CinemaAggregator.search(query, ctx) -> CinemaResult(showtimes, provenance: list, errors: dict[source, str])`:
  chạy song song, gộp trùng, **một nguồn lỗi không làm hỏng kết quả nguồn khác**.
- Đăng ký `SourceSpec` của nguồn đã duyệt vào `SourceRegistry` trong bootstrap. Cập nhật ADR-001 → `Accepted`.

## Không làm
Module kênh, định dạng tin nhắn (T08).

## Tiêu chí hoàn thành
- [ ] Test offline từ fixture cho từng adapter; test gộp/khử trùng/lỗi một nguồn; test khớp tên có dấu/không dấu.
- [ ] pytest, ruff, check_secrets xanh. Không test nào gọi mạng thật.

# T06 — Khảo sát nguồn suất chiếu (spike) → ADR-001

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #cinema-booking | — (chạy song song được) | **Kết thúc bằng: anh duyệt nguồn** | Web các rạp (xem dưới) | M |

## Mục tiêu
Chọn được nguồn suất chiếu cho Hà Nội **khả thi và hợp lệ**, có dữ liệu mẫu để task sau code offline.

## Làm
1. Khảo sát: Moveek, MoMo (lịch chiếu), CGV, Lotte Cinema, Beta Cinemas, Galaxy, BHD Star, Cinestar,
   Trung tâm Chiếu phim Quốc gia, International Showtimes API (trả phí).
2. Với mỗi nguồn, ghi: độ phủ rạp ở Hà Nội; cách lấy dữ liệu (HTML tĩnh / JSON nhúng / endpoint JSON / cần chạy JS);
   trường có được (phim, rạp, địa chỉ/quận, giờ, định dạng 2D/3D, phụ đề/lồng tiếng, link đặt vé);
   robots.txt & điều khoản; độ ổn định; chi phí.
3. Lưu mẫu dữ liệu đã **cắt gọn** (chỉ phần cần parse) vào `tests/fixtures/cinema/<source>/` + `README.md` ghi
   URL & thời điểm lấy.
4. Viết `docs/decisions/ADR-001-cinema-sources.md`: bảng so sánh, **đề xuất nguồn chính + dự phòng**,
   `SourceSpec` đề xuất (key, tên, domains), rủi ro. Trạng thái ADR: `Proposed`.

## Không làm
Không viết adapter chính thức, không đăng ký nguồn vào code (chờ anh duyệt).

## Mạng
Môi trường mặc định chỉ mở PyPI. Ưu tiên dùng công cụ WebFetch/WebSearch. Nếu cần shell gọi trực tiếp mà bị chặn:
ghi đúng danh sách tên miền cần mở vào báo cáo (mục "Cần anh làm"), làm phần còn lại bằng WebFetch, không đoán dữ liệu.

## Tiêu chí hoàn thành
- [ ] ADR-001 đủ bảng so sánh + đề xuất + SourceSpec.
- [ ] Có fixture cho nguồn đề xuất (hoặc ghi rõ vì sao không lấy được).
- [ ] Báo cáo trạng thái `✅ Hoàn thành — CHỜ DUYỆT NGUỒN`, liệt kê nguồn cần anh duyệt.

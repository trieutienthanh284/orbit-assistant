# Nguồn: Moveek (moveek.com) — nguồn chính của Venus

Khảo sát: 15/12/2026, bằng trình duyệt (xem HTML + tab Network). Không chứa dữ liệu cá nhân.

## robots.txt
Cấm: `/mua-ve/…` (trừ `/mua-ve/` gốc), `/dat-ve/`, `/thanh-toan`, `/thong-tin-ve/`, `/booking/`, `/showtime/`,
`/region`, `/login`, `/tim-kiem/`. **Venus chỉ đọc các đường dẫn được phép** dưới đây; link `/booking/<id>`
chỉ đưa cho người dùng bấm, app không tự mở.

## Endpoint dùng
| Mục đích | Request | Ghi chú |
|---|---|---|
| Phim đang chiếu | `GET /dang-chieu/` | Link `a[href^="/phim/<slug>/"]`; tên phim ở `img[alt]` / `<p>` bên trong |
| Suất chiếu 1 phim, 1 ngày | `GET /phim/<slug>/?date=YYYY-MM-DD` + cookie `region=<id>` | HTML render sẵn (xem dưới). Hà Nội = `9`, TP.HCM = `1` (danh sách: `GET /fragments/regions`) |
| Giá vé | `POST /api/booking/v1/showtimes/prices` body `{"showtimeIds": [<reference>…]}` (≤ 100 id/lần) | → `{"prices": {"<reference>": 60000}}`; suất không bán qua Moveek thì không có giá |
| Thông tin rạp | `GET /rap/<slug>/` | JSON-LD `@type: MovieTheater`: `address.streetAddress`, `geo.latitude/longitude` |
| Danh sách rạp khu vực | `GET /rap-khu-vuc/ha-noi/` | `a[data-cinema-row]` có `data-cinema-slug`, `data-cinema-name`, `data-lat`, `data-lng`, `data-cineplex` |

## Cấu trúc HTML trang phim (`/phim/<slug>/?date=…`)
- Thông tin phim: JSON-LD `@type: Movie` (`name`, `duration` nếu có); thời lượng cũng hiện dạng "124 phút".
- Mỗi rạp: `details[data-cinema-row="<id>"]` với `data-cineplex`, `data-lat`, `data-lng`;
  tên rạp ở `a[href^="/rap/<slug>"]`, quận/phường ở `span.text-xs` kế bên.
- Mỗi định dạng: `div[data-format="2d-sub-vi"] > p` (nhãn: "2D Phụ Đề Việt", "2D Lồng Tiếng", "IMAX 2D Phụ Đề Việt"…).
- Mỗi suất: `a[data-starts-at="2026-12-15T19:30:00+07:00"]` với `data-reference` (id suất, dùng để lấy giá),
  `data-format`, `data-sell` (`moveek` = bán qua Moveek); `data-past="1"` = đã chiếu.
- Không có số ghế còn trống.

## Truy cập từ app (User-Agent thật của Orbit)
Kiểm tra 15/12/2026 với User-Agent `Orbit/0.1 (...)`:
| Đường dẫn | Kết quả |
|---|---|
| `/phim/<slug>/` | **406 Not Acceptable** (chặn client không phải trình duyệt) → **không dùng**, không giả User-Agent |
| `/rap-khu-vuc/ha-noi/`, `/rap/<slug>/?date=…`, `/dang-chieu/` | 200 |
| `POST /api/booking/v1/showtimes/prices` | 200 |

→ Adapter `moveek` dùng **trang khu vực** (danh sách rạp + tọa độ) và **trang rạp** (suất chiếu theo phim).
Mỗi lần tra chỉ đọc tối đa `cinema.max_cinemas` rạp gần điểm gốc nhất (mặc định 10) để giữ rate limit.

## Giới hạn & rủi ro
- Không có API JSON công khai cho suất chiếu; parse HTML theo `data-*` (ổn định hơn class CSS).
- Khu vực lấy từ cookie `region` — sai cookie sẽ ra rạp TP.HCM (kiểm tra `section[data-region]`).
- Rate limit của app: 1 request / 2 giây / domain; cache suất chiếu 30 phút, thông tin rạp 30 ngày.
- Đổi cấu trúc (mất `data-starts-at`) → `layout_changed`; Terra báo và chỉ file `modules/cinema/sources/moveek.py`.

## Trang rạp (`/rap/<slug>/?date=…`) — dùng cho adapter dự phòng `moveek_cinema`
`section[data-cinema-id]` → `div[data-date]` → `details[data-movie-row="<id>"]` (mỗi phim: `a[href^="/phim/<slug>/"]`
là tên phim, kèm chữ "124 phút · Thể loại") → `div[data-format]` → `a[data-starts-at]` như trang phim.
Không phụ thuộc cookie khu vực.

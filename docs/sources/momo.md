# Nguồn: MoMo Cinema (momo.vn/cinema) — dự phòng (đang **blocked**)

Khảo sát: 15/12/2026. Không chứa dữ liệu cá nhân.

## robots.txt
Cho phép `/cinema/…`; cấm `/_next/` (trừ static), `/tim-kiem`, một số trang giao dịch.

## Kết quả
- Trang Next.js: `__NEXT_DATA__.props.pageProps` có `dataCinemaMaster` (thành phố, chuỗi rạp), `dataMoviesNow`,
  `dataCineplexDetail` — **không có suất chiếu**.
- Suất chiếu tải phía client: `POST https://aws.momo.vn/momovn-cinema/public/v2/cinema/film/session`,
  **gọi sau** `https://aws.momo.vn/momovn-api/public/v2/momo-bot-guard/challenge` (cơ chế chống bot).
- `GET …/ci-cinema/loadMore?apiCityId=50…` gọi thẳng trả `{"Error":{"Code":1001,"Message":"BadRequest"}}`
  (cần tham số/khóa nội bộ).

## Quyết định
Theo quy tắc dự án (**không vượt captcha / cơ chế chặn**), nguồn MoMo được đăng ký nhưng đánh dấu `blocked`
cho suất chiếu. Adapter `modules/cinema/sources/momo.py` chỉ đọc `__NEXT_DATA__` (danh sách phim đang chiếu)
và báo `blocked` khi cần suất chiếu, để Terra hiển thị đúng trạng thái.

Phương án dự phòng thực tế khi Moveek trang phim hỏng: adapter `moveek_cinema` đọc trang rạp
`/rap/<slug>/?date=…` (cùng cấu trúc `data-starts-at`) cho các rạp gần nhất. Khi có nguồn thay thế hợp lệ
(trang chuỗi rạp), thêm adapter mới vào `modules/cinema/sources/` và thứ tự nguồn trong config.

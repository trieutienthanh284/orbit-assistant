# T05 — Hiểu câu hỏi tiếng Việt thành truy vấn có cấu trúc

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| Hạ tầng tra cứu | T01 (chạy song song được với T02–T04) | — | Chỉ PyPI | M |

## Mục tiêu
Biến câu như *"Tối nay từ 8 giờ đổ đi tôi cần xem phim XXX, tôi đang ở Cầu Giấy"* thành dữ liệu chính xác
(khoảng thời gian có múi giờ, khu vực, tên phim...).

## Làm
`services/query/` — dịch vụ `QUERY_PARSER`:
- `LookupQuery` (pydantic): `kind` (`cinema` | `room` | `unknown`), `title`, `start`, `end` (datetime có tz),
  `area`, `city` (mặc định `config.default_city`), `budget_max_vnd`, `guests`, `check_in`, `check_out` (date),
  `raw_text`, `assumptions: list[str]` (bot tự giả định gì — để hiển thị cho anh).
- LLM trả schema **thô** (chuỗi ISO giờ địa phương, số...) qua `llm.generate_json`; hàm chuyển đổi
  **thuần, có test** biến thành `LookupQuery` và kiểm tra hợp lệ (end > start, check_out > check_in, ngân sách > 0).
- `QueryParser(llm, tz, default_city, now=callable)`: prompt chèn "bây giờ" (ngày, thứ, giờ) và quy ước:
  "tối nay" = 18:00–23:59 hôm nay; "từ 8 giờ" trong ngữ cảnh tối = 20:00; "đổ đi" = tới hết ngày;
  "cuối tuần" = thứ 7–CN sắp tới; "800k" = 800.000 VND; không rõ → để trống + ghi vào `assumptions`.
- `scripts/eval_parser.py`: chạy bộ câu mẫu với Gemini thật **chỉ khi** có `GEMINI_API_KEY` (không chạy trong CI),
  in bảng so sánh — để anh tự đánh giá sau.

## Không làm
Gọi nguồn dữ liệu; module kênh.

## Tiêu chí hoàn thành
- [ ] ≥ 8 câu mẫu (phim + phòng, có câu mơ hồ) trong `tests/fixtures/queries.yaml` với kết quả LLM giả lập
      → kiểm tra bước chuyển đổi/kiểm tra hợp lệ.
- [ ] Test prompt có chứa thời điểm "bây giờ" được tiêm vào; lỗi LLM → `LLMError` rõ ràng.
- [ ] pytest, ruff, check_secrets xanh.

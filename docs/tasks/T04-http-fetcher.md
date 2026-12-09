# T04 — Bộ tải HTTP dùng chung (đi qua cổng duyệt, có ghi nguồn)

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| Hạ tầng tra cứu | T02 | — | Chỉ PyPI | M |

## Mục tiêu
Một cửa duy nhất để bot lấy dữ liệu web: **không thể** gọi nguồn chưa đăng ký, chưa duyệt, hoặc sai tên miền.

## Làm
`services/http/fetcher.py` — `HttpFetcher` (httpx async), đăng ký tên dịch vụ `HTTP`:
- `async get_text(source_key, url, *, params=None, ctx) -> FetchResult` và `get_json(...)`.
- `FetchResult`: `text`/`data`, `status`, `final_url`, `provenance: Provenance` (giờ lấy theo `bot.tz`), `from_cache: bool`.
- Trước mỗi request: nguồn phải có trong `SourceRegistry`; tên miền URL phải thuộc `spec.domains`
  (so khớp cả subdomain); gọi `SourceGate.ensure_allowed`.
- User-Agent rõ ràng (`PersonalAssistantBot/<version> (personal, non-commercial)`), timeout, retry nhẹ cho lỗi mạng/5xx.
- Giới hạn tần suất theo tên miền (mặc định ≥ 1 giây giữa 2 request), cache TTL trong bộ nhớ (mặc định 10 phút),
  cấu hình qua `http:` trong settings.
- robots.txt: đọc & cache theo tên miền (cũng qua gate của chính nguồn đó); URL bị cấm → lỗi `RobotsDisallowed`.
- Lỗi gói thành các loại rõ ràng: `SourceNotRegistered`, `DomainNotAllowed`, `SourceDenied`, `FetchError`.

## Không làm
Bất kỳ adapter nguồn thật nào.

## Tiêu chí hoàn thành
- [ ] Test offline bằng `httpx.MockTransport`: chặn nguồn lạ / sai domain / bị từ chối; robots chặn; cache trúng;
      giãn cách theo domain; provenance đúng múi giờ; retry.
- [ ] Không test nào gọi mạng thật. pytest, ruff, check_secrets xanh.

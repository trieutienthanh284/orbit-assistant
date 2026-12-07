# Lộ trình dự án — Trợ lý cá nhân trên Discord (Gemini API)

> Cập nhật: 08/12/2026 · Phiên đã xong: **01** · Phiên kế tiếp: **02 — Hạ tầng tra cứu dùng chung**
> Đây là file tổng hợp sống: chat tổng cập nhật sau mỗi báo cáo phiên.

---

## 1. Xác nhận yêu cầu

| # | Yêu cầu | Hiện thực bằng | Phiên |
|---|---|---|---|
| R1 | **#schedule**: hiển thị lịch ngày/tuần từ Google Calendar | module `schedule` + dịch vụ `calendar` | S06 |
| R2 | **#schedule**: xác nhận sự kiện vừa tự điền, cảnh báo trùng giờ | `schedule` + Gemini structured output | S07 |
| R3 | **#schedule**: xếp lịch theo lịch trống (thời lượng, thời gian di chuyển, địa chỉ) rồi cập nhật Calendar và báo lại | `schedule` (thuật toán tìm khe trống) | S08 |
| R4 | **#cinema-booking**: tìm suất chiếu theo phim + khung giờ + khu vực, trả `Tên phim – Suất chiếu – Địa điểm` | module `cinema` + adapter nguồn | S03–S04 |
| R5 | **#room-booking**: tìm phòng, trả `Tên – Giá phòng – Địa chỉ`, trình bày dễ nhìn | module `room` + adapter nguồn | S05 |
| R6 | Nguồn: Moveek (+Beta, Lotte…) cho phim; Google Hotels (+Agoda, Booking…) cho phòng; được bổ sung nguồn khi cần | `SourceRegistry` + adapter tách biệt | S02–S05 |
| R7 | Chủ động đề xuất nguồn nhưng **phải được duyệt trước khi truy cập** | `SourceGate` (nút duyệt trên Discord) | S02 |
| R8 | **Luôn ghi tên nguồn + thời điểm lấy dữ liệu** | `core/provenance.py` | ✅ S01 |
| R9 | Mở rộng: đọc ảnh đồng hồ điện/công-tơ-mét → Google Sheets | module `meter` | S11 |
| R10 | Mở rộng: chạm ngưỡng km → gợi ý lịch bảo dưỡng cuối tuần | module `maintenance` (nghe sự kiện) | S12 |
| R11 | Mở rộng: biểu đồ điện cuối tháng; nhắc nhở định kỳ | module `reports`, `reminders` | S13 |
| R12 | Mở rộng: ghi nhớ sở thích & tiêu chí mặc định | module `profile` + dịch vụ `preferences` | S10 |
| R0 | **Xuyên suốt**: tính năng độc lập, thêm mới không ảnh hưởng cũ | kiến trúc module + service + event bus | ✅ S01 |

### Giả định & làm rõ (cần anh duyệt — sửa ở chat tổng nếu khác ý)

1. **"Booking" = tra cứu + đưa link đặt.** Bot không tự đặt vé/đặt phòng/thanh toán (cần tài khoản, rủi ro tiền bạc). Có thể xem xét lại ở giai đoạn 3.
2. **Bot phục vụ một người** (anh). Đặt `OWNER_USER_ID` để người khác trong server không ra lệnh được (nhất là ghi Calendar).
3. **Thứ tự làm 3 kênh: phim → phòng → lịch**, giữ ưu tiên làm tra cứu suất chiếu trước. Hai kênh đầu dùng chung một đường ống tra cứu (S02) nên làm liền nhau là hiệu quả nhất.
4. **Dữ liệu suất chiếu & phòng ở Việt Nam không có API công khai miễn phí** → mỗi kênh có một bước khảo sát nguồn (spike) trước khi code: kiểm tra độ phủ, cấu trúc dữ liệu, điều khoản/robots.txt. Moveek tải phần rạp/khu vực bằng JavaScript và không công bố API; Google Hotels không có API chính thức, phương án khả thi là SerpApi (gói miễn phí ~250 lượt/tháng).
5. **"Quanh vị trí tôi"** ở giai đoạn 1 = khớp theo quận/khu vực anh nêu (hoặc khu vực mặc định). Khoảng cách thực (geocoding/bản đồ) để giai đoạn 3.
6. **Stack**: Python ≥ 3.11, discord.py 2.7, SDK `google-genai`, model mặc định `gemini-3.8-flash` (đổi trong `config/settings.yaml`, không sửa code).

---

## 2. Nguyên tắc xuyên suốt

1. **Module độc lập** — mỗi tính năng là một thư mục `src/assistant/modules/<key>/`. Module không import nhau; chỉ dùng dịch vụ chung (`bot.services`) và event bus (`bot.events`). Module lỗi bị cô lập, bot vẫn chạy. Chi tiết: [ARCHITECTURE.md](ARCHITECTURE.md).
2. **Kiểm soát nguồn** — mọi truy cập dữ liệu bên ngoài đi qua cổng duyệt; mọi câu trả lời kèm khối "📌 Nguồn dữ liệu" (tên nguồn + giờ lấy).
3. **Bí mật không bao giờ lên GitHub** — chỉ đẩy mã nguồn, test, tài liệu `.md` và file cấu hình *mẫu* (không chứa giá trị thật). Có `.gitignore`, `scripts/check_secrets.py`, pre-commit, CI và bộ lọc che bí mật trong log.
4. **Làm theo phiên** — chat tổng lên kế hoạch; mỗi phiên là một chat/phiên Claude Code riêng; cuối phiên gửi báo cáo về chat tổng. Chi tiết: [WORKFLOW.md](WORKFLOW.md).

---

## 3. Lộ trình theo giai đoạn

Ký hiệu môi trường: **Code** = Claude Code trong VS Code (máy anh) · **Chat** = chat trong Claude Project.

### Giai đoạn 0 — Nền móng

| Phiên | Nội dung | Môi trường | Trạng thái |
|---|---|---|---|
| **S01** | Repo, khung Python, hợp đồng module, tự nạp module + cô lập lỗi, event bus, service container, adapter Gemini, ghi nguồn, module `system` (`/ping`, `/modules`, `/ask`), quét bí mật, CI, tài liệu | Chat tổng | ✅ 08/12/2026 |

### Giai đoạn 1 — Ba kênh cốt lõi

**S02 — Hạ tầng tra cứu dùng chung** · Code
- Bước 0: chạy bot thật lần đầu với token của anh (`/ping`, `/modules`, `/ask`).
- `SourceRegistry`: khai báo nguồn (key, tên, URL, loại dữ liệu, trạng thái duyệt).
- `SourceGate`: trước khi truy cập nguồn chưa duyệt → gửi tin nhắn có nút **Duyệt lần này / Luôn duyệt / Từ chối**; lưu quyết định vào SQLite (`data/assistant.db`, gitignore). Lệnh `/sources` để xem & thu hồi.
- `HttpFetcher` dùng chung: timeout, User-Agent rõ ràng, giới hạn tần suất, cache TTL.
- `QueryParser` (Gemini structured output) → `LookupQuery`: loại (phim/phòng), tên phim, khoảng thời gian (hiểu "tối nay từ 8 giờ" theo giờ Hà Nội), khu vực, ngân sách, số khách, ngày nhận/trả phòng.
- **Xong khi**: test offline cho gate/parser pass; bot live trả lời 3 lệnh hệ thống; luồng duyệt nguồn thử được bằng một nguồn giả.

**S03 — Khảo sát nguồn suất chiếu (spike)** · Code (bàn kết quả ở Chat tổng)
- Ứng viên: Moveek, MoMo Cinema, website CGV/Lotte/Beta/Galaxy/BHD, International Showtimes API (trả phí, có dùng thử).
- Tiêu chí: độ phủ Hà Nội, dạng dữ liệu (HTML/JSON nội bộ), cần JS hay không, robots.txt/điều khoản, độ ổn định.
- **Đầu ra**: `docs/decisions/ADR-001-cinema-sources.md` + adapter thử cho nguồn được chọn + fixture để test offline. Anh duyệt danh sách nguồn trước khi code chính thức.

**S04 — Module `cinema` (#cinema-booking)** · Code
- Nghe tin nhắn trong #cinema-booking → parse → cổng duyệt → gọi các adapter song song → lọc theo khung giờ & khu vực → gom theo rạp, sắp theo giờ.
- Định dạng: `🎬 Tên phim – 🕗 20:15 (2D phụ đề) – 📍 Rạp, quận` + link đặt vé + khối nguồn.
- **Xong khi**: câu mẫu *"Tối nay từ 8 giờ đổ đi tôi cần xem phim XXX, tôi đang ở vị trí Y"* trả đúng định dạng; test offline bằng fixture pass.

**S05 — Module `room` (#room-booking)** · Code
- Khảo sát nhanh + ADR-002: SerpApi Google Hotels (cần `SERPAPI_API_KEY`), Agoda/Booking (chương trình đối tác — cần duyệt), nguồn khác.
- Trình bày dạng bảng gọn: `Tên | Giá/đêm | Địa chỉ | ★` sắp theo giá, lọc theo ngân sách, kèm link + nguồn.

**S06 — Google Calendar nền + xem lịch (#schedule)** · Code
- Google Cloud project, bật Calendar API, OAuth client loại Desktop; token lưu local (gitignore).
- Dịch vụ `calendar` (đọc sự kiện, free/busy, tạo, sửa). Lệnh xem lịch hôm nay/tuần; bản tin lịch buổi sáng tự đăng vào #schedule.

**S07 — Tự điền lịch + cảnh báo trùng** · Code
- Trích `EventDraft` (tiêu đề, bắt đầu, thời lượng/kết thúc, địa điểm) từ tin nhắn trong #schedule → kiểm tra trùng → thẻ xác nhận có nút **Thêm / Sửa / Hủy** → ghi Calendar → báo lại.

**S08 — Xếp lịch thông minh** · Code
- Input: thời lượng việc, thời gian di chuyển, địa chỉ, ràng buộc ngày/giờ. Gộp khoảng bận + đệm di chuyển → đề xuất 2–3 khe → anh chọn → tạo sự kiện (kèm khối di chuyển) → báo lại.

**S09 — Ổn định & chạy 24/7** · Code
- Xử lý lỗi/retry, log xoay vòng ra file, Dockerfile, hướng dẫn chạy nền (máy cá nhân / VPS), sao lưu `data/`. Đóng giai đoạn 1.

### Giai đoạn 2 — Mở rộng

| Phiên | Module | Nội dung |
|---|---|---|
| S10 | `profile` | Lưu khu vực sống, rạp hay đi, hạng ghế, ngân sách phòng; `cinema`/`room` đọc qua dịch vụ `preferences` để điền mặc định |
| S11 | `meter` | Gửi ảnh đồng hồ điện / công-tơ-mét → Gemini đọc số → anh xác nhận → ghi Google Sheets; phát sự kiện `odometer.updated`, `electricity.updated` |
| S12 | `maintenance` | Nghe `odometer.updated`; chạm ngưỡng → tìm khe trống cuối tuần tới qua dịch vụ `calendar` → đề xuất lịch bảo dưỡng |
| S13 | `reports`, `reminders` | Ngày cuối tháng gửi biểu đồ tiêu thụ điện; lệnh tạo nhắc nhở định kỳ |

### Giai đoạn 3 — Nâng cao (định hướng, chốt sau)

- Bộ định tuyến hội thoại bằng Gemini function calling: nhắn tự nhiên, bot tự chọn module.
- Tự đề xuất nguồn mới (vẫn qua cổng duyệt); khoảng cách thực tế bằng geocoding.
- Dashboard trạng thái, thống kê lượt gọi API/quota; kiểm thử end-to-end.

---

## 4. Việc anh cần chuẩn bị (theo mốc)

| Trước phiên | Việc | Hướng dẫn |
|---|---|---|
| **S02** | Tạo Discord bot + token, bật *Message Content Intent*, mời bot vào server, tạo 3 kênh; lấy Gemini API key; lấy Server ID + User ID | [SETUP.md](SETUP.md) |
| S05 | Đăng ký SerpApi (nếu ADR-002 chọn) | — |
| S06 | Google Cloud project + OAuth client cho Calendar | sẽ bổ sung vào SETUP.md ở S06 |
| S11 | Tạo Google Sheet ghi chỉ số + bật Sheets API | sẽ bổ sung ở S11 |

Connector của Claude: GitHub đã kết nối. Chưa cần thêm connector nào cho tới S06; khi cần, chat tổng sẽ báo trước.

---

## 5. Rủi ro & cách giảm

| Rủi ro | Cách giảm |
|---|---|
| Nguồn không có API, web đổi cấu trúc làm hỏng scraper | Mỗi nguồn một adapter riêng + fixture test offline + nhiều nguồn dự phòng + cache |
| Điều khoản sử dụng website | Chỉ đọc trang công khai, tần suất thấp, mục đích cá nhân; tôn trọng robots.txt; cổng duyệt nguồn |
| Hết quota Gemini | Dùng model Flash, cache kết quả parse, đổi model qua cấu hình |
| Lộ token/API key | `.gitignore`, `check_secrets.py`, pre-commit, CI, che bí mật trong log |
| Nhắc nhở cần bot chạy liên tục | Giải quyết ở S09 (chạy nền / VPS) |

---

## 6. Lịch sử phiên

| Phiên | Ngày | Kết quả chính | Báo cáo |
|---|---|---|---|
| 01 | 08/12/2026 | Khung dự án + kiến trúc module; 34 test pass; repo private | [SESSION-01.md](sessions/SESSION-01.md) |

---

## Nguồn tham khảo (tra cứu ngày 08/12/2026)

- discord.py 2.7.1 — https://pypi.org/project/discord.py/
- Danh sách model Gemini — https://ai.google.dev/gemini-api/docs/models
- SerpApi Google Hotels API — https://serpapi.com/google-hotels-api
- Moveek — https://moveek.com/ · MoMo lịch chiếu — https://www.momo.vn/cinema/lich-chieu
- International Showtimes API — https://api.internationalshowtimes.com/

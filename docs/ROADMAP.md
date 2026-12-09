# Lộ trình dự án — Trợ lý cá nhân trên Discord (Gemini API)

> Cập nhật: 10/12/2026 · Chuyển sang **chế độ task**: mỗi khung chat Code làm đúng một task.
> Tiến độ chi tiết & thứ tự: [TASKS.md](TASKS.md) · Quy trình: [WORKFLOW.md](WORKFLOW.md)

---

## 1. Xác nhận yêu cầu

| # | Yêu cầu | Hiện thực bằng | Task |
|---|---|---|---|
| R1 | **#schedule**: hiển thị lịch ngày/tuần từ Google Calendar | dịch vụ `calendar` + module `schedule` | T12, T13 |
| R2 | **#schedule**: xác nhận sự kiện vừa tự điền, cảnh báo trùng giờ | `schedule` + Gemini structured output | T14 |
| R3 | **#schedule**: xếp lịch theo lịch trống (thời lượng, di chuyển, địa chỉ), cập nhật Calendar, báo lại | `services/calendar/slots.py` + `schedule` | T15 |
| R4 | **#cinema-booking**: suất chiếu theo phim + khung giờ + khu vực, trả `Tên phim – Suất chiếu – Địa điểm` | dịch vụ `cinema` + module `cinema` | T06–T08 |
| R5 | **#room-booking**: phòng theo khu vực/ngày/ngân sách, trả `Tên – Giá phòng – Địa chỉ`, dễ nhìn | dịch vụ `rooms` + module `room` | T09–T11 |
| R6 | Nguồn: Moveek (+Beta, Lotte…) cho phim; Google Hotels (+Agoda, Booking…) cho phòng; bổ sung nguồn khi cần | `SourceRegistry` + adapter tách biệt | T02, T06–T10 |
| R7 | Chủ động đề xuất nguồn nhưng **phải được duyệt trước khi truy cập** | `SourceGate` + nút duyệt trên Discord | T02, T03, T04 |
| R8 | **Luôn ghi tên nguồn + thời điểm lấy dữ liệu** | `core/provenance.py` | ✅ T01 |
| R9 | Đọc ảnh đồng hồ điện/công-tơ-mét → Google Sheets | module `meter` | T18, T19 |
| R10 | Chạm ngưỡng km → gợi ý lịch bảo dưỡng cuối tuần | module `maintenance` (nghe sự kiện) | T20 |
| R11 | Biểu đồ điện cuối tháng; nhắc nhở định kỳ | `reports`, `reminders` | T21, T22 |
| R12 | Ghi nhớ sở thích & tiêu chí mặc định | `profile` + dịch vụ `preferences` | T17 |
| R0 | **Xuyên suốt**: tính năng độc lập, thêm mới không ảnh hưởng cũ | kiến trúc module + service + event bus | ✅ T01 |

### Giả định & làm rõ (anh sửa ở chat tổng nếu khác ý)

1. **"Booking" = tra cứu + đưa link đặt.** Bot không tự đặt vé/đặt phòng/thanh toán.
2. **Bot phục vụ một người** (anh) — `OWNER_USER_ID`.
3. **Thứ tự 3 kênh: phim → phòng → lịch** (giữ ưu tiên tra cứu suất chiếu trước). Hai kênh đầu dùng chung hạ tầng tra cứu T02–T05.
4. **Nguồn suất chiếu & phòng ở Việt Nam không có API công khai miễn phí** → mỗi kênh có task khảo sát (T06, T09)
   kết thúc bằng việc anh duyệt nguồn, rồi mới code adapter.
5. **"Quanh vị trí tôi"** ở giai đoạn 1 = khớp theo quận/khu vực; khoảng cách thực để giai đoạn 3 (T24).
6. **Stack**: Python ≥ 3.11, discord.py 2.7, `google-genai`, model mặc định `gemini-3.8-flash` (đổi qua cấu hình).
7. **Task chạy ở mục Code trên cloud, không cần bí mật**: mọi task test offline; bot chạy thật ở máy anh hoặc nơi chạy 24/7 (T16).

---

## 2. Nguyên tắc xuyên suốt

1. **Module độc lập** — mỗi tính năng là `src/assistant/modules/<key>/`; không import nhau; dùng dịch vụ chung
   (`bot.services`) và event bus (`bot.events`); module lỗi bị cô lập. Chi tiết: [ARCHITECTURE.md](ARCHITECTURE.md).
2. **Kiểm soát nguồn** — mọi truy cập ngoài đi qua cổng duyệt; mọi câu trả lời kèm "📌 Nguồn dữ liệu".
3. **Bí mật không bao giờ lên GitHub** — `.gitignore`, `scripts/check_secrets.py`, pre-commit, CI, che bí mật trong log.
4. **Mỗi khung chat Code = một task** — tự làm, tự test, tự push, kết thúc bằng báo cáo; chat tổng điều phối.

---

## 3. Giai đoạn

| Giai đoạn | Task | Kết quả |
|---|---|---|
| 0 — Nền móng | T01 ✅ | Khung dự án, kiến trúc module, bảo mật |
| 1 — Ba kênh cốt lõi | T02–T05 hạ tầng tra cứu · T06–T08 #cinema-booking · T09–T11 #room-booking · T12–T15 #schedule · T16 vận hành | Bot dùng được hằng ngày cho 3 kênh |
| 2 — Mở rộng | T17–T22 | Sở thích, Sheets, đọc số qua ảnh, bảo dưỡng xe, nhắc nhở, báo cáo tháng |
| 3 — Nâng cao | T23–T25 | Định tuyến hội thoại, khoảng cách thực, dashboard |

---

## 4. Việc anh cần chuẩn bị (theo mốc)

| Khi nào | Việc | Hướng dẫn |
|---|---|---|
| Ngay | Mục Code: kết nối GitHub + cài Claude GitHub App cho repo | [WORKFLOW.md](WORKFLOW.md) |
| Khi muốn thử bot thật | Bot Discord + token, Gemini key, 3 kênh, Server ID + User ID | [SETUP.md](SETUP.md) |
| Sau T06 / T09 | Duyệt nguồn phim / phòng (+ đăng ký khóa API nếu chọn dịch vụ cần khóa) | Báo cáo task |
| Sau T12 | Cấp quyền Google Calendar (chạy `scripts/google_auth.py` trên máy anh) | SETUP.md (T12 bổ sung) |
| Sau T16 | Chọn nơi chạy 24/7 | docs/DEPLOY.md (T16 viết) |

---

## 5. Rủi ro & cách giảm

| Rủi ro | Cách giảm |
|---|---|
| Nguồn không có API, web đổi cấu trúc làm hỏng scraper | Mỗi nguồn một adapter + fixture test offline + nguồn dự phòng + cache |
| Điều khoản sử dụng website | Chỉ trang công khai, tần suất thấp, dùng cá nhân, robots.txt, cổng duyệt nguồn |
| Hết quota Gemini | Model Flash, cache, đổi model qua cấu hình |
| Lộ token/API key | `.gitignore`, quét bí mật, pre-commit, CI, che bí mật trong log; cloud task không cần bí mật |
| Hai task song song sửa cùng phần dùng chung | Không chạy song song task đụng `core/`/`bootstrap.py`; task hợp nhất `main` mới nhất trước khi merge |

---

## Nguồn tham khảo (tra cứu 08–10/12/2026)

- discord.py 2.7.1 — https://pypi.org/project/discord.py/
- Danh sách model Gemini — https://ai.google.dev/gemini-api/docs/models
- SerpApi Google Hotels API — https://serpapi.com/google-hotels-api
- Moveek — https://moveek.com/ · MoMo lịch chiếu — https://www.momo.vn/cinema/lich-chieu
- International Showtimes API — https://api.internationalshowtimes.com/
- Claude Code trên cloud — https://code.claude.com/docs/en/claude-code-on-the-web

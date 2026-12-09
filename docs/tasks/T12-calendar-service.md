# T12 — Dịch vụ Google Calendar (+ bản giả lập để test)

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| #schedule | T01 (chạy song song được với nhóm phim/phòng) | Dùng thật cần OAuth client của anh — **task không cần** | Chỉ PyPI | M |

## Mục tiêu
Một interface lịch dùng chung cho mọi tính năng lịch, có bản giả lập trong bộ nhớ để các task sau test offline.

## Làm
`services/calendar/` — dịch vụ `CALENDAR`:
- Model: `CalendarEvent` (id, title, start, end có tz, location, description, all_day, html_link),
  `EventDraft`, `Interval`.
- `CalendarService` (Protocol): `list_events(start, end)`, `busy_intervals(start, end)`, `create_event(draft)`,
  `update_event(id, changes)`, `find_conflicts(start, end)`.
- `InMemoryCalendar` (đầy đủ hành vi, dùng cho test & chạy thử khi chưa có Google).
- `GoogleCalendarService`: thư viện chính thức của Google, gọi trong thread (`asyncio.to_thread`); token OAuth lưu
  `data/google_token.json` (đã gitignore); đường dẫn client secret từ biến `GOOGLE_OAUTH_CLIENT_FILE`;
  `calendar.calendar_id` (mặc định `primary`) trong settings.
- `scripts/google_auth.py`: anh chạy **một lần trên máy mình** để cấp quyền (luồng OAuth Desktop).
- Bootstrap: có token → Google; không có → `InMemoryCalendar` + log cảnh báo.
- Bổ sung `docs/SETUP.md` mục "Google Calendar": tạo project Google Cloud, bật Calendar API, tạo OAuth client Desktop.

## Tiêu chí hoàn thành
- [ ] Test đầy đủ cho `InMemoryCalendar` + test `GoogleCalendarService` bằng client giả (không gọi Google thật).
- [ ] pytest, ruff, check_secrets xanh. Báo cáo "Cần anh làm": các bước cấp quyền Google.

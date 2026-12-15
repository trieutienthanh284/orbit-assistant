# DECISIONS — nhật ký quyết định kỹ thuật

| Ngày | Quyết định | Lý do |
|---|---|---|
| 2026-12-15 | Dùng `py -3.12` (venv `.venv`) thay vì `python` mặc định của máy (3.14) | Spec yêu cầu Python 3.12; giữ nguyên 3.14 của hệ thống |
| 2026-12-15 | gitleaks `generic-api-key` ở `tests/test_utils_and_security.py:52` (commit `0f21aa3`) được đánh giá là dương tính giả | Giá trị là chuỗi giả `abcdefgh12345678` trong test che log; vẫn giữ repo private chờ người dùng xác nhận |
| 2026-12-15 | `check_secrets.py` so khớp "Chuỗi cấm commit" sau khi bỏ dấu + chữ thường; quét cả commit message (hook `commit-msg`) | Bắt cả biến thể không dấu của địa chỉ; commit message cũng public |
| 2026-12-15 | Hook gọi `.venv/Scripts/python.exe` nếu có, không thì `py -3` | Hook chạy trong sh của Git for Windows, không phụ thuộc PATH |
| 2026-12-15 | Email commit của repo đặt là noreply GitHub (cấu hình local); `check_secrets` kiểm tra cả tên/email tác giả | Git global dùng email cá nhân, sẽ lộ trong lịch sử repo public |
| 2026-12-15 | Lệnh `gh` chạy với `GH_TOKEN` lấy từ credential Git đã lưu (không in, không lưu ra file) | Người dùng mất 2FA nên chưa `gh auth login` được |
| 2026-12-15 | Saturn dùng icon `calendar-clock`, màu `#EAB308` theo bảng mục 3 (bỏ `hourglass`/`#0EA5E9` ở ví dụ manifest mục 4.3) | Bảng bot mục 3 là định nghĩa chính; ví dụ 4.3 chỉ minh hoạ cấu trúc |
| 2026-12-15 | Manifest được bỏ trống `id`, `bot.name`, `bot.handle` → lấy theo tên thư mục; `_template` để trống các trường này | Nghiệm thu 0.1 #3: copy `_template` → `demo` là có phòng Demo, không sửa gì khác |
| 2026-12-15 | Module nạp động thành package `orbit_modules.<id>` (importlib), thư mục `_*` bị bỏ qua; module lỗi chỉ ghi log, không làm sập app | Module là plugin; cho phép import tương đối bên trong module |
| 2026-12-15 | `messages.id` là INTEGER tự tăng; phân trang `before=<id>` | Phân trang ổn định, đơn giản cho virtualization |
| 2026-12-15 | Prefs giao diện (`theme`, `right_panel`) lưu trong bảng `profile` khoá `ui.*`, qua `GET/PUT /api/prefs` | Nhớ sáng/tối sau khởi động lại, không phụ thuộc localStorage của WebView2 |
| 2026-12-15 | Mercury giai đoạn 0.1: @mention → bot; không @ trong Sảnh → bot vừa trả lời trong 10 phút; còn lại → card `bot_chips` (type nội bộ thêm vào schema) | Phân loại từ khoá/Gemini thuộc giai đoạn 0.2 |
| 2026-12-15 | Ô "Tìm…" ở sidebar 0.1 lọc phòng/bot theo tên và vai trò (không dấu); tìm trong tin nhắn để sau | Chưa có chỉ mục tìm kiếm tin nhắn; tránh truy vấn LIKE chậm trên lịch sử lớn |
| 2026-12-15 | Dev: backend cố định cổng 8765, Vite 5173 proxy `/api` + `/ws`; bản build/headless dùng cổng ngẫu nhiên trừ khi có `--port` | Vite cần biết cổng backend |
| 2026-12-15 | Endpoint `POST /api/dev/seed` chỉ bật khi `ORBIT_DEV_API=1` | Seed 300 tin cho nghiệm thu cuộn; không có trong bản dùng thật |
| 2026-12-15 | Tailwind v4 + component tự viết (chưa dùng shadcn/ui CLI) | 0.1 chỉ cần vài thành phần; tránh phụ thuộc CLI sinh code. Có thể thêm Radix khi cần dropdown/dialog ở 0.2 |
| 2026-12-15 | Icon app riêng `assets/icon.svg` (nét đậm, vành tím lavender, vệ tinh vàng) → `orbit.ico` 16–256px bằng Chromium (Playwright) + Pillow | Bản logo mảnh chìm ở cỡ 16px và trên taskbar sáng |
| 2026-12-15 | Vitest 3 (thay vì 2) | Vitest 2 kéo Vite 5 riêng, xung đột kiểu với Vite 6 |
| 2026-12-15 | Script `.ps1` ghi file văn bản bằng `[System.IO.File]::WriteAllText(..., UTF8Encoding($false))` (không BOM); bản thân file `.ps1` giữ BOM | `Set-Content -Encoding utf8` của PowerShell 5.1 thêm BOM làm `json.loads` lỗi (Orbit.exe crash lúc khởi động); PowerShell 5.1 cần BOM để đọc đúng tiếng Việt trong script |
| 2026-12-15 | Python đọc mọi file người dùng/script tạo bằng `utf-8-sig` (`build_info.json`, `settings*.yaml`, `*.local.yaml`, manifest, migration, `.env`, `PERSONAL_CONTEXT.md`) | `.env` có BOM làm biến đầu tiên thành `﻿GEMINI_API_KEY` mà không báo lỗi |
| 2026-12-15 | `build_info.json` / `settings.yaml` hỏng → cảnh báo (ghi vào log sau khi logging sẵn sàng), dùng mặc định, không crash | App phải mở được kể cả khi file cấu hình phụ bị hỏng |
| 2026-12-15 | `orbit_launcher.py` cài `sys.excepthook` + `threading.excepthook` ghi `logs/crash.log` (trong `ORBIT_HOME`, mặc định `%LOCALAPPDATA%\Orbit`) | Exe `--windowed` không có console |
| 2026-12-15 | `scripts/check_exe.ps1`: kiểm chứng Orbit.exe với timeout 60s mỗi bước, kiểm tra `crash.log`, chỉ dừng process do script khởi động | Tự kiểm tra exe không được treo vô hạn |
| 2026-12-15 | Giao diện mặc định gọn (spec v0.3): cửa sổ 1100×700 (tối thiểu 900×600), sidebar 232px / dải icon 68px khi < 960px, panel phải 288px — cột khi ≥ 1240px, ngăn trượt khi hẹp hơn | Người dùng yêu cầu cửa sổ mặc định nhỏ; trước đó ở < 1280px nút panel không có tác dụng |
| 2026-12-15 | Trạng thái panel dạng cột lưu trong prefs; ngăn trượt không lưu, tự đóng khi Esc/bấm ra ngoài/đổi phòng | Ngăn trượt che khung chat nên không nên tự mở lại |
| 2026-12-15 | Viewport mặc định của e2e = 1100×700 (đúng cỡ cửa sổ app); thêm test 1400 và 900 | Test phải phản ánh cỡ người dùng thấy |
| 2026-12-15 | Gemini gọi thẳng REST `generativelanguage.googleapis.com` bằng httpx (header `x-goog-api-key`), không qua Source Gateway | Gateway dành cho nguồn dữ liệu bên thứ ba cần duyệt; Gemini là dịch vụ AI người dùng tự cấu hình key. Vẫn có retry, timeout, `llm_usage` |
| 2026-12-15 | Nominatim và OpenRouteService đăng ký là nguồn `core` tự duyệt (vẫn đi qua gateway: rate limit, log, health) | Hạ tầng lõi do người dùng cấu hình; nếu phải duyệt thì lần chạy đầu sẽ kẹt chờ duyệt trước khi geocode địa chỉ nhà |
| 2026-12-15 | Email Nominatim gửi trong header `User-Agent`, không đưa vào query string | Spec mục 11: không gửi dữ liệu cá nhân trong query string; chính sách Nominatim chấp nhận UA định danh |
| 2026-12-15 | Mercury: luật từ khóa lấy từ `intents_hint` của manifest (cụm dài được nhiều điểm); thắng rõ → tin cậy 0,9 (cách 1 điểm) / 0,75; hoà hoặc không khớp → Gemini fast; không key → chip chọn bot | Rẻ, nhanh, không phụ thuộc key; module mới tự có luật qua manifest |
| 2026-12-15 | Dòng định tuyến `↪ Mercury chuyển cho @X` lưu thành tin `system` | Vẫn thấy sau khi tải lại lịch sử |
| 2026-12-15 | Follow-up trong Sảnh dựa trên task đang mở cập nhật trong 10 phút (thay cho "bot vừa trả lời") | Đúng F1; task là đơn vị ngữ cảnh |
| 2026-12-15 | Đóng task: cụm "xong / ok cảm ơn / thôi…" (so khớp nguyên câu), module gọi `turn.close_task()`, hoặc không hoạt động 2 giờ (quét 10 phút/lần). Phát hiện "yêu cầu mới khác hẳn" bằng LLM để module tự làm khi có key | Không tốn token cho mọi tin; module biết rõ khi nào xong |
| 2026-12-15 | Tin của task đã đóng bị ẩn khỏi danh sách tin (archived), thay bằng chip `task_summary`; mở lại qua `GET /api/tasks/{id}/messages` | F3 + spec 5.2 "Task đã chốt" |
| 2026-12-15 | `ModuleContext.db` là `ModuleDB`: chặn SQL chạm bảng core (regex sau FROM/JOIN/INTO/UPDATE/TABLE) | Spec 4.2 "db chỉ bảng của module" |
| 2026-12-15 | Module chỉ nhận `SourcesFacade` (đăng ký/ fetch/ báo lỗi); duyệt/thu hồi chỉ Terra qua `ctx.admin` (module `system`) | Bot nghiệp vụ không tự duyệt nguồn |
| 2026-12-15 | `profile.set` không ghi ngay: Terra đăng `profile_confirm` vào phòng được chỉ định, chỉ ghi khi người dùng bấm Xác nhận | Spec 4.4 + F10 "Terra không tự đổi cấu hình" |
| 2026-12-15 | Thêm phụ thuộc `tzdata` (và `--collect-data tzdata` khi build exe) | Windows không có cơ sở dữ liệu múi giờ IANA cho `zoneinfo` |
| 2026-12-15 | pytest và e2e dùng `ORBIT_CONFIG_DIR` rỗng | Không đọc `.env`/`profile.local.yaml` thật → không key thật, không gửi địa chỉ thật ra mạng khi test |
| 2026-12-15 | Sự kiện `task_closed` gửi kèm `message_ids` đã archived | Tin người dùng được gắn vào task sau khi đã broadcast nên client không biết `task_id` của nó |
| 2026-12-15 | Nút có `payload.url` (style link / `open_url`) mở link ngoài ngay trên client, không gọi server | "Mở trang" không cần backend |
| 2026-12-15 | `showtime_list`: nút 📅 mỗi dòng gửi action `add_to_calendar` kèm `item_index`; `slot_options`: bấm phương án gửi `choose` kèm `option_id`; `event_draft`: nút primary gửi kèm `fields` đã sửa | Card dùng chung giao thức `card_action`, module không viết UI |
| 2026-12-15 | `room_table` sắp xếp/phân trang phía client; thứ tự gốc do module tính | Không cần gọi lại server khi đổi cách xem |
| 2026-12-15 | Người dùng đồng ý tạo lịch phụ "Orbit Test". Saturn tạo bằng OAuth của chính Orbit (`calendars.insert`) ngay sau lần đăng nhập đầu, lưu `calendar_id` vào profile; kiểm tra ghi lịch thật chỉ dùng lịch này. Test tự động vẫn dùng mock | Cần token OAuth của Orbit (chưa có `google_client_secret.json`); connector Calendar của Claude không có thao tác tạo lịch và không phải tài khoản của app |
| 2026-12-15 | OAuth: `google-auth-oauthlib` chỉ dùng cho luồng đăng nhập (mở trình duyệt, cổng loopback); refresh token và gọi Calendar API bằng httpx trong `core/google_auth.py` | Transport tiêm được → test dùng Google giả, không cần `google-api-python-client` (httplib2 khó mock) |
| 2026-12-15 | Google API (dữ liệu của người dùng) không đi qua Source Gateway, module dùng `ctx.google` | Spec mục 11: Calendar không cần duyệt; giống cách làm với Gemini |
| 2026-12-15 | Có `google_client_secret.json` mà chưa có token → Terra tự mở trình duyệt đăng nhập lúc khởi động; `invalid_grant` → Terra báo (phòng Terra + Sảnh) và mở lại đăng nhập (chống lặp 2 phút); lệnh "@terra đăng nhập google" | Spec 1.1 |
| 2026-12-15 | Sự kiện cả ngày, sự kiện "rảnh" (transparent) và ngày lễ không tính là bận khi kiểm tra trùng giờ / tìm giờ trống | Spec mục 7; sự kiện cả ngày trên Google mặc định là "rảnh" |
| 2026-12-15 | Saturn hiểu ngày/giờ tiếng Việt bằng luật (`timeparse.py`); có Gemini thì dùng structured output rồi bù trường thiếu bằng luật | Chạy được khi chưa có key; LLM chỉ để trích tham số |
| 2026-12-15 | Thiếu giờ bắt đầu → hỏi lại bằng chip; thiếu giờ kết thúc → mặc định 60 phút; không ghi ngày mà giờ đã qua → ngày mai | Gần spec nhất; người dùng vẫn sửa được trên bản nháp |
| 2026-12-15 | Bản nháp lưu ở `sch_drafts` (không dùng task state) | Bản nháp từ module khác (F9) không thuộc task của Saturn |
| 2026-12-15 | Xác nhận xong: đóng task trước, rồi đăng `event_created` ngoài task | Nếu không, card có nút [Hoàn tác] bị archive cùng task |
| 2026-12-15 | Ghi nhiều sự kiện (F6/F9) theo `batch_id`; lỗi giữa chừng thì xoá phần đã ghi; Hoàn tác xoá cả batch | Không để lại sự kiện lẻ |
| 2026-12-15 | Chế độ ghi lịch: "dùng lịch thử" → ghi vào "Orbit Test"; "dùng lịch chính" để quay lại (lưu ở `sch_kv`) | Thử ghi lịch thật không làm bẩn lịch chính |
| 2026-12-15 | F6: điểm đi/về = địa điểm sự kiện liền trước/sau (geocode), không có thì là nhà; tối đa 12 ứng viên rồi chọn 3, ưu tiên khác ngày | Spec F6 |
| 2026-12-15 | F9 (`schedule.create_event_draft`): phim có chặng đi + về; lưu trú chỉ có chặng đi | Về từ khách sạn chưa biết giờ |
| 2026-12-15 | File local có thể dùng khoá `groups:` (tên cũ) thay cho `categories:` | Tương thích file `naming_rules.local.yaml` đã có trên máy |
| 2026-12-15 | Geocode xin thêm `extratags` để lấy `opening_hours`; hiểu các dạng phổ biến (`Mo-Fr 08:00-17:30; Su off`, `24/7`), dạng khác coi như "chưa rõ giờ mở cửa" | Spec F6 bước 2 |
| 2026-12-15 | Venus đọc Moveek qua trang khu vực `/rap-khu-vuc/<khu>/` + trang rạp `/rap/<slug>?date=` + API giá; không dùng `/phim/<slug>/` | `/phim/` trả 406 cho User-Agent thật của Orbit; không giả User-Agent trình duyệt |
| 2026-12-15 | Mỗi lần tra chỉ đọc `cinema.max_cinemas` (mặc định 8) rạp gần điểm gốc nhất; không có điểm gốc thì 8 rạp đầu khu vực | Giữ rate limit 1 req/2 s (≈ 20 s/lần tra), cache 30 phút |
| 2026-12-15 | Tọa độ rạp lấy từ `data-lat/lng` của Moveek, địa chỉ từ JSON-LD `MovieTheater` → không cần geocode Nominatim | Chính xác hơn geocode địa chỉ, ít request hơn |
| 2026-12-15 | MoMo: chỉ đăng ký nguồn; lịch chiếu cần qua `momo-bot-guard/challenge` → adapter báo `blocked`, không lấy dữ liệu | CLAUDE.md: không vượt captcha/cơ chế chặn |
| 2026-12-15 | Giá vé chỉ có với suất bán qua Moveek (`data-sell="moveek"`); suất chuỗi khác → ẩn giá, link mở trang rạp | Nguồn không có giá thì ẩn (spec F7.6) |
| 2026-12-15 | Không biết số ghế trống (Moveek không công khai) → ẩn trường "còn N ghế" | Spec F7.6 "trường nào nguồn không có thì ẩn" |
| 2026-12-15 | `schedule.create_event_draft` nhận thêm `lat/lon` (tuỳ chọn) để Saturn khỏi geocode lại địa chỉ rạp | Tương thích ngược; địa chỉ rạp dài hay geocode trượt |
| 2026-12-15 | Bộ hiểu ngày/giờ tiếng Việt chuyển từ `schedule/timeparse.py` sang `orbit/core/vntime.py` | Module không import module khác; Venus/Jupiter cùng dùng |
| 2026-12-15 | Test không bao giờ ra Internet: `make_client` mặc định transport trả 503; chờ duyệt nguồn trong test = 1 s; e2e đặt `sources.approval_timeout_seconds: 1` | Test nhanh, không gọi trang thật |
| 2026-12-15 | Kết quả tra lưu ở `cin_queries` (theo `query_id`) để nút 📅/"Xem thêm suất" trên card tham chiếu đúng suất | Card không mang dữ liệu nội bộ (reference, toạ độ) |

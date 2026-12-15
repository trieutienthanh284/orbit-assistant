# Báo cáo Giai đoạn 2 — Venus (tra suất chiếu)
## Kết quả: Hoàn thành. Nguồn dự phòng MoMo bị chặn bot nên chỉ báo lỗi, không lấy dữ liệu (theo quy tắc không vượt chặn)

## Đã làm
- **Khảo sát nguồn:**
  - `docs/sources/moveek.md` ghi robots.txt, endpoint, cấu trúc `data-*` và kết quả truy cập bằng User-Agent thật của Orbit.
  - `docs/sources/momo.md` ghi lại cơ chế bot-guard và quyết định bỏ qua.
- **Adapter Moveek** (`backend/modules/cinema/sources/moveek.py`):
  - Đọc trang khu vực (danh sách rạp và tọa độ), trang rạp theo ngày (suất chiếu, định dạng, thời lượng, độ tuổi, địa chỉ JSON-LD) và API giá vé (≤ 100 suất mỗi lần).
  - Mọi request đi qua Source Gateway: duyệt nguồn, rate limit, cache 30 phút cho suất chiếu và 30 ngày cho danh sách rạp.
  - Không chạm `/booking/`, `/showtime/`, `/phim/`.
- **Bảng dữ liệu:** `cin_cinemas`, `cin_movies`, `cin_showtimes` (cache) và `cin_queries` (kết quả tra để các nút trên card dùng lại).
- **F7 đầy đủ:**
  - Hiểu câu bằng luật: ngày, khung giờ ("tối nay", "từ 8 giờ", "trước 10 giờ", "cuối tuần"), "quanh tôi", "tôi đang ở Y". Có Gemini thì Gemini trích tham số, luật làm dự phòng.
  - Khớp tên phim không dấu, khớp mờ theo danh sách đang chiếu.
  - Điểm gốc lấy từ địa điểm trong câu (geocode), không có thì lấy nhà. "Quanh tôi" lọc bán kính 2,5 km.
  - Lọc theo khung giờ, bỏ suất đã chiếu, gộp suất trùng.
  - Sắp xếp theo giờ chiếu tăng dần, rồi theo khoảng cách tăng dần.
  - Giờ kết thúc = giờ bắt đầu + thời lượng phim. Có giá nếu suất bán qua Moveek, link đặt vé, footer nguồn và nút "Xem thêm suất" (12 suất mỗi trang).
- **Dự phòng:** Moveek lỗi thì Venus thử nguồn theo thứ tự trong config. MoMo báo `blocked`, Terra hiện lỗi nguồn, Venus báo rõ cho người dùng.
- **F9:** nút 📅 trên từng suất gọi `schedule.create_event_draft` (thêm `lat/lon` tuỳ chọn). Saturn đăng bản nháp dưới tên Saturn gồm 3 sự kiện: đi, xem phim, về. Chỉ ghi lịch khi người dùng xác nhận.
- **Card `showtime_list`:** thêm địa chỉ rạp, nhãn độ tuổi, ghi chú, dòng "Suất 1–12 / N".
- **Mã dùng chung:** bộ hiểu ngày/giờ tiếng Việt chuyển vào `orbit/core/vntime.py` để module không import module khác.
- **Test không ra Internet:** transport mặc định trả 503, chờ duyệt nguồn trong test chỉ 1 giây.

## Nghiệm thu (✅/❌ từng tiêu chí, kèm cách đã kiểm chứng)
1. ✅ **Khảo sát nguồn:** đã có `docs/sources/moveek.md` và `docs/sources/momo.md`, không chứa dữ liệu cá nhân. `check_secrets` sạch.
2. ✅ **Adapter Moveek và test parser:**
   - `test_real_region_page`, `test_real_cinema_page`, `test_real_now_showing` chạy trên fixtures local. Fixtures nằm trong `.gitignore` và test tự bỏ qua khi thiếu.
   - `test_layout_changed` kiểm tra trường hợp trang đổi cấu trúc thì báo `layout_changed`.
3. ✅ **`cin_cinemas`:** tọa độ lấy từ Moveek, địa chỉ từ JSON-LD, cache 30 ngày qua gateway và bảng.
4. ✅ **F7** (`test_f7_*`, trên Moveek giả, dữ liệu giả):
   - đúng khung giờ
   - đúng thứ tự giờ → khoảng cách
   - giờ kết thúc = bắt đầu + 124 phút
   - giá, ngôn ngữ, link đặt vé hoặc link trang rạp
   - bán kính 2,5 km
   - điểm gốc theo địa điểm trong câu
   - ngày mai và cả danh sách mọi phim
   - phân trang
   - footer nguồn
   - kiểm tra adapter không gọi đường dẫn robots cấm

   **Thử với dữ liệu thật** (một lần, 11 request): "tối nay từ 8 giờ xem phim <phim đang chiếu>" trả 10 suất trong khoảng 20:00–22:15, đúng thứ tự và đủ trường; mất khoảng 20 giây vì rate limit.
5. ⚠️ **Dự phòng MoMo** (`test_moveek_broken_falls_back_and_reports`):
   - Moveek hỏng thì nguồn chuyển `broken`, Terra báo, MoMo ghi `blocked` và Venus báo cho người dùng.
   - **Không trả được kết quả từ MoMo**, vì MoMo yêu cầu vượt cơ chế chống bot.
6. ✅ **F9** (`test_f9_add_to_calendar_creates_saturn_draft`): bản nháp Saturn có 3 sự kiện (đi, xem phim 20:15–22:19, về) và chưa ghi gì vào lịch.
7. ✅ **Kết quả chạy toàn bộ:**
   - pytest 105 passed
   - ruff sạch
   - vitest 10 passed
   - e2e 13 passed (đã xem ảnh `03-venus-reply`, `15-card-showtimes`)
   - `check_secrets` sạch

## Checklist nghiệm thu tay cho người dùng
1. Mở Orbit và vào phòng **Venus**. Nhắn: "tối nay từ 20h tôi muốn xem <phim đang chiếu>, tôi đang ở <địa điểm>".
2. Lần đầu, Terra hiện card "Venus muốn truy cập Moveek". Bấm **Duyệt**, rồi hỏi lại nếu Venus báo hết thời gian chờ.
3. Kiểm tra kết quả:
   - các suất sắp theo giờ, cùng giờ thì rạp gần hơn đứng trước
   - mỗi dòng có rạp, địa chỉ, khoảng cách và footer "Nguồn: Moveek · lấy lúc …"
4. Thử "phim tối nay quanh tôi": chỉ hiện các rạp trong 2,5 km quanh nhà.
5. Bấm 📅 ở một suất: Saturn gửi bản nháp đi, xem phim, về. Bấm Huỷ (hoặc Xác nhận nếu đang "dùng lịch thử").

## Cách chạy / build (lệnh chính xác)
- Dev: `./scripts/dev.ps1` · Headless: `python -m orbit --headless`
- Test: `cd backend; pytest -q` · `ruff check backend` · `cd frontend; npm test` · `npm run build; npm run e2e`
- Test parser trên dữ liệu thật: tải trang về `backend/modules/cinema/tests/fixtures/sources/` (`region_page.html`, `cinema_page.html`, `now_showing.html`; không commit) rồi chạy `pytest tests/test_venus.py`.

## Quyết định đã tự đưa ra / thay đổi so với spec (kèm lý do)
- Không dùng trang `/phim/` của Moveek: trang này trả 406 cho User-Agent thật của app, và app không giả User-Agent trình duyệt. Thay vào đó Venus đọc trang khu vực và trang rạp.
- Mỗi lần tra chỉ đọc 8 rạp gần điểm gốc nhất (`cinema.max_cinemas`) để giữ rate limit. "Lấy toàn khu vực" vì vậy là lấy 8 rạp gần nhất trong khu vực.
- Không geocode địa chỉ rạp: Moveek đã cung cấp tọa độ.
- MoMo chỉ được đăng ký nguồn và đánh dấu `blocked`, vì không được vượt bot-guard.
- Giá vé và số ghế trống bị ẩn khi nguồn không có. Moveek không công khai số ghế.
- Hợp đồng `schedule.create_event_draft` nhận thêm `lat/lon` tuỳ chọn, tương thích ngược.
- Chi tiết trong `docs/DECISIONS.md`.

## Vấn đề tồn đọng / rủi ro
- Chưa có nguồn dự phòng dùng được. Nếu Moveek đổi cấu trúc trang, Terra sẽ báo `layout_changed` và chỉ cần sửa một file `sources/moveek.py`. Có thể thêm adapter cho trang của chuỗi rạp nếu robots và cơ chế chặn cho phép.
- Mỗi lần tra mất khoảng 20 giây khi chưa có cache (8 rạp × 2 giây). Hỏi lại trong 30 phút thì lấy từ cache.
- Giá vé chỉ có với suất bán qua Moveek. Phần lớn suất của các chuỗi lớn không có giá.

## Người dùng cần làm
- Duyệt nguồn **Moveek** khi Terra hỏi (một lần).
- Vẫn còn từ Giai đoạn 1: làm Phụ lục B để tạo `secrets/google_client_secret.json`, sau đó mở Orbit để đăng nhập Google. Lịch "Orbit Test" sẽ được tạo tự động.
- Điền `.env`: `GEMINI_API_KEY`, `ORS_API_KEY`, `NOMINATIM_EMAIL` (không bắt buộc, nhưng có thì hiểu câu và tính đường tốt hơn).
- Tự chạy `./scripts/create_shortcut.ps1` nếu muốn có shortcut ngoài Desktop.

## Commit: (điền sau khi commit) · Repo: https://github.com/trieutienthanh284/orbit-assistant

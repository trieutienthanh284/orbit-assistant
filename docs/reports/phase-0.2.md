# Báo cáo Giai đoạn 0.2 — Lõi dịch vụ
## Kết quả: Hoàn thành (2 việc chờ `GEMINI_API_KEY` thật để kiểm tra tay)

## Đã làm
- **Giao diện mặc định gọn** (theo yêu cầu, spec v0.3): cửa sổ 1100×700 (tối thiểu 900×600), sidebar 232px và thu thành dải icon 68px khi < 960px, panel phải 288px. Panel là cột cố định khi cửa sổ ≥ 1240px; hẹp hơn thì mở dạng ngăn trượt. Sửa lỗi nút panel không có tác dụng ở cửa sổ nhỏ.
- **Bus & capability** (`orbit/core/bus.py`): `request` có timeout và trả lỗi có cấu trúc (`unavailable`/`timeout`/`invalid`/`error`), `publish`/`subscribe`, JSON Schema của capability ở `/api/capabilities`.
- **Quy tắc kiến trúc:** `orbit/core/isolation.py` quét AST, bắt import `orbit_modules.<khác>`, `modules.<khác>` và import tương đối vượt ra ngoài module. `ModuleDB` chặn module truy cập bảng core.
- **LLM wrapper** (`orbit/core/llm.py`): Gemini REST, structured output (schema pydantic → `responseSchema`), retry 429/5xx, ghi `llm_usage`; `models.list` → tự chọn `fast` = flash-lite mới nhất và `smart` = flash mới nhất, ưu tiên bản ổn định.
- **Task F3** (`orbit/core/tasks.py`): mỗi bot có tối đa một task mở trên mỗi phòng. Ngữ cảnh gửi LLM gồm persona, hồ sơ rút gọn, `task.state` và ≤ 10 tin của task đang mở; card được rút thành một dòng. Task đóng khi người dùng nói "xong / ok cảm ơn", khi module gọi `close_task`, hoặc sau 2 giờ không hoạt động. Khi đóng: tin được archived và thay bằng chip `task_summary`, bấm vào sẽ tải lại tin cũ.
- **Source Gateway** (`orbit/core/sources.py`): lần đầu dùng nguồn thì gửi card duyệt và chờ tối đa 2 phút; rate limit 1 request/2 giây/domain, timeout 15 giây, cache theo TTL, ghi `fetch_log`. Lỗi được phân loại `blocked` (403/429/captcha, không vượt), `layout_changed`, `timeout`, `network`, `unknown`, và cập nhật health. Module chỉ được dùng `SourcesFacade` (không tự duyệt nguồn).
- **geo** (`orbit/core/geo.py`): Nominatim (cache 30 ngày, đánh giá độ chính xác house/street/area), ORS `driving-car` (cache theo tọa độ làm tròn ~100 m, 7 ngày), công thức mục 8, ước tính thô khi ORS lỗi hoặc thiếu key. Capability `geo.geocode`, `geo.route`.
- **Mercury:** luật từ khóa lấy từ `intents_hint` → Gemini → chip chọn bot. Khi chuyển tin thì hiện dòng `↪ Mercury chuyển cho @X` (lưu lại trong lịch sử).
- **Terra:**
  - F0: liệt kê cấu hình còn thiếu trong phòng riêng; lần chạy đầu tự geocode địa chỉ nhà rồi gửi `profile_confirm`.
  - F10: "tôi chuyển nhà đến …", nhập tọa độ thủ công, "đặt bán kính …".
  - Lệnh "nguồn", "thu hồi/duyệt <nguồn>", "token tháng này", "dọn dẹp lịch sử" (nén zlib + VACUUM), "kiểm tra hệ thống".
  - Thông báo nguồn lỗi gửi vào Sảnh và phòng Terra, kèm nút [Mở trang] [Thử lại] [Tạm tắt nguồn].
  - Capability `profile.get/set` (`set` luôn cần người dùng xác nhận), `sources.check`, `sources.report_failure`.
- **Card UI:** có đủ 13 type ở mục 4.5 và `bot_chips`. Nút trên card gửi `card_action`, card cập nhật tại chỗ (`message_updated`) và hiện nhãn trạng thái. Trang mẫu `/#/cards` có 18 mẫu, dùng dữ liệu giả.
- REST mới: `/api/actions`, `/api/tasks/{id}/messages`, `/api/profile`, `/api/sources`, `/api/sources/{id}/approve|revoke|deny`, `/api/capabilities`; panel phải lấy dữ liệu nguồn và việc chờ xử lý thật.

## Nghiệm thu (✅/❌ từng tiêu chí, kèm cách đã kiểm chứng)
1. ✅ Module demo gọi capability của module khác qua bus; test "không import chéo" bắt được vi phạm giả lập. Kiểm chứng bằng pytest:
   - `test_demo_module_calls_other_module_capability_via_bus`: demo gọi `profile.get`; gọi capability không tồn tại thì nhận `unavailable`.
   - `test_cross_import_violations_are_detected`: bắt đủ 3 kiểu vi phạm, không báo nhầm import hợp lệ.
2. ✅ Mercury định tuyến; thiếu key thì Terra báo.
   - Không có key: "tối nay có phim gì hay" được chuyển cho Venus nhờ luật từ khóa và hiện dòng định tuyến (pytest và e2e). Câu mơ hồ thì hiện chip chọn bot. Terra liệt kê cấu hình còn thiếu trong phòng riêng (e2e có ảnh chụp).
   - Có key: test với Gemini giả. Độ tin cậy 0,85 thì chuyển cho Jupiter, 0,4 thì hiện chip.
   - *Chưa thử với key thật vì `.env` còn trống.*
3. ✅ Prompt chỉ chứa task đang mở. `test_prompt_contains_only_open_task` chặn request gửi Gemini (giả) và kiểm tra request không chứa tin của task đã đóng, nhưng có state và hồ sơ rút gọn. e2e: "@venus ok cảm ơn" thu gọn task thành chip; bấm chip mở lại lịch sử; tin của task cũ biến khỏi luồng chính.
4. ✅ Nguồn thử nghiệm chạy trên server giả (`httpx.MockTransport`):
   - Lần đầu hiện card duyệt; bấm [Duyệt] thì lấy được dữ liệu; thu hồi thì bị chặn.
   - Có test cho từ chối và hết hạn chờ duyệt.
   - 6 loại lỗi đều được phân loại đúng, cập nhật health và `fetch_log`. Terra gửi card báo lỗi đúng loại vào cả Sảnh và phòng Terra.
   - Rate limit theo domain có test riêng.
5. ✅ Lần chạy đầu, địa chỉ trong `profile.local.yaml` (dữ liệu giả trong test) được geocode và hiện `profile_confirm`. Bấm Xác nhận thì hồ sơ được lưu; khởi động lại không hỏi lại. Lệnh "@terra tôi chuyển nhà đến …" giữ nguyên dấu và chưa ghi gì khi chưa xác nhận. Có test cho nhập tọa độ thủ công và cho trường hợp không tìm thấy địa chỉ (bot hỏi tọa độ).
6. ✅ Công thức di chuyển có đủ ví dụ mục 8 (10→15, 12→20, 25→35; giờ cao điểm 10→30, 25→45), test biên giờ cao điểm, `city_factor`, ORS lỗi hoặc không có key thì dùng ước tính thô.

Test tự động: pytest 68 ✅ · ruff ✅ · vitest 10 ✅ · tsc ✅ · e2e Playwright 13 ✅ (cửa sổ 1100×700, 1400×880, 900×600, trang card tối/sáng; đã tự xem ảnh) · `check_exe.ps1` PASS · `check_secrets --all` sạch.

## Checklist nghiệm thu tay cho người dùng
- [ ] Mở `dist\Orbit\Orbit.exe`: cửa sổ nhỏ 1100×700 như ảnh bạn gửi; thu nhỏ dưới ~960px thì sidebar thành dải icon.
- [ ] Bấm nút panel (góc phải trên): panel trượt ra; Esc để đóng. Phóng to cửa sổ: panel thành cột cố định.
- [ ] Phòng Terra: thấy danh sách cấu hình còn thiếu và card **Xác nhận địa chỉ nhà**. Bấm "Xem trên OpenStreetMap" để kiểm tra vị trí, rồi bấm Xác nhận (hoặc Nhập tọa độ thủ công).
- [ ] Ở Sảnh gõ "tối nay có phim gì hay" (không @): thấy dòng `↪ Mercury chuyển cho @Venus`.
- [ ] Gõ "@venus ok cảm ơn": các tin thu gọn thành chip "Đã chốt…"; bấm chip để xem lại.
- [ ] Phòng Terra gõ "nguồn", "token tháng này".
- [ ] Xem trang mẫu card: chạy `./scripts/dev.ps1` rồi mở `http://localhost:5173/#/cards` trong trình duyệt.

## Cách chạy / build (lệnh chính xác)
```powershell
cd D:\chatbot
./scripts/dev.ps1                       # dev: cửa sổ Orbit + hot reload
./scripts/build.ps1                     # → dist\Orbit\Orbit.exe
./scripts/check_exe.ps1                 # kiểm chứng exe (timeout 60s)
cd backend; ..\.venv\Scripts\python -m pytest -q; ..\.venv\Scripts\ruff check .
cd ..\frontend; npm test; npm run build; npm run e2e
```

## Quyết định đã tự đưa ra / thay đổi so với spec (kèm lý do)
- Spec v0.3: cửa sổ mặc định 1100×700, sidebar 232px, panel 288px dạng ngăn trượt khi cửa sổ < 1240px (theo yêu cầu của bạn).
- Gemini gọi thẳng REST, không qua Source Gateway. Nominatim và ORS là nguồn `core`, tự duyệt nhưng vẫn qua gateway. Email Nominatim đặt trong User-Agent, không đưa vào query string.
- Luật từ khóa của Mercury lấy từ `intents_hint` (đã bổ sung từ khóa trong manifest các bot).
- Follow-up trong Sảnh dựa trên task đang mở trong 10 phút. Việc phát hiện "yêu cầu mới khác hẳn" bằng LLM để module tự làm.
- `profile.set` không ghi ngay mà để Terra xin xác nhận. Duyệt và thu hồi nguồn chỉ làm qua Terra.
- Thêm `tzdata` (Windows không có dữ liệu múi giờ). pytest và e2e dùng cấu hình rỗng để không bao giờ đọc key hay địa chỉ thật.
- Chi tiết: `docs/DECISIONS.md`.

## Vấn đề tồn đọng / rủi ro
- Chưa có `GEMINI_API_KEY` nên model đang để mặc định (`gemini-2.5-flash-lite` / `gemini-2.5-flash`). Khi có key, app tự gọi `models.list` lúc khởi động và thay nếu model không còn; khi đó ghi lựa chọn thật vào DECISIONS.
- Chưa có `ORS_API_KEY` nên thời gian di chuyển đang là ước tính thô.
- Bấm mục "Chờ xử lý" trên panel phải chưa nhảy tới card (mới chỉ hiện danh sách).
- Trên Windows tiếng Anh, ô ngày giờ của bản nháp sự kiện hiện theo định dạng Mỹ (theo ngôn ngữ hệ điều hành).
- Card lịch, phim và phòng đã có giao diện; dữ liệu thật đến ở giai đoạn 1–3.

## Người dùng cần làm
- Điền `GEMINI_API_KEY`, `ORS_API_KEY`, `NOMINATIM_EMAIL` vào `D:\chatbot\.env`, rồi khởi động lại Orbit.
- Mở phòng Terra và xác nhận địa chỉ nhà.
- Trước Giai đoạn 1: làm Phụ lục B (Google Cloud OAuth), mình sẽ hướng dẫn từng bước.
- Chạy `./scripts/create_shortcut.ps1` nếu chưa chạy.

## Commit: 8959b35 · Repo: https://github.com/trieutienthanh284/orbit-assistant

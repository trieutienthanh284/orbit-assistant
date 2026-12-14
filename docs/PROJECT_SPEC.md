# ORBIT — Trợ lý cá nhân đa bot chạy local

> Đặc tả dự án · v0.3 · 15/12/2026 · Repo **public**: `trieutienthanh284/orbit-assistant`
> Đây là **nguồn sự thật duy nhất** của dự án. Claude Code đọc file này trước khi làm bất cứ việc gì.
> Mọi thay đổi thiết kế phải được ghi vào file này (mục 14 – Changelog) trước khi code theo.
> Thông tin cá nhân (địa chỉ nhà, quy ước lịch riêng, môn học…) **không** nằm ở đây. Chúng nằm trong
> `docs/private/PERSONAL_CONTEXT.md` (gitignore, chỉ có trên máy).

---

## 1. Tầm nhìn & nguyên tắc bắt buộc

Orbit là một app desktop chạy trên Windows, giao diện giống một server Discord hoặc một nhóm Messenger. Mỗi đầu việc (module) do một bot riêng đảm nhận, gọi bằng `@TênBot`. Bộ não ngôn ngữ là Gemini API.

**Nguyên tắc (không được vi phạm):**

1. **Module độc lập.** Mỗi tính năng là một module dạng plugin, do đúng một bot đảm nhận. Thêm module mới **không** được sửa module cũ. Chỉ sửa core khi cần thêm một năng lực dùng chung mới.
2. **Module không import lẫn nhau.** Module chỉ giao tiếp qua Event Bus / Capability Registry (mục 4.4). Có test tự động kiểm tra quy tắc này.
3. **"LLM hiểu ý — Code làm việc — Card hiển thị".** Gemini chỉ dùng để hiểu câu nói, trích xuất tham số (structured output) và tóm tắt. Lọc, sắp xếp, tính toán và định dạng đều do code làm. Lợi ích: kết quả chính xác và tiết kiệm token.
4. **Kiểm soát nguồn ngoài.** Mọi truy cập dữ liệu bên ngoài phải đi qua Source Gateway. Nguồn mới phải được duyệt một lần; đã duyệt thì nằm trong danh sách tin cậy và có thể thu hồi. **Mọi card có dữ liệu ngoài phải ghi tên nguồn và thời điểm lấy.** Schema bắt buộc điều này: card thiếu nguồn thì không render được.
5. **Không tự ý ghi lịch.** Chỉ ghi vào Google Calendar sau khi người dùng bấm xác nhận bản nháp.
6. **Làm theo giai đoạn.** Mỗi bước phải chạy được trên máy (có tiêu chí nghiệm thu) rồi mới sang bước sau.
7. **Repo public: bí mật và dữ liệu cá nhân không bao giờ vào Git.** Không commit API key, token OAuth, database, log, cũng như dữ liệu cá nhân (địa chỉ nhà, email, lịch, môn học, ảnh chụp trang web). Dữ liệu cá nhân chỉ nằm trong các file `*.local.*` và `docs/private/` (đều gitignore). Trước mỗi commit phải chạy `scripts/check_secrets.py`.
8. **Nhẹ và mượt.** Ngữ cảnh LLM được dọn sau mỗi tác vụ. Lịch sử chat được thu gọn. Danh sách tin nhắn dùng virtualization.

---

## 2. Công nghệ

| Lớp | Lựa chọn | Lý do |
|---|---|---|
| Cửa sổ desktop | **pywebview** (dùng Edge WebView2 có sẵn trên Windows 10/11) | App mở trong cửa sổ riêng, không hiện trình duyệt; backend vẫn là Python thuần |
| Backend | Python 3.12, **FastAPI** + uvicorn (chạy trong cùng process, `127.0.0.1`, cổng ngẫu nhiên), WebSocket | Quen thuộc, async, dễ test |
| Giao diện | **React + TypeScript + Vite**, Tailwind CSS, shadcn/ui (Radix), lucide-react (icon), react-virtuoso (danh sách ảo), zustand (state), date-fns | Giao diện đẹp, linh hoạt; Claude Code viết tốt |
| Font | **Be Vietnam Pro** (đóng gói offline qua `@fontsource`) | Font thiết kế riêng cho tiếng Việt, dấu đẹp |
| CSDL | **SQLite** (SQLAlchemy 2 + aiosqlite), migration SQL riêng cho từng module | Local, nhẹ; mỗi module sở hữu bảng của mình |
| LLM | **Gemini API** qua SDK `google-genai`; tên model đặt trong config | Đổi model không cần sửa code |
| Google | `google-api-python-client`, `google-auth-oauthlib` (OAuth Desktop app) | Calendar API (sau này: Sheets) |
| Bản đồ | **Nominatim** (geocoding OSM) + **OpenRouteService** (thời gian di chuyển, key miễn phí) | Miễn phí; có lớp provider để đổi sang dịch vụ khác |
| Lấy dữ liệu web | httpx (ưu tiên tìm endpoint JSON), selectolax/BeautifulSoup; Playwright khi trang render bằng JS | Thử cách nhẹ trước, cách nặng sau |
| Đóng gói | **PyInstaller** (onedir, `--windowed`, icon `.ico`) + script tạo shortcut | Ra file `Orbit.exe`, ghim được lên taskbar |
| Chất lượng | ruff, pytest + pytest-asyncio, vitest (UI tối thiểu) | |

**Luồng chạy:** `Orbit.exe` khởi động FastAPI trong một luồng nền, rồi mở cửa sổ pywebview hiển thị bản build React. App chỉ chạy một phiên: mở lần hai sẽ focus cửa sổ đang có. Đóng cửa sổ là app tắt hẳn, không chạy ngầm.

**Chế độ dev:** `scripts/dev.ps1` chạy Vite dev server (hot reload) và pywebview trỏ vào dev server.

---

## 3. Bot & quy tắc đặt tên

**Chủ đề: Thiên thể (tên khoa học/tiếng Anh).** App tên **Orbit**: bạn là trung tâm, các bot là các hành tinh quay quanh bạn. Bot chính mang tên hành tinh; các thiên thể khác (hành tinh lùn, mặt trăng, sao chổi) để dành cho module mở rộng, nên kho tên gần như vô hạn.

| Bot | Module id | Vai trò | Icon chức năng (lucide) | Màu nhấn | Vì sao chọn tên |
|---|---|---|---|---|---|
| **Mercury** | `router` | Điều phối tin nhắn không có @ | `send` | slate `#94A3B8` | Hành tinh chạy nhanh nhất, mang tên vị thần đưa tin |
| **Terra** | `system` | Nội bộ: hồ sơ (địa chỉ nhà…), cấu hình, duyệt nguồn, báo nguồn hỏng, tình trạng hệ thống | `house` | blue `#3B82F6` | Trái Đất là "nhà", lo việc trong nhà |
| **Saturn** | `schedule` | Lịch trình, Google Calendar, xếp lịch | `calendar-clock` | gold `#EAB308` | Mang tên thần Saturnus (thời gian, mùa vụ), gốc của chữ "Saturday"; vành đai như mặt đồng hồ |
| **Venus** | `cinema` | Tra suất chiếu phim | `clapperboard` | rose `#F472B6` | "Sao Hôm", vì sao sáng nhất buổi tối, đúng giờ đi xem phim |
| **Jupiter** | `room` | Tìm homestay, khách sạn | `bed-double` | orange `#F97316` | Hành tinh lớn nhất, "chủ nhà" của cả đàn mặt trăng, như một khách sạn lớn |

**Dự trữ cho các module mở rộng:**
- Mars: xe máy (công-tơ-mét, gợi ý bảo dưỡng), như các xe tự hành trên sao Hỏa.
- Sol: điện năng (đọc đồng hồ điện, biểu đồ cuối tháng); Mặt Trời là nguồn năng lượng.
- Halley: nhắc nhở định kỳ; sao chổi quay lại theo chu kỳ.
- Ceres: chi tiêu, đi chợ.
- Luna: ghi nhớ sở thích.
- Còn lại: Neptune, Uranus, Pluto, Titan, Europa, Io…

**Quy tắc:**
- Tên bot chỉ là "persona" khai báo trong `manifest.yaml`. Module id đặt theo chức năng, nên đổi tên bot không phải sửa code.
- Mỗi bot có `handle` (viết thường) để @mention: `@saturn`, `@venus`… Không phân biệt hoa thường.
- **Avatar:** hình minh họa hành tinh dạng phẳng, tối giản, tự vẽ bằng SVG (Saturn có vành đai, Jupiter có các dải màu, Terra xanh lam/lục, Venus hồng nhạt, Mercury xám có hố). Góc dưới avatar có badge nhỏ là icon chức năng.
- Màu thương hiệu của app (bong bóng tin của người dùng, nút chính): violet "tinh vân" `#8B5CF6`.

---

## 4. Kiến trúc

```
┌───────────── Cửa sổ pywebview: React UI ─────────────┐
│ Sidebar phòng · Khung chat · Panel phải · Card renderer │
└──────────────────────┬────────────────────────────────┘
                       │ WebSocket (sự kiện) + REST (lịch sử, cấu hình)
┌──────────────────────▼────────────────────────────────┐
│ Gateway (FastAPI) ── Channel adapter: Desktop (nay), Discord (sau) │
│ Conversation Service: phòng, tin nhắn, task, ngữ cảnh │
│ Mercury Router: @mention → bot; không @ → phân loại ý định │
├───────────────────────────────────────────────────────┤
│ Module Runtime: loader + manifest + vòng đời          │
│  system(Terra) schedule(Saturn) cinema(Venus) room(Jupiter) │
├──────────── Event Bus + Capability Registry ──────────┤
│ Core services: LLM(Gemini) · Source Gateway(duyệt,    │
│ cache, health) · Geo(Nominatim/ORS) · Profile ·       │
│ Storage(SQLite + migration) · GoogleAuth · Logging    │
└───────────────────────────────────────────────────────┘
```

### 4.1 Cấu trúc thư mục

```
D:\chatbot\
├─ CLAUDE.md                     # quy tắc cho Claude Code (ngắn)
├─ README.md                     # cài đặt, chạy, build
├─ docs/
│  ├─ PROJECT_SPEC.md            # file này
│  ├─ PROGRESS.md                # checklist tiến độ, cập nhật liên tục (dùng để chạy tiếp khi bị gián đoạn)
│  ├─ DECISIONS.md               # nhật ký quyết định kỹ thuật tự đưa ra (ngày · quyết định · lý do)
│  ├─ reports/                   # báo cáo cuối mỗi giai đoạn (phase-0.1.md, phase-1.md…)
│  ├─ sources/                   # ghi chú khảo sát từng nguồn dữ liệu (không chứa dữ liệu cá nhân)
│  └─ private/                   # KHÔNG commit: PERSONAL_CONTEXT.md (địa chỉ, quy ước lịch riêng…)
├─ backend/
│  ├─ orbit/
│  │  ├─ __main__.py             # entry: python -m orbit [--dev]
│  │  ├─ app.py                  # FastAPI app factory
│  │  ├─ desktop.py              # pywebview window, single-instance
│  │  ├─ config.py               # đọc settings.yaml + .env + profile.local.yaml
│  │  ├─ core/
│  │  │  ├─ bus.py               # pub/sub + request/reply
│  │  │  ├─ registry.py          # capability registry
│  │  │  ├─ modules.py           # loader, manifest, ModuleContext
│  │  │  ├─ conversation.py      # rooms, messages, tasks, context window
│  │  │  ├─ router.py            # Mercury
│  │  │  ├─ blocks.py            # schema card (pydantic) + validate
│  │  │  ├─ llm.py               # Gemini wrapper, structured output, log token
│  │  │  ├─ sources.py           # Source Gateway: duyệt, cache, rate limit, health
│  │  │  ├─ geo.py               # geocode, khoảng cách, route + buffer
│  │  │  ├─ profile.py           # hồ sơ người dùng (đọc/ghi qua Terra)
│  │  │  ├─ storage.py           # engine, migration runner
│  │  │  └─ google_auth.py       # OAuth Desktop flow, token refresh
│  │  └─ api/                    # REST routes + WebSocket
│  ├─ modules/
│  │  ├─ _template/              # khung module mẫu để copy khi thêm module mới
│  │  ├─ system/                 # Terra
│  │  ├─ router/                 # Mercury (persona + prompt phân loại)
│  │  ├─ schedule/               # Saturn
│  │  ├─ cinema/                 # Venus
│  │  └─ room/                   # Jupiter
│  │      ├─ manifest.yaml
│  │      ├─ bot.py              # on_message / on_action
│  │      ├─ capabilities.py     # năng lực cung cấp cho module khác
│  │      ├─ schemas.py          # pydantic: tham số trích xuất, kết quả
│  │      ├─ sources/            # adapter cho từng nguồn (mỗi nguồn 1 file)
│  │      ├─ prompts/            # prompt Gemini của module
│  │      ├─ migrations/         # 001_init.sql, 002_….sql
│  │      └─ tests/
│  └─ tests/                     # test core + test "module không import nhau"
├─ frontend/                     # Vite + React + TS
│  └─ src/
│     ├─ app/                    # layout, routing nội bộ
│     ├─ components/             # Sidebar, ChatView, Composer, RightPanel…
│     ├─ cards/                  # mỗi loại block 1 component + registry
│     ├─ lib/                    # ws client, api client, store
│     └─ styles/
├─ config/
│  ├─ settings.example.yaml      # commit
│  ├─ settings.yaml              # KHÔNG commit (gitignore)
│  ├─ profile.local.yaml         # KHÔNG commit: địa chỉ nhà, mặc định cá nhân
│  └─ naming_rules.local.yaml    # KHÔNG commit: emoji theo môn học/chủ đề riêng (gộp đè lên luật chung)
├─ secrets/                      # KHÔNG commit: google_client_secret.json, token.json
├─ .env                          # KHÔNG commit: GEMINI_API_KEY, ORS_API_KEY
├─ assets/                       # orbit.ico, logo.svg
└─ scripts/                      # dev.ps1, build.ps1, create_shortcut.ps1, check_secrets.py
```

Dữ liệu runtime (database, log, cache) nằm trong `ORBIT_HOME`:
- Chế độ dev: `D:\chatbot\.orbit\` (gitignore).
- Bản build: `%LOCALAPPDATA%\Orbit\`.

### 4.2 Hợp đồng module

```python
class BotModule(Protocol):
    manifest: Manifest

    async def setup(self, ctx: ModuleContext) -> None:
        """Đăng ký capability, khai báo nguồn, chạy migration của module."""

    async def on_message(self, msg: IncomingMessage, turn: TurnContext) -> list[Block]:
        """Xử lý tin nhắn gửi cho bot; trả về các block (card)."""

    async def on_action(self, action: CardAction, turn: TurnContext) -> list[Block]:
        """Xử lý khi người dùng bấm nút trên card của module này."""
```

`ModuleContext` cung cấp: `bus`, `llm`, `db` (chỉ bảng của module), `sources` (gateway), `geo`, `profile` (chỉ đọc; ghi qua Terra), `config` (phần của module), `log`.
`TurnContext` cung cấp: room, task hiện tại (state + tin nhắn gần nhất), hàm `reply()`, `update_card()`, `ask()` (hỏi lại khi thiếu tham số).

### 4.3 Manifest (ví dụ `modules/schedule/manifest.yaml`)

```yaml
id: schedule
version: 0.1.0
enabled: true
bot:
  name: Saturn
  handle: saturn
  role: "Lịch trình"
  icon: hourglass
  color: "#0EA5E9"
  intro: "Mình lo lịch của bạn: xem lịch, thêm sự kiện, tìm giờ trống."
  quick_actions: ["Lịch hôm nay", "Lịch tuần này", "Tìm giờ trống"]
capabilities_provided:
  - schedule.list_events
  - schedule.free_windows
  - schedule.create_event_draft
capabilities_required:
  - profile.get
  - geo.route
sources: []          # Calendar là dữ liệu của chính người dùng → không cần duyệt
intents_hint:        # gợi ý cho Mercury khi tin nhắn không có @
  - "xem lịch, thêm lịch, nhắc, hẹn, giờ trống, xếp lịch"
```

### 4.4 Event Bus & Capability

- `bus.request("<module>.<verb>", payload, timeout=10s) -> result`: gọi đồng bộ tới module sở hữu capability. Payload và kết quả là pydantic model khai báo trong `schemas.py` của module cung cấp, được export dạng JSON Schema để module khác không cần import code.
- `bus.publish("<module>.<event>", payload)`: phát sự kiện (ví dụ `schedule.event_created`, `sources.health_changed`).
- Capability không tồn tại (module bị tắt) thì trả về lỗi có cấu trúc, để bot gọi báo "tính năng X đang tắt" thay vì crash.
- **Capability giai đoạn 1:**

| Capability | Chủ | Mô tả |
|---|---|---|
| `profile.get` / `profile.set` | system | Đọc/ghi hồ sơ. `set` chỉ do Terra gọi sau khi người dùng xác nhận |
| `sources.check` | system | Kiểm tra nguồn đã được duyệt chưa; chưa thì Terra gửi card xin duyệt |
| `sources.report_failure` | system | Module báo nguồn lỗi; Terra thông báo cho người dùng |
| `geo.geocode`, `geo.route` | core | Địa chỉ → tọa độ; thời gian di chuyển (đã cộng dự trù) |
| `schedule.list_events` | schedule | Sự kiện trong khoảng thời gian |
| `schedule.free_windows` | schedule | Các khoảng trống (có lọc theo độ dài tối thiểu) |
| `schedule.create_event_draft` | schedule | Module khác nhờ Saturn đăng một bản nháp sự kiện vào phòng hiện tại |

### 4.5 Block (card) schema

Module chỉ trả về JSON block. UI có sẵn component cho từng loại, nên **module không cần viết code giao diện**.

```jsonc
{
  "id": "blk_…",
  "type": "showtime_list",           // xem danh sách bên dưới
  "owner_module": "cinema",
  "data": { … },                     // theo schema của từng type
  "actions": [ { "id": "add_to_calendar", "label": "📅 Thêm vào lịch", "payload": {…}, "style": "primary" } ],
  "meta": {
    "sources": [ { "name": "Moveek", "url": "https://…", "fetched_at": "2026-12-15T19:42:00+07:00" } ],
    "collapsible": true
  }
}
```

| Type | Dùng cho |
|---|---|
| `text` | Markdown rút gọn (đậm, nghiêng, link, list) |
| `notice` | Thông báo info/success/warning/error |
| `event_list` | Lịch ngày/tuần (nhóm theo ngày, chấm màu theo colorId) |
| `event_draft` | Bản nháp sự kiện: sửa trực tiếp các trường + [Xác nhận] [Sửa] [Huỷ] |
| `conflict_warning` | Cảnh báo trùng giờ + [Vẫn tạo] [Chọn giờ khác] [Huỷ] |
| `slot_options` | 2–3 phương án giờ để chọn |
| `event_created` | Xác nhận đã ghi lịch + link Google Calendar + [Hoàn tác] |
| `showtime_list` | Danh sách suất chiếu |
| `room_table` | Bảng phòng nghỉ (sắp xếp được, phân trang) |
| `approval_request` | Xin duyệt nguồn: [Duyệt] [Từ chối] |
| `source_status` | Tình trạng các nguồn |
| `profile_confirm` | Xác nhận thay đổi hồ sơ (địa chỉ + tọa độ + link OSM) |
| `task_summary` | Task đã chốt, thu gọn thành một dòng (bấm để mở) |

**Ràng buộc:** block có dữ liệu lấy từ nguồn ngoài (`showtime_list`, `room_table`…) bắt buộc có `meta.sources` không rỗng. Nếu thiếu, pydantic báo lỗi và block không được gửi. Footer nguồn render giống nhau ở mọi card: `Nguồn: Moveek · lấy lúc 19:42, 15/12/2026`.

### 4.6 Giao thức UI ⇄ backend

**WebSocket** `/ws`
- Client → server: `send_message {room_id, text, client_msg_id}`, `card_action {message_id, block_id, action_id, payload}`, `load_task {task_id}`.
- Server → client: `message_created`, `message_updated` (card thay đổi trạng thái), `bot_typing {room_id, bot}`, `routing_notice {room_id, to_bot}`, `task_closed {task_id, summary}`, `toast`.

**REST** (tiền tố `/api`)
- `GET /bots`, `GET /rooms`, `GET /rooms/{id}/messages?before=&limit=50`
- `GET /tasks/{id}/messages` (mở lại task đã thu gọn)
- `GET /profile`, `GET /sources`, `POST /sources/{id}/approve|revoke`
- `GET /panel/today` (dữ liệu panel phải), `GET /health`

### 4.7 Channel adapter (để dành cho Discord)

Conversation Service không biết UI là gì. Mỗi kênh là một adapter chuyển tin nhắn và block qua lại. Sau này adapter Discord sẽ render block thành embed và nút bấm, đồng thời nhận ảnh từ điện thoại cho module Sol/Mars.

---

## 5. Giao diện

### 5.1 Bố cục (cửa sổ mặc định 1100×700 — gọn; tối thiểu 900×600; người dùng phóng to tuỳ ý)

```
┌──────────────┬──────────────────────────────────────────┬──────────────────┐
│ 🪐 ORBIT      │ # Sảnh Orbit         👥 5   🔍   ☰ panel  │ HÔM NAY · T3 15/12│
│ [🔍 Tìm…]    │──────────────────────────────────────────│ ▸ 08:00 📚 Tự học │
│              │            ── Thứ Ba, 15/12 ──           │ ▸ 14:10 🔢 Lớp học│
│ NHÓM         │ (♄) Saturn                        19:30  │ ▸ 19:30 📚 Tự học │
│ ✦ Sảnh Orbit●│  ┌ Lịch hôm nay ───────────────────┐    │                  │
│              │  │ ● 08:00–10:30 📚 Tự học: …      │    │ SẮP TỚI (7 ngày) │
│ TRÒ CHUYỆN   │  └─────────────────────────────────┘    │  …               │
│ (♄) Saturn   │                       @venus tối nay… ▐ │ CHỜ XỬ LÝ (2)    │
│ (♀) Venus    │                     (bong bóng violet)  │  • Bản nháp lịch │
│ (♃) Jupiter  │ (♀) Venus                               │  • Duyệt nguồn   │
│ (⊕) Terra  ⚠ │  ┌ Suất chiếu ─────────────────────┐    │                  │
│              │  │ 20:15→22:28 · 2D PĐ · 90.000đ   │    │ NGUỒN DỮ LIỆU    │
│              │  │ 📍 Rạp A · 2,1 km               │    │  🟢 Moveek       │
│              │  └ Nguồn: Moveek · 19:42 15/12 ───┘    │  🟡 Agoda        │
│──────────────│  ✅ Đã chốt: Xem phim X 20:15 (mở)       │                  │
│ (T) Bạn      │──────────────────────────────────────────│                  │
│ ⚙ Cài đặt ☾  │ [＋] Nhắn @ để gọi bot…              [➤] │                  │
│              │ [Lịch hôm nay] [Lịch tuần] [Tìm giờ trống]│                  │
└──────────────┴──────────────────────────────────────────┴──────────────────┘
   232px                    co giãn (tối đa 860px nội dung)         288px (ẩn/hiện)
(♄ ♀ ♃ ⊕ = vị trí avatar hành tinh SVG; dữ liệu trong hình chỉ là ví dụ)
```

### 5.2 Thành phần & hành vi

- **Sidebar trái (232px; cửa sổ < 960px thì thu thành dải icon 68px, rê chuột hiện tên):** logo, ô tìm kiếm tin nhắn; nhóm "NHÓM" (Sảnh Orbit, nơi gọi @ và các bot phối hợp); nhóm "TRÒ CHUYỆN RIÊNG" với từng bot (avatar hành tinh SVG + badge icon chức năng, tên, vai trò nhỏ, chấm chưa đọc). Mercury không có phòng riêng. Terra hiện huy hiệu ⚠ khi có nguồn lỗi. Đáy sidebar: người dùng, cài đặt, bật/tắt sáng tối.
- **Khung chat:** tin của người dùng ở bên phải (bong bóng violet); tin của bot ở bên trái (avatar + tên màu nhấn + giờ). Có vạch phân cách ngày. Card rộng tối đa 640px, bo góc 12px, viền mảnh, footer nguồn chữ nhỏ màu mờ. Khi bot đang xử lý: hiện "Venus đang tìm…" kèm skeleton. Mercury chuyển tin thì hiện một dòng hệ thống nhỏ: `↪ Mercury chuyển cho @Venus`.
- **Composer:** gõ `@` thì hiện popover chọn bot (avatar + vai trò; phím ↑↓ Enter). Enter để gửi, Shift+Enter để xuống dòng. Nút ＋ để dành cho đính kèm ảnh (giai đoạn sau). Hàng chip thao tác nhanh lấy từ `quick_actions` của bot (trong phòng riêng) hoặc gợi ý chung (trong Sảnh).
- **Panel phải (288px, ẩn/hiện):** cửa sổ ≥ 1240px thì là cột cố định (mặc định mở); hẹp hơn (gồm cỡ mặc định 1100px) thì nút ☰ mở panel dạng **ngăn trượt đè lên khung chat** (Esc hoặc bấm ra ngoài để đóng). Hôm nay (timeline lịch), Sắp tới 7 ngày, Chờ xử lý (bản nháp chưa xác nhận, nguồn chờ duyệt; bấm để nhảy tới card), Nguồn dữ liệu (🟢 ổn / 🟡 chậm / 🔴 lỗi). Trong phòng riêng của bot: thêm phần giới thiệu bot và các nguồn bot đó dùng.
- **Task đã chốt:** thu gọn thành `✅ Đã chốt: <tóm tắt>`; bấm thì tải lại tin nhắn cũ từ DB (lazy).

### 5.3 Phong cách

- Mặc định giao diện tối kiểu "không gian" (nền `#0B0D14`, có thể thêm vài chấm sao rất mờ ở nền sidebar, bề mặt `#171A23`, viền `#262A36`, chữ `#E6E8EF`); có giao diện sáng. Font Be Vietnam Pro: 14px nội dung, 13px phụ.
- Màu chỉ dùng làm điểm nhấn (avatar, tên bot, viền trái card 3px theo màu bot). Nền và thẻ giữ trung tính để không rối mắt.
- Chuyển động nhẹ (150–200ms) khi tin nhắn xuất hiện và card mở/thu.
- Hiệu năng: react-virtuoso; mỗi lần tải 50 tin; card ngoài viewport không render; task cũ đã thu gọn.

---

## 6. Luồng hoạt động

### F0 — Khởi động lần đầu
1. Tạo `ORBIT_HOME`, chạy migration core rồi migration từng module, seed phòng: Sảnh Orbit và mỗi bot một phòng riêng (đọc từ manifest).
2. Terra kiểm tra cấu hình: `.env` có `GEMINI_API_KEY` chưa; có `profile.local.yaml` thì nạp hồ sơ. Thiếu gì thì Terra gửi checklist vào phòng riêng của Terra.
3. Địa chỉ nhà chưa có tọa độ thì chạy flow F10 (geocode và xác nhận).

### F1 — Gửi tin và điều phối (Mercury)
1. Người dùng gửi tin. Lưu `messages`, phát `message_created`.
2. Đang ở **phòng riêng** của bot X thì giao thẳng cho X.
3. Ở **Sảnh**:
   - Có `@handle` thì giao cho các bot được nhắc. Nhiều bot thì mỗi bot xử lý phần của mình theo thứ tự xuất hiện.
   - Không có @ nhưng có task đang mở với một bot trong 10 phút gần nhất thì coi là trả lời tiếp cho bot đó.
   - Các trường hợp còn lại thì Mercury phân loại: luật từ khóa trước (rẻ, nhanh), sau đó mới gọi Gemini model nhanh với `intents_hint` của các module. Độ tin cậy ≥ 0,7 thì chuyển và hiện dòng `↪ Mercury chuyển cho @X`. Thấp hơn thì Mercury hỏi lại bằng chip chọn bot.
4. Bot xử lý xong trả về block. Lưu rồi đẩy lên UI.

### F2 — Duyệt nguồn, lấy dữ liệu, báo lỗi
1. Adapter gọi `sources.fetch(source_id, …)`. Gateway kiểm tra trạng thái nguồn:
   - `approved`: lấy dữ liệu (rate limit 1 request / 2 giây / domain, timeout 15 giây, cache theo TTL).
   - `pending` hoặc chưa có: Terra gửi `approval_request` vào **phòng hiện tại**: "Venus muốn truy cập **Moveek** (moveek.com) để lấy suất chiếu. [Duyệt] [Từ chối]". Bot gọi chờ tối đa 2 phút; hết hạn hoặc bị từ chối thì báo không lấy được và gợi ý nguồn khác.
   - `revoked` hoặc `denied`: không lấy; bot báo rõ.
2. Module được **đề xuất nguồn mới** (ví dụ Venus thấy cần thêm trang Beta Cinemas): đăng ký nguồn `pending` kèm lý do, rồi đi qua bước duyệt như trên.
3. Mỗi lần lấy dữ liệu ghi `fetch_log`. Lỗi được phân loại:
   - `blocked`: 403/429/captcha. **Không tìm cách vượt captcha hay chặn.**
   - `layout_changed`: parser không tìm thấy dữ liệu đáng lẽ phải có.
   - `timeout`, `network`, `unknown`.
4. Có lỗi thì cập nhật `sources.health` và module gọi `sources.report_failure`. **Terra** (không phải bot nghiệp vụ) gửi thông báo vào Sảnh và phòng riêng của Terra:
   > ⚠️ Nguồn **Moveek** đang lỗi: *cấu trúc trang thay đổi* (không tìm thấy suất chiếu). Lần ổn gần nhất: 21:05 14/12. File cần sửa: `modules/cinema/sources/moveek.py`. [Mở trang] [Thử lại] [Tạm tắt nguồn]

   Bot nghiệp vụ chỉ nói ngắn: "Một số nguồn đang lỗi, Terra đã báo chi tiết." Sau đó trả kết quả từ các nguồn còn hoạt động (nếu có).

### F3 — Vòng đời task và ngữ cảnh (tiết kiệm token)
- **Task** là một yêu cầu trọn vẹn (ví dụ "tìm suất phim X tối nay"). Mỗi bot có tối đa một task đang mở trên mỗi phòng.
- Gemini chỉ nhận: persona và luật của bot, hồ sơ rút gọn (chỉ các trường cần), `task.state` (JSON các tham số đã có), tối đa 10 tin gần nhất **của task đang mở**. Card cũ được rút thành một dòng tóm tắt, ví dụ `[Đã hiện 12 suất phim X từ 20:00; người dùng chọn #3]`. Không bao giờ gửi HTML thô cho Gemini.
- **Đóng task** khi: người dùng xác nhận hành động cuối (đã ghi lịch, đã chọn xong), nói "xong / ok cảm ơn", bắt đầu yêu cầu mới rõ ràng khác (phát hiện bằng LLM), hoặc task không có hoạt động sau 2 giờ.
- Khi đóng: tạo tóm tắt ≤ 200 ký tự (ưu tiên dùng template, không cần LLM nếu được), đánh dấu tin nhắn `archived`, UI thu gọn thành `task_summary`. **Lần gọi LLM sau không còn thấy các tin này.**
- Mỗi lần gọi LLM ghi `llm_usage`. Terra có lệnh "@terra token tháng này".
- Database: tin nhắn archived hơn 90 ngày được nén (zlib) phần `blocks_json`. Terra có lệnh dọn dẹp và `VACUUM`.

### F4 — Saturn: xem lịch
"@saturn lịch hôm nay / tuần này / thứ 7": đọc calendar chính và lịch "Holidays in Vietnam" (chỉ đọc), trả về `event_list` nhóm theo ngày. Mỗi sự kiện có chấm màu theo colorId, giờ, tiêu đề, địa điểm. Sự kiện trùng giờ được đánh dấu ⚠.

### F5 — Saturn: thêm sự kiện từ tin nhắn
1. Gemini trích xuất bằng structured output: `title_raw, category, date, start, end|duration, location, description, recurrence?`.
2. Code áp quy tắc đặt tên và màu (mục 7), nhắc trước theo `schedule.reminder_minutes` (popup).
3. Kiểm tra trùng giờ với các sự kiện **opaque** (sự kiện đánh dấu "rảnh"/transparent không tính là bận). Có trùng thì gửi `conflict_warning` để người dùng chọn.
4. Gửi `event_draft` (các trường sửa được). Người dùng bấm [Xác nhận] thì ghi vào Calendar với `extendedProperties.private`: `{orbit: "1", task_id, module}`.
5. Gửi `event_created` kèm link và nút [Hoàn tác] trong 10 phút. Ghi `sch_event_log`. Đóng task.

### F6 — Saturn: tự xếp lịch có di chuyển
Ví dụ: "@saturn xếp cho tôi lịch bảo dưỡng xe 2 tiếng ở <địa chỉ> trong tuần này".
1. Trích xuất: hoạt động, thời lượng, địa điểm, khoảng ngày (mặc định 7 ngày tới), ràng buộc thêm.
2. `geo.geocode(địa điểm)`. Nếu OSM có thẻ `opening_hours` thì giới hạn theo giờ mở cửa; không có thì ghi chú "chưa rõ giờ mở cửa".
3. Với mỗi khoảng trống (khung cho phép 00:00–23:59 giao với giờ mở cửa):
   - Điểm đi = địa điểm của sự kiện liền trước trong ngày (nếu có), ngược lại là nhà.
   - Điểm về = địa điểm của sự kiện liền sau (nếu có), ngược lại là nhà.
   - Thời gian đi/về tính bằng `geo.route` theo **quy tắc mục 8**.
   - Cần đủ: đi + thời lượng + về.
4. Chọn 3 phương án sớm nhất và ưu tiên rơi vào các ngày khác nhau. Gửi `slot_options`.
5. Người dùng chọn thì gửi bản nháp gồm 3 sự kiện: `🛵 Di chuyển: Nhà → <nơi>`, `🛵🔧 Bảo dưỡng xe`, `🛵 Di chuyển: <nơi> → Nhà`. Xác nhận thì ghi lịch rồi báo lại (giống F5).

### F7 — Venus: tra suất chiếu
Ví dụ: "@venus tối nay từ 8 giờ tôi muốn xem phim X, tôi đang ở Y".
1. Trích xuất: `movie, date, time_from, time_to (mặc định 23:59), location_text?, near_me?, area (mặc định "Hà Nội")`.
2. Xác định điểm gốc: có Y thì geocode Y; không có thì dùng nhà. Câu có "quanh tôi / gần đây" thì bán kính = `cinema.near_me_radius_km` (2,5 km); không có thì lấy toàn khu vực.
3. Lấy suất chiếu qua các nguồn đã duyệt (thứ tự trong config). Chuẩn hóa tên phim (bỏ dấu, so khớp mờ). Gộp các suất trùng giữa nhiều nguồn.
4. Tọa độ rạp lấy từ bảng `cin_cinemas` (geocode địa chỉ công khai của rạp một lần, cache 30 ngày). Tính khoảng cách đường chim bay.
5. Lọc theo khung giờ (và bán kính nếu có). **Sắp xếp: giờ chiếu tăng dần, sau đó khoảng cách tăng dần.**
6. Gửi `showtime_list`. Mỗi dòng:
   `20:15 → 22:28 · <Tên phim> · 2D · Phụ đề · 90.000đ · còn 34 ghế`
   `📍 <Tên rạp> — <địa chỉ> · 2,1 km   [Mở trang đặt vé] [📅 Thêm vào lịch]`
   Trường nào nguồn không có thì ẩn. Giờ kết thúc = giờ bắt đầu + thời lượng phim (nếu biết). Footer ghi nguồn và giờ lấy.
7. Chỉ tra cứu, **không đặt vé**. Bấm [📅 Thêm vào lịch] thì chạy F9.

### F8 — Jupiter: tìm phòng
Ví dụ: "@jupiter dựa vào thời gian rảnh thứ 7 tìm phòng quanh đây" hoặc "đi Ninh Bình, ghé X, Y, Z".
1. Trích xuất: `places[] | area, checkin, checkout, guests (mặc định 1), budget_per_night?, type? (homestay|hotel|any), extras?` (bữa sáng, hủy miễn phí…).
2. Thiếu ngày mà câu có "thời gian rảnh" thì gọi `schedule.free_windows` để suy ra nhận/trả phòng. Card ghi rõ giả định: "Theo lịch trống (Saturn): T7 19/12 16:30 → CN 20/12".
3. Xác định tâm tìm kiếm:
   - Có `places[]` thì geocode từng nơi; tìm trong bán kính `room.radius_km` (10 km) của **ít nhất một** nơi.
   - Không có thì tâm là vị trí hiện tại hoặc nhà, bán kính 10 km.
4. Lấy dữ liệu từ các nguồn đã duyệt. Gộp cùng một cơ sở xuất hiện ở nhiều nguồn (tên + địa chỉ + tọa độ < 100 m), giữ giá rẻ nhất và ghi tất cả các nguồn.
5. **Sắp xếp:** giá/đêm tăng dần theo **nhóm giá** (`room.price_bucket_vnd`, mặc định 50.000đ, để điểm đánh giá có tác dụng); cùng nhóm thì đánh giá giảm dần; sau đó khoảng cách tăng dần. Khoảng cách = đường chim bay; nhiều nơi thì lấy trung bình tới các nơi. Muốn khoảng cách đường đi chính xác thì người dùng hỏi Saturn.
6. Gửi `room_table` với các cột: # · Tên · Loại · Giá/đêm · Tổng (n đêm) · ⭐ Điểm (số đánh giá) · Khoảng cách · Địa chỉ · Tiện ích (bữa sáng/hủy miễn phí nếu có) · [Link]. Hiện 10 dòng đầu, có nút "Xem thêm (n)"; bấm tiêu đề cột để sắp xếp lại.
7. Người dùng chọn một phòng: có nút [📅 Thêm vào lịch] (chạy F9, sự kiện cả khoảng thời gian lưu trú).

### F9 — Phối hợp: thêm vào lịch từ module khác
Venus/Jupiter gọi `schedule.create_event_draft` với `{category, title, start, end, location, source_link}`. Saturn đăng `event_draft` **dưới tên Saturn** trong cùng phòng, có tính thời gian đi (và về) tới rạp hoặc khách sạn. Xác nhận thì ghi lịch như F5.

### F10 — Terra: hồ sơ và cấu hình
- "@terra tôi chuyển nhà đến <địa chỉ>": geocode rồi gửi `profile_confirm` (tên địa điểm tìm được, tọa độ, link xem trên OpenStreetMap) với các nút [Xác nhận] [Nhập tọa độ thủ công] (dán `lat, lon` copy từ Google Maps). Xác nhận thì lưu và phát `profile.changed`.
- Lệnh khác: "nguồn" (xem trạng thái), "thu hồi <nguồn>", "đặt bán kính phim 3km", "token tháng này", "dọn dẹp lịch sử", "kiểm tra hệ thống".
- Terra **không tự đổi** cấu hình khi chưa có xác nhận của người dùng.

---

## 7. Quy tắc đặt tên và màu trên Google Calendar

Luật được rút ra từ lịch thật của người dùng. **Phần chung** (định dạng, nhóm, màu) ghi ở đây. **Phần riêng** (tên môn học, emoji từng môn, địa điểm học, ví dụ thật) nằm trong `docs/private/PERSONAL_CONTEXT.md` và `config/naming_rules.local.yaml`, không commit.

**Định dạng tiêu đề:** `<emoji hành động?><emoji chủ đề> <Tiêu đề>`. Emoji viết liền nhau, sau đó **một dấu cách** rồi tới tiêu đề. Ví dụ dạng: `📚🔢 Tự học: <Môn>`, `✍️📂 Làm báo cáo <Đồ án>`, `📂 Họp <Đồ án>`.

| Nhóm | colorId (tên Google) | Mẫu | Ghi chú |
|---|---|---|---|
| Lịch học trên lớp | 9 (Blueberry) | `<emoji môn> <Môn>` | Thường là sự kiện lặp; location = trường (xem file private) |
| Tự học / ôn thi | 5 (Banana) | `📚<emoji môn> Tự học: <Môn>` | Mô tả ghi chi tiết kỳ thi (ngày, kíp, phòng) |
| Đồ án | 3 (Grape) | `📂 Họp <Đồ án>`, `✍️📂 Làm báo cáo <Đồ án>` | Mô tả ghi "Phần i/n" khi chia nhỏ |
| Thể thao | 10 (Basil) | `⚽ …` | |
| Sinh hoạt cá nhân | mặc định (không đặt colorId) | `🧹 Việc nhà`, `🛒 Đi chợ`, `🍚 Nấu ăn`, `🛁 Sinh hoạt cá nhân` | |
| *Mới:* Giải trí – xem phim | 4 (Flamingo) | `🎬 Xem phim: <Tên phim>` | Location = rạp; mô tả = suất, định dạng, link |
| *Mới:* Lưu trú – du lịch | 7 (Peacock) | `🏨 <Tên chỗ ở>` hoặc `🧳🏨 …` | Location = địa chỉ; mô tả = giá, link |
| *Mới:* Xe – bảo dưỡng | 6 (Tangerine) | `🛵🔧 Bảo dưỡng xe` | |
| *Mới:* Di chuyển | 8 (Graphite) | `🛵 Di chuyển: A → B` | Màu xám để ít nổi |

**Emoji hành động:** Tự học 📚 · Làm báo cáo ✍️ · Ôn thi 📚 · Họp 📂.

**Triển khai:**
- Luật chung lưu trong `backend/modules/schedule/naming_rules.yaml` (commit). Luật riêng lưu trong `config/naming_rules.local.yaml` (gitignore), gộp đè lên luật chung. Khi khởi động, gọi Calendar API `colors.get` để kiểm tra mã màu.
- Gặp nhóm chưa có trong luật: Saturn tìm sự kiện có tiêu đề tương tự trong 90 ngày gần nhất để dùng lại emoji và màu. Không tìm thấy thì để người dùng chọn nhóm ngay trên `event_draft` (dropdown).
- Nhắc nhở: dùng `reminders.overrides = [{method: popup, minutes: schedule.reminder_minutes}]`. Mặc định 60 phút (chờ người dùng xác nhận; Calendar của họ hiện đặt mặc định 30 phút).
- Sự kiện `transparency = transparent` (đánh dấu "rảnh") **không** tính là bận.

---

## 8. Quy tắc thời gian di chuyển

- Nguồn chính: **OpenRouteService** profile `driving-car` (ORS không có profile xe máy và không có dữ liệu kẹt xe thời gian thực).
- Công thức (mọi con số nằm trong config `travel.*`):
  ```
  base   = ors_minutes × travel.city_factor            # mặc định 1.0, chỉnh dần theo thực tế
  nếu khởi hành trong giờ cao điểm (07:00–09:00, 16:30–19:30):
      buffer = 20                                      # travel.peak_buffer_min
  ngược lại:
      buffer = 5 nếu base ≤ 15 phút, ngược lại 10      # travel.buffer_short_min / buffer_long_min
  travel = làm tròn LÊN tới bội số 5 phút của (base + buffer)
  ```
  Ví dụ: 10 → 15 · 12 → 20 · 25 → 35 · 10 phút giờ cao điểm → 30 · 25 phút giờ cao điểm → 45.
- "Khởi hành" là thời điểm bắt đầu chặng di chuyển (với chặng đi tới: giờ bắt đầu sự kiện trừ thời gian đi).
- ORS lỗi hoặc hết quota thì dùng ước tính thô: `khoảng cách chim bay × 1,4 ÷ 25 km/h`, cộng dự trù như trên, card ghi "ước tính thô".
- Cache kết quả route theo cặp điểm làm tròn tới ~100 m trong 7 ngày.
- Lưu ý địa chỉ Việt Nam sau sáp nhập 2025: địa chỉ 2 cấp (phường/xã → tỉnh/thành), không còn quận. Dữ liệu OSM có thể còn tên cũ. Geocode thất bại hoặc độ chính xác thấp (chỉ ra tới tên đường) thì hỏi người dùng xác nhận hoặc dán tọa độ.

---

## 9. Dữ liệu (SQLite)

Thời gian lưu UTC (ISO 8601), hiển thị theo `Asia/Ho_Chi_Minh`. Bảng của module có tiền tố riêng; module chỉ đọc/ghi bảng của mình.

**Core**

| Bảng | Cột chính |
|---|---|
| `schema_migrations` | `module_id, version, applied_at` |
| `rooms` | `id, kind (group|dm), name, bot_module_id?, created_at, last_read_at` |
| `messages` | `id, room_id, sender_kind (user|bot|system), sender_module_id?, text, blocks_json, task_id?, archived (0/1), compressed (0/1), created_at` |
| `tasks` | `id, room_id, module_id, status (open|closed|cancelled), title, state_json, summary, created_at, closed_at, close_reason` |
| `pending_actions` | `id, task_id, module_id, kind (calendar.create…), payload_json, status (pending|confirmed|cancelled|expired), created_at, resolved_at` |
| `sources` | `id, module_id, name, base_url, purpose, status (pending|approved|denied|revoked), approved_at, health (ok|degraded|broken|unknown), last_ok_at, last_error_at, last_error_kind, last_error_msg` |
| `fetch_log` | `id, source_id, task_id?, target, status, http_status?, items, duration_ms, error_kind?, fetched_at` |
| `cache` | `key, source_id, payload_json, fetched_at, expires_at` |
| `geo_places` | `id, query_norm, display_name, lat, lon, precision (house|street|area), opening_hours?, provider, fetched_at` |
| `geo_routes` | `key, from_lat, from_lon, to_lat, to_lon, profile, minutes, km, provider, fetched_at` |
| `profile` | `key, value_json, updated_at` |
| `llm_usage` | `id, module_id, task_id?, model, purpose, input_tokens, output_tokens, latency_ms, created_at` |

**schedule (Saturn)**

| Bảng | Cột chính |
|---|---|
| `sch_event_log` | `id, gcal_event_id, calendar_id, action (created|updated|deleted|undone), title, start_at, end_at, color_id, task_id, created_at` |

**cinema (Venus)**

| Bảng | Cột chính |
|---|---|
| `cin_cinemas` | `id, chain, name, address, lat, lon, source_refs_json, updated_at` |
| `cin_movies` | `id, title, title_norm, title_en?, runtime_min?, age_rating?, source_refs_json, updated_at` |
| `cin_showtimes` | `id, movie_id, cinema_id, start_at, end_at?, format?, language?, price_vnd?, seats_left?, booking_url?, source_id, fetched_at` (cache, TTL 30 phút) |

**room (Jupiter)**

| Bảng | Cột chính |
|---|---|
| `room_searches` | `id, task_id, params_json, created_at` |
| `room_listings` | `id, search_id, name, kind, address, lat?, lon?, rating?, review_count?, price_per_night_vnd, total_vnd, nights, amenities_json, url, source_id, dedupe_key, fetched_at` (TTL 60 phút) |

**Khóa hồ sơ (profile) giai đoạn 1:** `home.address, home.lat, home.lon, home.precision`, `cinema.near_me_radius_km = 2.5`, `cinema.default_area = "Hà Nội"`, `room.radius_km = 10`, `room.default_guests = 1`, `room.budget_per_night_vnd = null`, `room.price_bucket_vnd = 50000`, `schedule.reminder_minutes = 60`, `schedule.allowed_window = "00:00-23:59"`, `travel.city_factor = 1.0`, `travel.peak_hours = ["07:00-09:00","16:30-19:30"]`, `travel.peak_buffer_min = 20`, `travel.buffer_short_min = 5`, `travel.buffer_long_min = 10`. Các khóa sở thích (rạp hay đi, hạng ghế…) để dành cho Luna.

---

## 10. Cấu hình và bí mật

- `.env`: `GEMINI_API_KEY`, `ORS_API_KEY`, `NOMINATIM_EMAIL` (email liên hệ theo chính sách Nominatim).
- `config/settings.yaml`: `llm.models.fast`, `llm.models.smart`, `llm.max_context_messages = 10`, thứ tự nguồn của từng module, TTL cache, `ui.theme`.
- `config/profile.local.yaml`: hồ sơ cá nhân ban đầu (địa chỉ nhà). Chỉ dùng để seed DB lần đầu.
- `secrets/google_client_secret.json`, `secrets/token.json`.
- `config/naming_rules.local.yaml`: luật đặt tên lịch riêng (emoji theo môn học…).
- `docs/private/PERSONAL_CONTEXT.md`: toàn bộ thông tin cá nhân mà Claude Code cần biết (địa chỉ, quy ước lịch thật, ví dụ thật).
- `.gitignore` bắt buộc có: `.env`, `.env.*` (trừ `.env.example`), `config/settings.yaml`, `config/*.local.yaml`, `docs/private/`, `secrets/`, `.orbit/`, `*.db`, `*.sqlite*`, `logs/`, `dist/`, `build/`, `node_modules/`, `frontend/dist/`, `**/tests/fixtures/sources/` (ảnh chụp HTML/JSON của trang bên thứ ba), `.venv/`, `*.log`, `client_secret*.json`, `token*.json`.

**Quy tắc repo public (bắt buộc):**
- Chỉ push: mã nguồn, file `.md` không chứa dữ liệu cá nhân, file cấu hình mẫu (`*.example.*`), manifest, `naming_rules.yaml` (luật chung), file build (`package.json`, `pyproject.toml`…), icon/logo tự thiết kế.
- `scripts/check_secrets.py` chạy trước **mọi** commit (cài làm git pre-commit hook). Script chặn khi gặp:
  1. Chuỗi giống key/token: `AIza…`, `GOCSPX-…`, `ya29.…`, `1//…` (refresh token), `ghp_…`/`github_pat_…`, khóa riêng PEM, chuỗi base64 dài trong file cấu hình.
  2. File thuộc danh sách cấm ở trên.
  3. Dữ liệu cá nhân lấy từ danh sách chặn trong `docs/private/PERSONAL_CONTEXT.md` (mục "Chuỗi cấm commit": địa chỉ nhà, email, tên đường…). Script đọc danh sách này lúc chạy, nên chính danh sách không bị lộ.
- Test, ví dụ và tài liệu chỉ dùng dữ liệu giả (địa chỉ giả, tên phim giả, email `user@example.com`).
- Lịch sử Git cũng là public: lỡ commit bí mật thì **dừng ngay**, báo người dùng, thu hồi/đổi key trước, rồi mới bàn cách xử lý lịch sử.

---

## 11. Nguồn dữ liệu (đều miễn phí; nguồn ngoài phải được duyệt một lần)

| Module | Nguồn | Cách lấy (khảo sát lại khi bắt đầu module) | Ghi chú |
|---|---|---|---|
| cinema | **Moveek** (moveek.com) — chính | Tìm endpoint JSON trong tab Network; nếu không có thì parse HTML | Tổng hợp nhiều chuỗi rạp |
| cinema | MoMo Cinema (momo.vn/cinema) — dự phòng | Như trên | Có trang theo từng rạp với địa chỉ |
| cinema | Trang chuỗi rạp: CGV, Lotte, Beta, Galaxy, BHD, Cinestar, NCC | Từng adapter, làm dần | CGV hay chống bot: chặn thì đánh dấu `blocked`, không vượt |
| room | Google Hotels (google.com/travel) — chính | Playwright, đọc kết quả hiển thị | Dễ hỏng; giới hạn tần suất |
| room | Agoda, Booking.com | Endpoint JSON công khai nếu có, nếu không thì Playwright | Có thể bị chặn |
| room | OpenStreetMap Overpass (tourism=hotel/guest_house/hostel) | API | Chỉ để bổ sung vị trí/tên, không có giá |
| core | Nominatim | API (1 request/giây, có User-Agent + email, cache) | Theo chính sách sử dụng của OSM |
| core | OpenRouteService | API key miễn phí | Có giới hạn số request mỗi ngày và mỗi phút |
| schedule | Google Calendar API | OAuth Desktop | Dữ liệu của người dùng, không cần duyệt |

**Nguyên tắc lấy dữ liệu:** tôn trọng rate limit; cache; không vượt captcha hay đăng nhập; không gửi dữ liệu cá nhân trong query string; lưu ảnh chụp trang mẫu (fixtures, **không commit**) để test parser offline. Mỗi nguồn có file khảo sát `docs/sources/<nguồn>.md` (endpoint, cấu trúc, rủi ro).

---

## 12. Lộ trình và tiêu chí nghiệm thu

> Mỗi bước chỉ được coi là xong khi: test tự động pass (pytest, ruff, vitest, e2e Playwright), app chạy được, `check_secrets` sạch, đã commit + push, `docs/PROGRESS.md` đã cập nhật, và báo cáo giai đoạn đã ghi vào `docs/reports/`.
> **"Chạy được" được kiểm chứng tự động:** ngoài cửa sổ pywebview, app có cờ `--headless` để chạy backend và phục vụ frontend build trên `127.0.0.1`. Test e2e Playwright mở giao diện đó, thao tác như người dùng và chụp ảnh màn hình vào `.orbit/screenshots/` (không commit) để tự kiểm tra bố cục.
> **Không ghi vào lịch thật khi test tự động:** test dùng Google API giả (mock). Kiểm tra trên lịch thật chỉ làm theo checklist nghiệm thu tay, hoặc trên lịch phụ "Orbit Test" nếu người dùng đồng ý tạo.

### Bước 0 — Thiết lập (một lần)
- Kiểm tra công cụ; clone repo về `D:\chatbot`.
- Quét lại toàn bộ lịch sử repo bằng gitleaks; sạch thì **đổi tên repo thành `orbit-assistant` và chuyển sang public** (người dùng đã yêu cầu), cập nhật description và topics.
- Tạo các file riêng tư (`docs/private/PERSONAL_CONTEXT.md`, `config/profile.local.yaml`, `config/naming_rules.local.yaml`, `.env` rỗng từ `.env.example`); cài pre-commit hook `check_secrets`.
- Tạo `docs/PROGRESS.md` (checklist toàn bộ lộ trình) và `docs/DECISIONS.md`.
- Gửi người dùng **danh sách việc làm song song** (lấy Gemini key, ORS key, thiết lập Google Cloud theo Phụ lục B), rồi làm tiếp mà không chờ.

### Giai đoạn 0 — Nền tảng
**0.1 Khung app**
- Backend FastAPI + SQLite + migration core.
- Manifest cho 5 bot (bot trả lời giữ chỗ).
- UI 3 cột đúng mục 5 (giao diện tối/sáng, avatar hành tinh SVG, @mention).
- Lịch sử lưu và tải lại đúng.
- Cửa sổ pywebview, single-instance; đóng gói `Orbit.exe` có icon, shortcut Start Menu/Desktop.

Nghiệm thu:
1. `./scripts/dev.ps1` mở cửa sổ Orbit (không phải trình duyệt), có hot reload.
2. Bố cục đúng mục 5; đổi sáng/tối và khởi động lại vẫn nhớ.
3. Thêm thư mục `modules/demo` (copy `_template`) thì xuất hiện phòng Demo mà không sửa code khác.
4. Ở Sảnh, gõ `@ven` thì gợi ý Venus; gửi thì Venus trả lời giữ chỗ. Ở phòng riêng không cần @.
5. Seed 300 tin rồi cuộn lên thấy tải thêm mượt; khởi động lại lịch sử vẫn còn.
6. `./scripts/build.ps1` tạo `Orbit.exe` chạy bằng double-click, có icon; mở lần hai không tạo cửa sổ thứ hai.

**0.2 Lõi dịch vụ**
- Module loader + `_template` + test "không import chéo".
- Bus và capability.
- LLM wrapper (structured output, retry, `llm_usage`).
- Mercury (luật từ khóa → Gemini).
- Block schema đầy đủ + card renderer cho mọi type ở mục 4.5, có trang dev `/#/cards` hiển thị mẫu.
- Vòng đời task và ngữ cảnh (F3).
- Source Gateway + card duyệt nguồn.
- Terra: hồ sơ, địa chỉ nhà, nguồn, báo lỗi, token.
- `geo` (Nominatim + ORS + công thức mục 8).

Nghiệm thu:
1. Module demo gọi capability của module khác qua bus. Test "không import chéo" bắt được vi phạm giả lập.
2. Có `GEMINI_API_KEY`: ở Sảnh gõ "tối nay có phim gì hay" (không @) thì Mercury chuyển cho Venus và hiện dòng định tuyến; câu mơ hồ thì hiện chip chọn bot. Thiếu key: Terra báo trong phòng riêng, app vẫn chạy.
3. Test chứng minh prompt gửi Gemini chỉ chứa task đang mở; task đóng thì thành chip tóm tắt.
4. Nguồn thử nghiệm (server giả trong test): lần đầu hiện card duyệt; Duyệt thì lấy được; Thu hồi thì bị chặn; nguồn lỗi thì Terra gửi card báo lỗi đúng loại.
5. Lần chạy đầu, địa chỉ trong `profile.local.yaml` được geocode và hiện `profile_confirm`. "@terra tôi chuyển nhà đến <địa chỉ>" chạy đúng F10.
6. Unit test công thức di chuyển đủ các ví dụ ở mục 8 (gồm giờ cao điểm 10 → 30); ORS lỗi thì dùng ước tính thô.

### Giai đoạn 1 — Saturn (cần Phụ lục B)
**1.1 OAuth + xem lịch:**
- Lần đầu mở trình duyệt để đăng nhập; token lưu vào `secrets/`; gặp `invalid_grant` thì Terra báo và mở lại luồng đăng nhập.
- "@saturn lịch hôm nay / tuần này / thứ 7" khớp với Google Calendar (kể cả ngày lễ, sự kiện "rảnh" được ghi chú).
- Panel phải "Hôm nay / Sắp tới" dùng dữ liệu thật.

**1.2 Thêm sự kiện (F5):**
- Tiêu đề, màu, nhắc nhở đúng mục 7 (luật chung + luật local); có `extendedProperties`.
- Trùng giờ thì hiện cảnh báo; Hoàn tác xoá đúng sự kiện; có `sch_event_log`.
- Test mock bao phủ: nhóm có sẵn, nhóm mới (học từ lịch cũ), nhóm không xác định (dropdown).

**1.3 Tự xếp lịch (F6):**
- "@saturn xếp lịch bảo dưỡng xe 2 tiếng ở <địa chỉ> tuần này" cho 3 phương án có thời gian đi/về tính theo mục 8 (tôn trọng giờ mở cửa nếu có); chọn một phương án thì ra bản nháp 3 sự kiện.
- Capability `schedule.free_windows` và `schedule.create_event_draft` có test hợp đồng.

### Giai đoạn 2 — Venus
1. Khảo sát nguồn, ghi `docs/sources/moveek.md` và `momo.md` (endpoint, cấu trúc, giới hạn; không chứa dữ liệu cá nhân).
2. Adapter Moveek + test parser bằng fixtures (fixtures không commit; test tự bỏ qua khi thiếu fixtures).
3. Bảng `cin_cinemas`: geocode địa chỉ công khai của rạp, cache 30 ngày.
4. Chạy F7 đầy đủ: lọc khung giờ; sắp theo giờ chiếu rồi khoảng cách; "quanh tôi" = 2,5 km; đủ thông tin dịch vụ; footer nguồn.
5. Adapter dự phòng MoMo: Moveek hỏng thì Terra báo, Venus trả kết quả từ MoMo.
6. Nút [📅 Thêm vào lịch] tạo bản nháp Saturn có thời gian di chuyển (F9).

Nghiệm thu tay: "@venus tối nay từ 20h tôi muốn xem <phim đang chiếu>, tôi đang ở <địa điểm>" trả kết quả đúng định dạng và thứ tự.

### Giai đoạn 3 — Jupiter
1. Khảo sát Google Hotels, Agoda, Booking (`docs/sources/*.md`).
2. Viết adapter cho từng nguồn (Playwright khi cần).
3. Gộp cơ sở trùng giữa các nguồn; sắp theo nhóm giá → điểm → khoảng cách; hiện cả giá/đêm và tổng.
4. Bán kính 10 km quanh vị trí, hoặc quanh từng địa điểm khi người dùng liệt kê nhiều nơi (F8).
5. Lấy ngày từ `schedule.free_windows` khi câu nói "dựa vào thời gian rảnh".
6. `room_table` có phân trang, sắp xếp lại được, có link.
7. Nút [📅 Thêm vào lịch] (F9).

Nghiệm thu tay:
- "@jupiter dựa vào thời gian rảnh thứ 7 tìm phòng quanh đây".
- "@jupiter đi Ninh Bình, ghé <A>, <B>, <C>, 2 đêm".

### Bước cuối — Bàn giao
- Build `Orbit.exe` bản cuối.
- README phần "Hướng dẫn sử dụng": mỗi bot có 3–5 câu ví dụ; nêu việc người dùng phải làm định kỳ (không có).
- Tag `v1.0.0`.
- Báo cáo tổng kết `docs/reports/final.md`, in nguyên văn để người dùng dán về hub chat.

**Giai đoạn 4+ — Mở rộng (chưa làm):** adapter Discord (nhận ảnh từ điện thoại), Sol (đọc đồng hồ điện → Google Sheets, biểu đồ cuối tháng), Mars (công-tơ-mét, gợi ý bảo dưỡng), Halley (nhắc nhở định kỳ), Luna (sở thích và tiêu chí mặc định).

---

## 13. Quy trình làm việc của Claude (chạy tự động trên Claude Desktop)

**Chế độ chạy:** Claude chạy tự động từ đầu đến cuối lộ trình mục 12, không hỏi xác nhận kế hoạch. Chỉ dừng ở các **điểm dừng 🛑** dưới đây. Việc nhỏ hoặc chưa được spec quy định thì tự quyết theo hướng gần spec nhất và ghi vào `docs/DECISIONS.md`.

**Điểm dừng 🛑 (chỉ những trường hợp này):**
1. Thiếu công cụ (Python, Node, Git, gh) hoặc `gh` chưa đăng nhập.
2. `D:\chatbot` có file lạ (không phải repo này): liệt kê và hỏi, **không xoá**.
3. Quét lịch sử repo phát hiện bí mật hoặc dữ liệu cá nhân: **không** chuyển public, báo chi tiết.
4. Cần key thật (Gemini, ORS) mà chưa có, **và** không còn việc nào làm tiếp được bằng mock.
5. Thiết lập Google Cloud (Phụ lục B) và bấm cho phép OAuth: người dùng phải tự thao tác. Claude hướng dẫn từng bước, mở sẵn đúng trang, rồi chờ file `secrets/google_client_secret.json` xuất hiện.
6. Bất kỳ thao tác không hoàn tác được ngoài phạm vi đã được duyệt: xoá file ngoài repo, force-push, viết lại lịch sử Git, xoá repo/branch chưa merge, xoá hay sửa sự kiện lịch không do Orbit tạo, tạo lịch phụ "Orbit Test".

**Đã được người dùng duyệt trước:** đổi tên repo thành `orbit-assistant` và chuyển public (sau khi quét sạch); commit và push liên tục lên `main`; tạo và sửa file trong `D:\chatbot`; cài package Python/Node trong virtualenv và thư mục dự án.

**Ở điểm dừng:** in rõ người dùng cần làm gì (từng bước, có link), ghi trạng thái vào `PROGRESS.md`, rồi làm tiếp phần việc khác không bị chặn nếu còn.

**Chạy tiếp khi bị gián đoạn** (hết lượt dùng, đóng app…): khi người dùng nhắn "Tiếp tục theo docs/PROGRESS.md", đọc `CLAUDE.md`, spec này, `PROGRESS.md`, `DECISIONS.md`, `git log -5`, kiểm tra trạng thái làm việc (`git status`, test), rồi làm tiếp mục chưa xong đầu tiên.

**`docs/PROGRESS.md`:** checklist theo mục 12 (`- [ ]` / `- [x]` / `- [~] đang làm` / `- [!] bị chặn: lý do`), cập nhật sau mỗi checkpoint, kèm commit hash.

**Mẫu báo cáo giai đoạn** (`docs/reports/phase-<x>.md`, in nguyên văn ra khi xong giai đoạn):
```
# Báo cáo <Giai đoạn>
## Kết quả: <Hoàn thành | Một phần | Bị chặn>
## Đã làm
## Nghiệm thu (✅/❌ từng tiêu chí, kèm cách đã kiểm chứng)
## Checklist nghiệm thu tay cho người dùng
## Cách chạy / build (lệnh chính xác)
## Quyết định đã tự đưa ra / thay đổi so với spec (kèm lý do)
## Vấn đề tồn đọng / rủi ro
## Người dùng cần làm
## Commit: <hash> · Repo: <url>
```

---

## Phụ lục A — Chuẩn bị trên máy

1. Cài **Python 3.12** (tick "Add to PATH"), **Node.js LTS**, **Git**, **GitHub CLI** (`gh auth login`).
2. WebView2 có sẵn trên Windows 11; nếu thiếu thì cài "Microsoft Edge WebView2 Runtime".
3. **Gemini API key:** vào Google AI Studio → "Get API key" → tạo key, rồi dán vào `.env`. Gói Google AI Plus/Pro **không** cộng thêm quota cho API key; API dùng free tier hoặc phải bật billing riêng.
4. **OpenRouteService key:** đăng ký tài khoản miễn phí tại account.heigit.org → tạo key Standard → dán vào `.env`.

## Phụ lục B — Google Cloud OAuth cho Calendar (làm trước Giai đoạn 1)

Claude sẽ hướng dẫn và mở sẵn từng trang khi tới điểm dừng 🛑 số 5. Tên các mục trong Console có thể hơi khác, nhưng thứ tự các bước là như sau:
1. console.cloud.google.com → tạo project mới tên `orbit-assistant`.
2. APIs & Services → Library → bật **Google Calendar API** (bật luôn **Google Sheets API** để dành cho sau).
3. Google Auth Platform (OAuth consent screen):
   - Branding: tên app "Orbit", email hỗ trợ, email liên hệ dev.
   - Audience: chọn **External**, thêm Gmail của bạn vào **Test users**.
   - Data access: thêm scope `.../auth/calendar` (sau này thêm `.../auth/spreadsheets`).
4. Clients → Create client → loại **Desktop app** → tải JSON về, đổi tên thành `google_client_secret.json`, đặt vào `D:\chatbot\secrets\`.
5. Lần chạy đầu, app mở trình duyệt để bạn đăng nhập và cho phép. Màn hình cảnh báo "Google hasn't verified this app" là bình thường với app cá nhân: bấm Advanced → Go to Orbit.
6. **Quan trọng:** khi app còn ở trạng thái *Testing*, refresh token hết hạn sau 7 ngày (phải đăng nhập lại mỗi tuần). Để tránh, vào Audience → **Publish app** (In production). App cá nhân không cần gửi xác minh; vẫn sẽ thấy màn hình cảnh báo ở bước 5. Nếu nút Publish bị khóa, kiểm tra lại đã điền đủ thông tin Branding chưa. App luôn xử lý lỗi `invalid_grant`: khi gặp, Terra báo và tự mở lại luồng đăng nhập.

---

## 14. Changelog
- **v0.1 (15/12/2026):** Bản đặc tả đầu tiên, tổng hợp từ buổi trao đổi ở hub chat.
- **v0.2 (15/12/2026):**
  - Đổi chủ đề tên bot sang thiên thể; app đổi tên thành Orbit.
  - Giờ cao điểm cộng 20 phút di chuyển.
  - Repo chuyển public: tách dữ liệu cá nhân sang `docs/private/` và `*.local.*`, siết `check_secrets`.
  - Chuyển sang chạy tự động một mạch trên Claude Desktop (điểm dừng 🛑, `PROGRESS.md`, `DECISIONS.md`).
  - Thêm test e2e Playwright và cờ `--headless`.
- **v0.3 (15/12/2026):** Giao diện mặc định gọn theo yêu cầu người dùng: cửa sổ 1100×700 (tối thiểu 900×600), sidebar 232px (dải icon khi < 960px), panel phải 288px — cột cố định khi ≥ 1240px, ngăn trượt khi hẹp hơn.

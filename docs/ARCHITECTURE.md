# Kiến trúc

## Sơ đồ tầng

```
                 Discord (các kênh #schedule, #cinema-booking, #room-booking, ...)
                                        │
┌───────────────────────────────────────▼───────────────────────────────────────┐
│ core/bot.py — AssistantBot                                                      │
│   • đọc config → nạp module được bật (mỗi module là 1 discord.py extension)    │
│   • module lỗi bị ghi vào failed_modules, các module khác vẫn chạy             │
│   • chỉ phục vụ OWNER_USER_ID (nếu đặt)                                         │
├───────────────────────────────────────────────────────────────────────────────┤
│ modules/  (độc lập, KHÔNG import lẫn nhau)                                      │
│   system ✅   cinema   room   schedule   profile   meter   maintenance   ...    │
├──────────────────────────────┬────────────────────────────────────────────────┤
│ bot.services (ServiceContainer)│ bot.events (EventBus)                          │
│   llm ✅ · sources · calendar │   "odometer.updated" → maintenance             │
│   sheets · preferences · ...  │   "electricity.updated" → reports ...          │
├──────────────────────────────┴────────────────────────────────────────────────┤
│ services/  adapter tới hệ thống ngoài: Gemini ✅, Google Calendar, Sheets,     │
│            nguồn phim/phòng (mỗi nguồn 1 adapter)                               │
├───────────────────────────────────────────────────────────────────────────────┤
│ core/  config · provenance ✅ · logging (che bí mật) · registry · discord_utils │
└───────────────────────────────────────────────────────────────────────────────┘
```

## Quy tắc phụ thuộc (bắt buộc)

| Từ → Tới | `core` | `services` | `modules/*` |
|---|---|---|---|
| `core` | ✅ | ❌ | ❌ |
| `services` | ✅ | ✅ | ❌ |
| `modules/X` | ✅ | ✅ | ❌ (kể cả module khác) |

- Hai module cần phối hợp → dùng **event** (`bot.events.publish/subscribe`) hoặc một **dịch vụ chung** trong `services/`.
- Module lấy dịch vụ qua tên trong `ServiceNames` (`bot.services.get(...)`), không tự khởi tạo client bên ngoài.
- Dịch vụ được lắp ráp ở một chỗ duy nhất: `src/assistant/bootstrap.py`.

## Hợp đồng module

```
src/assistant/modules/<key>/
├── __init__.py
├── module.py        # BẮT BUỘC: lớp <Ten>Module(BaseModule) + async def setup(bot)
├── handlers.py      # (tùy chọn) logic xử lý, tách khỏi Discord để dễ test
├── formatters.py    # (tùy chọn) định dạng câu trả lời
└── schemas.py       # (tùy chọn) pydantic model cho dữ liệu/structured output
tests/modules/<key>/ # test của module
```

`BaseModule` (xem `core/module_base.py`) cung cấp sẵn:

- `key`, `summary`, `version` — khai báo ở class.
- `self.settings` (`enabled`, `channel`, `options`) lấy từ `config/settings.yaml` → `modules.<key>`.
- `owns_channel(channel)`, `should_handle(message)` — lọc tin nhắn đúng kênh, đúng chủ.
- `interaction_check` — mọi slash command của module tự giới hạn cho chủ sở hữu.
- `self.log` — logger riêng của module.

## Thêm một module mới — checklist

1. Tạo `src/assistant/modules/<key>/module.py` theo mẫu `modules/system/module.py`.
2. Thêm `modules.<key>` vào `config/settings.example.yaml` (mặc định `enabled: false`) và bật trong `config/settings.yaml` của anh.
3. Nếu cần dịch vụ mới: viết interface + adapter trong `services/`, đăng ký trong `bootstrap.py`, thêm tên vào `ServiceNames`.
4. Nếu cần khóa API mới: thêm tên biến (để trống) vào `.env.example` và trường vào `Secrets`.
5. Viết test (adapter ngoài phải test offline bằng fake/fixture).
6. `pytest`, `ruff check .`, `python scripts/check_secrets.py` đều xanh.
7. Không sửa module khác. Nếu buộc phải đổi `core`/`services` dùng chung → ghi rõ trong báo cáo task.

## Nguồn dữ liệu bên ngoài

- Mỗi câu trả lời có dữ liệu phải kèm `format_provenance([...])` — hàm này từ chối danh sách rỗng.
- Câu trả lời từ kiến thức sẵn có của Gemini vẫn ghi nguồn: "Kiến thức sẵn có của mô hình … (không truy cập web)".
- Từ T02–T04: mọi request ra ngoài phải qua `HttpFetcher` + `SourceGate`; nguồn chưa được duyệt → hỏi anh trước.

## Bí mật & cấu hình

| Loại | Ở đâu | Lên GitHub? |
|---|---|---|
| Token, API key, OAuth client/token | `.env`, `*.json` cục bộ | ❌ Không bao giờ |
| Cấu hình cá nhân (khu vực, kênh…) | `config/settings.yaml` | ❌ |
| Mẫu cấu hình | `.env.example`, `config/settings.example.yaml` (để trống giá trị) | ✅ |
| Dữ liệu chạy (SQLite, log) | `data/`, `logs/` | ❌ |

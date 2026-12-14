# Orbit 🪐

Trợ lý cá nhân đa bot chạy local trên Windows. Giao diện giống một server Discord hoặc một nhóm Messenger. Mỗi đầu việc do một bot riêng mang tên hành tinh đảm nhận, gọi bằng `@tên`. Bộ não ngôn ngữ là Gemini API.

| Bot | Việc |
|---|---|
| **Saturn** | Xem lịch ngày/tuần từ Google Calendar, thêm sự kiện từ tin nhắn, cảnh báo trùng giờ, tự xếp lịch có tính thời gian di chuyển |
| **Venus** | Tra suất chiếu phim theo khung giờ và vị trí |
| **Jupiter** | Tìm homestay/khách sạn theo giá, đánh giá, khoảng cách |
| **Terra** | Việc nội bộ: hồ sơ, cấu hình, duyệt nguồn dữ liệu, báo nguồn hỏng |
| **Mercury** | Tự chuyển tin nhắn không có @ tới đúng bot |

**Trạng thái:** đang xây dựng. Xem tiến độ ở [`docs/PROGRESS.md`](docs/PROGRESS.md).

## Nguyên tắc
- Mỗi tính năng là một module độc lập dạng plugin. Thêm module mới không động tới module cũ.
- Dữ liệu từ bên ngoài phải được người dùng duyệt nguồn, và luôn ghi rõ nguồn cùng thời điểm lấy.
- Không tự ý ghi lịch: mọi sự kiện đều qua bản nháp để người dùng xác nhận.
- Repo public: không chứa bất kỳ key, token hay dữ liệu cá nhân nào.

## Cài đặt (Windows 10/11)
Cần: Python 3.12, Node.js LTS, Git. WebView2 có sẵn trên Windows 11.

```powershell
git clone https://github.com/trieutienthanh284/orbit-assistant.git
cd orbit-assistant
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e "backend[dev]"
cd frontend; npm install; cd ..
copy .env.example .env          # rồi điền GEMINI_API_KEY, ORS_API_KEY, NOMINATIM_EMAIL
.venv\Scripts\python scripts\check_secrets.py --install-hook
```

## Chạy
| Việc | Lệnh |
|---|---|
| Dev (cửa sổ Orbit + hot reload) | `./scripts/dev.ps1` |
| Headless (backend + giao diện build ở `127.0.0.1`) | `cd frontend; npm run build; cd ..; .venv\Scripts\python -m orbit --headless --port 8765` |
| Test backend | `cd backend; ..\.venv\Scripts\python -m pytest -q; ..\.venv\Scripts\ruff check .` |
| Test giao diện | `cd frontend; npm test; npm run e2e` |
| Build `Orbit.exe` | `./scripts/build.ps1` → `dist\Orbit\Orbit.exe` |
| Shortcut Start Menu + Desktop | `./scripts/create_shortcut.ps1` |

**Ghim lên taskbar:** Windows không cho script tự ghim. Sau khi chạy `create_shortcut.ps1`, mở Orbit, chuột phải icon Orbit trên taskbar → **Pin to taskbar** (hoặc chuột phải `Orbit` trong Start Menu → *More* → *Pin to taskbar*).

Orbit chỉ chạy một phiên: mở lần hai sẽ đưa cửa sổ đang có lên trước. Đóng cửa sổ là app tắt hẳn.
Dữ liệu (database, log) nằm ở `.orbit\` khi chạy từ mã nguồn, và `%LOCALAPPDATA%\Orbit\` với bản `Orbit.exe`.

## Thêm một bot mới
Copy `backend/modules/_template` thành `backend/modules/<tên>` rồi khởi động lại: bot `<Tên>` (gọi bằng `@<tên>`) và phòng riêng của nó tự xuất hiện. Sửa `manifest.yaml` để đặt tên, màu, vai trò; viết logic trong `bot.py`. Không cần sửa module khác.

## Tài liệu
- [`docs/PROJECT_SPEC.md`](docs/PROJECT_SPEC.md): đặc tả đầy đủ (kiến trúc, giao diện, luồng, dữ liệu, lộ trình).
- [`CLAUDE.md`](CLAUDE.md): quy tắc cho Claude Code khi phát triển.

> Lịch sử Git trước thời điểm này thuộc phiên bản bot Discord cũ, đã ngừng phát triển.

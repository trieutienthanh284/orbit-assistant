# Orbit 🪐

Trợ lý cá nhân đa bot chạy local trên Windows. Giao diện giống một server Discord hoặc một nhóm Messenger. Mỗi đầu việc do một bot riêng mang tên hành tinh đảm nhận, gọi bằng `@tên`. Bộ não ngôn ngữ là Gemini API.

| Bot | Việc |
|---|---|
| **Saturn** | Xem lịch ngày/tuần từ Google Calendar, thêm sự kiện từ tin nhắn, cảnh báo trùng giờ, tự xếp lịch có tính thời gian di chuyển |
| **Venus** | Tra suất chiếu phim theo khung giờ và vị trí |
| **Jupiter** | Tìm homestay/khách sạn theo giá, đánh giá, khoảng cách |
| **Terra** | Việc nội bộ: hồ sơ, cấu hình, duyệt nguồn dữ liệu, báo nguồn hỏng |
| **Mercury** | Tự chuyển tin nhắn không có @ tới đúng bot |

**Trạng thái:** đang xây dựng. Xem tiến độ ở [`docs/PROGRESS.md`](docs/PROGRESS.md) (sẽ có khi bắt đầu).

## Nguyên tắc
- Mỗi tính năng là một module độc lập dạng plugin. Thêm module mới không động tới module cũ.
- Dữ liệu từ bên ngoài phải được người dùng duyệt nguồn, và luôn ghi rõ nguồn cùng thời điểm lấy.
- Không tự ý ghi lịch: mọi sự kiện đều qua bản nháp để người dùng xác nhận.
- Repo public: không chứa bất kỳ key, token hay dữ liệu cá nhân nào.

## Tài liệu
- [`docs/PROJECT_SPEC.md`](docs/PROJECT_SPEC.md): đặc tả đầy đủ (kiến trúc, giao diện, luồng, dữ liệu, lộ trình).
- [`CLAUDE.md`](CLAUDE.md): quy tắc cho Claude Code khi phát triển.

> Lịch sử Git trước thời điểm này thuộc phiên bản bot Discord cũ, đã ngừng phát triển.

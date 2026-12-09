# Trợ lý cá nhân trên Discord (Gemini API)

Chatbot Discord giúp tra cứu suất chiếu phim, phòng nghỉ, quản lý lịch Google Calendar, ghi chép
chỉ số sinh hoạt và nhắc nhở định kỳ. Mỗi tính năng là một module độc lập — thêm mới không ảnh
hưởng tính năng cũ.

| Kênh | Module | Trạng thái |
|---|---|---|
| (mọi kênh) | `system` — `/ping`, `/modules`, `/ask` | ✅ |
| `#cinema-booking` | `cinema` — suất chiếu theo phim, giờ, khu vực | ⏳ T06–T08 |
| `#room-booking` | `room` — phòng theo khu vực, ngày, ngân sách | ⏳ T09–T11 |
| `#schedule` | `schedule` — xem lịch, tự điền lịch, xếp lịch | ⏳ T12–T15 |

## Bắt đầu nhanh

```bash
pip install -e ".[dev]"
cp .env.example .env     # điền DISCORD_TOKEN, GEMINI_API_KEY, ...
python -m assistant
```

Chi tiết từng bước: [docs/SETUP.md](docs/SETUP.md).

## Tài liệu

- [docs/TASKS.md](docs/TASKS.md) — bảng task, tiến độ, thứ tự thực hiện
- [docs/ROADMAP.md](docs/ROADMAP.md) — yêu cầu, giai đoạn, giả định, rủi ro
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — kiến trúc module, quy tắc phụ thuộc, thêm module mới
- [docs/WORKFLOW.md](docs/WORKFLOW.md) — chat tổng ↔ khung chat Code (mỗi khung một task), mẫu prompt & báo cáo
- [CLAUDE.md](CLAUDE.md) — quy tắc cho Claude Code

## Bảo mật

Không commit bí mật. Token/khóa nằm trong `.env` (đã gitignore). Mỗi commit được quét bằng
`scripts/check_secrets.py` (pre-commit + CI).

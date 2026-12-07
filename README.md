# Trợ lý cá nhân trên Discord (Gemini API)

Chatbot Discord giúp tra cứu suất chiếu phim, phòng nghỉ, quản lý lịch Google Calendar, ghi chép
chỉ số sinh hoạt và nhắc nhở định kỳ. Mỗi tính năng là một module độc lập — thêm mới không ảnh
hưởng tính năng cũ.

| Kênh | Module | Trạng thái |
|---|---|---|
| (mọi kênh) | `system` — `/ping`, `/modules`, `/ask` | ✅ |
| `#cinema-booking` | `cinema` — suất chiếu theo phim, giờ, khu vực | ⏳ S03–S04 |
| `#room-booking` | `room` — phòng theo khu vực, ngày, ngân sách | ⏳ S05 |
| `#schedule` | `schedule` — xem lịch, tự điền lịch, xếp lịch | ⏳ S06–S08 |

## Bắt đầu nhanh

```bash
pip install -e ".[dev]"
cp .env.example .env     # điền DISCORD_TOKEN, GEMINI_API_KEY, ...
python -m assistant
```

Chi tiết từng bước: [docs/SETUP.md](docs/SETUP.md).

## Tài liệu

- [docs/ROADMAP.md](docs/ROADMAP.md) — yêu cầu, lộ trình theo phiên, lịch sử phiên
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — kiến trúc module, quy tắc phụ thuộc, thêm module mới
- [docs/WORKFLOW.md](docs/WORKFLOW.md) — quy trình làm việc theo phiên, mẫu prompt & báo cáo
- [CLAUDE.md](CLAUDE.md) — quy tắc cho Claude Code

## Bảo mật

Không commit bí mật. Token/khóa nằm trong `.env` (đã gitignore). Mỗi commit được quét bằng
`scripts/check_secrets.py` (pre-commit + CI).

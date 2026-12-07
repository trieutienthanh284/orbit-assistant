# Thiết lập để chạy bot (làm một lần, trước Phiên 02)

## 1. Lấy mã về máy & cài đặt

```bash
git clone https://github.com/trieutienthanh284/discord-personal-assistant.git
cd discord-personal-assistant
python -m venv .venv
# Windows: .venv\Scripts\activate    ·    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install            # tự quét bí mật + lint mỗi lần commit
cp .env.example .env          # Windows: copy .env.example .env
```

## 2. Tạo bot Discord

1. Vào https://discord.com/developers/applications → **New Application** (đặt tên, ví dụ "Trợ lý").
2. Tab **Bot** → **Reset Token** → copy vào `DISCORD_TOKEN` trong `.env`. Không gửi token này cho ai, kể cả dán vào chat.
3. Cùng tab **Bot** → bật **Message Content Intent** (bắt buộc để bot đọc tin nhắn trong kênh).
4. Tab **OAuth2 → URL Generator**: chọn scope `bot` + `applications.commands`; quyền: *View Channels, Send Messages, Embed Links, Attach Files, Read Message History, Add Reactions, Use Application Commands*. Mở URL sinh ra để mời bot vào server của anh.
5. Trong server, tạo 3 kênh text: `schedule`, `cinema-booking`, `room-booking`.
6. Discord → User Settings → Advanced → bật **Developer Mode**. Chuột phải vào server → *Copy Server ID* → `DISCORD_GUILD_ID`; chuột phải vào tên anh → *Copy User ID* → `OWNER_USER_ID`.

## 3. Lấy Gemini API key

Vào https://aistudio.google.com → **Get API key** → điền vào `GEMINI_API_KEY`.

## 4. Chạy thử

```bash
python -m assistant
```

Trong Discord thử: `/ping`, `/modules`, `/ask câu hỏi bất kỳ`. Nếu chưa thấy slash command: kiểm tra đã đặt `DISCORD_GUILD_ID` chưa (không đặt thì Discord có thể mất vài phút để đồng bộ).

## 5. Tùy chỉnh (không bắt buộc)

`cp config/settings.example.yaml config/settings.yaml` rồi sửa múi giờ, model Gemini, bật/tắt module, tên kênh. File này không lên GitHub.

## Sẽ bổ sung ở các phiên sau

- S05: `SERPAPI_API_KEY` (nếu chọn SerpApi cho tra cứu phòng)
- S06: Google Cloud OAuth cho Google Calendar
- S11: Google Sheets

# T03 — Giao diện duyệt nguồn trên Discord + lệnh `/sources`

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| Hạ tầng tra cứu | T02 | — | Chỉ PyPI | M |

## Mục tiêu
Khi bot cần truy cập nguồn chưa duyệt, anh nhận **một tin nhắn có nút bấm** ngay trong kênh đang hỏi, bấm là xong.

## Làm
1. `services/sources/discord_prompter.py`: `DiscordApprovalPrompter(bot)` cài `ApprovalPrompter`.
   - Gửi vào kênh `ctx.channel_id` một tin nhắn: mục đích (`ctx.purpose`), danh sách nguồn (tên, URL, mô tả,
     link điều khoản nếu có).
   - `discord.ui.View` với nút **✅ Duyệt lần này · ♾️ Luôn duyệt · ⛔ Từ chối · 🚫 Luôn từ chối** (áp cho tất cả
     nguồn trong tin nhắn). Chỉ chủ sở hữu (`bot.is_allowed_user`) bấm được; người khác nhận thông báo ẩn.
   - Hết hạn (mặc định 120 giây, cấu hình được) → `TIMEOUT`. Sau khi có kết quả: sửa tin nhắn ghi kết quả, tắt nút.
2. Gắn prompter vào gate: hàm `attach_bot(services, bot)` trong `bootstrap.py`, gọi từ `__main__` sau khi tạo bot.
3. Module `system` thêm nhóm lệnh `/sources`:
   - `/sources list` — mọi nguồn đã đăng ký + trạng thái (luôn duyệt / luôn từ chối / hỏi mỗi lần).
   - `/sources revoke <key>` — xóa quyết định lâu dài.
   - `/sources test <key>` — chạy gate cho nguồn đó (để thử luồng duyệt thật).
   Có autocomplete cho `key`.
4. Đăng ký một nguồn demo `demo-example` (`https://example.com`, kind `web_general`) **chỉ khi** cấu hình
   `sources.demo: true` (mặc định false) — dùng để thử luồng duyệt.

## Không làm
Tải HTTP thật (T04).

## Tiêu chí hoàn thành
- [ ] Logic View test offline bằng interaction giả: đúng quyết định cho từng nút, người lạ bị từ chối, timeout.
- [ ] `/sources` list/revoke/test có test cho phần xử lý (tách khỏi Discord trong `handlers`).
- [ ] pytest, ruff, check_secrets xanh.
- [ ] Báo cáo có mục "Thử thật": bật `sources.demo`, chạy bot, gõ `/sources test demo-example`.

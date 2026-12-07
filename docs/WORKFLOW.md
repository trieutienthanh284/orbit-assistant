# Quy trình làm việc theo phiên

## Ba "nơi làm việc"

| Nơi | Là gì | Dùng để |
|---|---|---|
| **Chat tổng (Hub)** | Một chat cố định trong Claude Project của dự án | Lên ý tưởng, chốt kiến trúc, sửa lộ trình, nhận báo cáo phiên, sinh prompt phiên kế tiếp |
| **Phiên code** | Một phiên Claude Code mới trong VS Code, mở tại thư mục repo | Viết/sửa code, chạy test, chạy bot thật với `.env`, debug lỗi thực tế, commit & push |
| **Chat nghiên cứu** (khi cần) | Một chat mới trong cùng Project | Khảo sát dịch vụ/nguồn dữ liệu, đọc tài liệu API, so sánh phương án — khi chưa cần chạy code |

### Khi nào dùng Chat, khi nào dùng Code

| Tình huống | Dùng |
|---|---|
| "Nên làm tính năng X thế nào?", đổi thứ tự ưu tiên, thêm ý tưởng mới | Chat tổng |
| Báo cáo cuối phiên, cần prompt cho phiên sau | Chat tổng |
| So sánh nguồn dữ liệu, giá dịch vụ, đọc điều khoản API | Chat nghiên cứu |
| Bất cứ việc gì đụng tới file trong repo, cần chạy lệnh, cần `.env` | Claude Code |
| Bot báo lỗi khi chạy thật | Claude Code (dán log vào phiên đang làm) |
| Lỗi nhỏ, câu hỏi khái niệm không cần chạy code | Chat tổng hoặc phiên đang làm |

Vì sao code không làm trong chat: chat không có `.env` của anh, không chạy được bot thật và không thấy trạng thái repo trên máy anh. Claude Code có đủ ba thứ đó.

## Vòng đời một phiên

```
Chat tổng ──(1) prompt phiên NN──▶ Claude Code (phiên mới, nhánh session/NN-slug)
                                        │ (2) đọc CLAUDE.md, ROADMAP, báo cáo phiên trước
                                        │ (3) xác nhận phạm vi → làm → test → commit dần
                                        │ (4) CHỈ kết thúc khi anh nói "kết thúc phiên"
                                        │ (5) viết docs/sessions/SESSION-NN.md, cập nhật ROADMAP,
                                        │     check_secrets + test, merge vào main, push
Chat tổng ◀──(6) khối "BÁO CÁO PHIÊN NN"─┘
   │ (7) kiểm tra, ghi lịch sử, điều chỉnh lộ trình
   └──▶ (1) prompt phiên NN+1
```

Quy tắc:
- Mỗi phiên = một phiên Claude Code mới (context sạch), làm trên nhánh `session/NN-<slug>`.
- Phiên **chỉ kết thúc khi anh nói** "kết thúc phiên" (hoặc tương tự). Claude không tự cắt/đóng phiên.
- Việc phát sinh ngoài phạm vi → ghi vào mục "Đề xuất" của báo cáo, không tự làm.
- Chat tổng chỉ quyết bước tiếp theo khi đã có đủ báo cáo + kết quả của phiên trước.

## Mẫu prompt mở phiên (chat tổng sinh ra, anh dán vào Claude Code)

```text
# PHIÊN NN — <Tên phiên>
Repo: trieutienthanh284/discord-personal-assistant · Tạo nhánh session/NN-<slug> từ main.
Đọc trước: CLAUDE.md, docs/ROADMAP.md (mục SNN), docs/ARCHITECTURE.md, docs/sessions/SESSION-<NN-1>.md

Mục tiêu: ...
Làm:
- ...
Không làm (ngoài phạm vi):
- ...
Tiêu chí hoàn thành:
- [ ] ...
Lưu ý riêng: ...

Bắt đầu bằng việc tóm tắt lại phạm vi + kế hoạch ngắn để tôi xác nhận.
Chỉ kết thúc khi tôi nói "kết thúc phiên" — khi đó làm đúng mục "Kết thúc phiên" trong CLAUDE.md.
```

## Mẫu báo cáo cuối phiên (Claude Code in ra, anh dán về chat tổng)

```text
=== BÁO CÁO PHIÊN NN — <Tên phiên> ===
Ngày: dd/mm/yyyy · Nhánh: session/NN-<slug> · Commit cuối trên main: <hash>

1. Mục tiêu phiên: ...
2. Đã hoàn thành:
   - ...
3. Chưa xong / hoãn (lý do):
   - ...
4. Quyết định kỹ thuật (kèm lý do):
   - ...
5. Thay đổi phần dùng chung (core/services/config) và ảnh hưởng tới module khác:
   - ... (hoặc "Không có")
6. Kiểm thử: pytest <x passed>, ruff OK, check_secrets OK; thử thật trên Discord: ...
7. Cấu hình & bí mật mới: biến .env mới (chỉ tên): ... · file mới bị gitignore: ...
8. Vấn đề tồn đọng / rủi ro:
   - ...
9. Việc anh cần làm (khóa API, thiết lập...):
   - ...
10. Đề xuất cho phiên tiếp theo:
   - ...
Quy tắc đã tuân thủ: [x] không commit bí mật [x] test xanh [x] không import chéo module
                     [x] cập nhật ROADMAP + báo cáo phiên [x] chỉ kết thúc khi được yêu cầu
=== HẾT BÁO CÁO ===
```

## Tổ chức trên Claude

- Tạo một **Claude Project** cho dự án (ví dụ "Trợ lý Discord"); đặt chat tổng và mọi chat nghiên cứu vào đó.
- Claude Code (VS Code) làm việc trực tiếp trên repo nên không cần nằm trong Project; báo cáo phiên là cầu nối.
- Tài liệu gốc luôn là các file trong repo (`docs/`). Nếu đưa tài liệu vào Project knowledge, nhớ cập nhật lại sau mỗi phiên để không bị cũ.

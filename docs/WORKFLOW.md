# Quy trình làm việc: Chat tổng ↔ các khung chat Code (mỗi khung một task)

## Mô hình "trụ sở – phòng ban"

| Vai | Là gì | Làm gì |
|---|---|---|
| **Chat tổng** (trụ sở) | Một chat cố định trong Claude Project "assistant-agent" | Nhận báo cáo task, kiểm tra, quyết định task kế tiếp, sinh prompt; bàn ý tưởng & thay đổi lộ trình |
| **Khung chat Code** (phòng ban) | Một phiên mới ở mục Code (claude.ai/code) cho **mỗi task** | Đọc card task trong repo, tự làm tới khi xong, tự test, tự push lên GitHub, kết thúc bằng khối báo cáo |
| **GitHub repo** (kho hồ sơ) | `trieutienthanh284/discord-personal-assistant` | Lưu code + card task (`docs/tasks/`) + báo cáo (`docs/tasks/reports/`) + bảng tiến độ (`docs/TASKS.md`) |

Anh chỉ cần: dán prompt vào khung chat Code mới → đợi → đọc khối báo cáo cuối → dán báo cáo vào chat tổng → nhận prompt task kế.

## Thiết lập một lần cho mục Code

1. Mở claude.ai/code, kết nối GitHub.
2. Cài **Claude GitHub App** cho repo `discord-personal-assistant` (repo private bắt buộc phải có app mới clone/push được).
3. Môi trường: dùng môi trường mặc định (mạng giới hạn, vẫn cài được thư viện Python). Riêng các task khảo sát
   (T06, T09, T16) có thể cần mở thêm tên miền — báo cáo task sẽ nói rõ nếu cần.
4. **Không** cần đưa token Discord/Gemini vào môi trường cloud: mọi task được thiết kế để test offline.
   Bot chạy thật ở máy anh (docs/SETUP.md) hoặc nơi chạy 24/7 (T16).

## Vòng đời một task

```
Chat tổng ──prompt "Thực hiện task TXX"──▶ Khung chat Code mới (repo discord-personal-assistant)
                                             │ đọc CLAUDE.md + card TXX + báo cáo task phụ thuộc
                                             │ tự làm → test → quét bí mật
                                             │ ghi docs/tasks/reports/TXX.md, cập nhật docs/TASKS.md
                                             │ merge vào main, push GitHub
Chat tổng ◀──── khối "BÁO CÁO TASK TXX" ─────┘ (tin nhắn cuối của khung chat Code)
   │ kiểm tra → (cần duyệt? hỏi anh) → prompt task kế tiếp
```

Task chỉ dừng giữa chừng khi bị chặn thật (thiếu khóa, cần anh duyệt nguồn, thiếu quyền mạng). Khi đó nó vẫn
push phần làm được và báo đúng thứ còn thiếu.

## Mẫu prompt cho khung chat Code (chat tổng sinh ra)

```text
Thực hiện TASK <ID> trong repo trieutienthanh284/discord-personal-assistant.
Làm theo mục "Chế độ task" và "Kết thúc task" trong CLAUDE.md; card: docs/tasks/<ID>-*.md.
Tự làm đến khi đạt tiêu chí hoàn thành, không hỏi xác nhận kế hoạch; chỉ dừng khi bị chặn thật.
Tin nhắn cuối cùng phải là khối "BÁO CÁO TASK <ID>".

Điều chỉnh từ chat tổng: <không có | danh sách điều chỉnh, nguồn đã duyệt, quyết định của anh>
```

## Chat tổng xử lý báo cáo như thế nào

1. Đối chiếu báo cáo với card: đủ tiêu chí? test/quét bí mật xanh? có làm ngoài phạm vi? đổi phần dùng chung?
2. Trạng thái:
   - ✅ → chọn task kế theo `docs/TASKS.md` (thứ tự đề xuất, phụ thuộc đã xong).
   - ⚠️ → quyết định: task bù (cùng ID, kèm điều chỉnh) hay đi tiếp và ghi nợ.
   - ⛔ → nói anh cần làm gì (khóa, quyền mạng...), sau đó chạy lại cùng task.
   - ⏸️ (spike T06/T09, chọn nơi chạy T16) → trình bày đề xuất ngắn gọn, chờ anh duyệt, ghi quyết định vào
     "Điều chỉnh từ chat tổng" của prompt task kế.
3. Sinh prompt theo mẫu trên. Mỗi lần chỉ một prompt (trừ khi anh muốn chạy song song các task độc lập).
4. Giai đoạn 2: trước khi bắt đầu T17+, chat tổng viết card chi tiết (có thể giao cho một task "viết card").

## Nơi lưu hồ sơ

| Hồ sơ | Ở đâu |
|---|---|
| Báo cáo rút gọn | Tin nhắn cuối của khung chat Code (anh dán về chat tổng) |
| Báo cáo đầy đủ | `docs/tasks/reports/<ID>.md` trên GitHub |
| Tiến độ tổng | `docs/TASKS.md` trên GitHub |
| Quyết định chọn nguồn | `docs/decisions/ADR-*.md` |
| Sổ tay chat tổng | Tài liệu `HUB.md` trong Claude Project "assistant-agent" |

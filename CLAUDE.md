# CLAUDE.md — Quy tắc cho Claude Code trong repo này

## Dự án
Trợ lý cá nhân trên Discord dùng Gemini API: tra cứu suất chiếu (#cinema-booking), phòng nghỉ
(#room-booking), quản lý lịch Google Calendar (#schedule); sau này ghi chỉ số vào Google Sheets,
nhắc nhở định kỳ. Python ≥ 3.11, discord.py 2.7, google-genai.

Tài liệu: `docs/TASKS.md` (bảng task — nguồn sự thật về tiến độ) · `docs/tasks/<ID>-*.md` (card từng task) ·
`docs/ARCHITECTURE.md` · `docs/ROADMAP.md` · `docs/WORKFLOW.md`.

## Ngôn ngữ
- Trao đổi với người dùng bằng **tiếng Việt**.
- Tên biến/hàm/lớp bằng tiếng Anh; docstring/comment và chuỗi hiển thị cho người dùng bằng tiếng Việt.

## Lệnh thường dùng
```bash
pip install -e ".[dev]"          # cài đặt
python -m assistant              # chạy bot (cần .env)
pytest -q                        # test
ruff check . && ruff format .    # lint + format
python scripts/check_secrets.py  # quét bí mật — BẮT BUỘC trước mỗi commit/push
```

## Chế độ task (mỗi khung chat Code = đúng một task)
Prompt sẽ nêu một ID task (ví dụ `T02`). Khi đó:
1. Đọc card `docs/tasks/<ID>-*.md`, dòng của task trong `docs/TASKS.md`, `docs/ARCHITECTURE.md`, và báo cáo
   của các task phụ thuộc trong `docs/tasks/reports/`.
2. Kiểm tra các task phụ thuộc đã ✅ (hoặc ⚠️ mà phần mình cần đã xong) trên `main`. Chưa → dừng, báo ⛔.
3. **Tự làm đến khi đạt mọi tiêu chí hoàn thành của card.** Không hỏi xác nhận kế hoạch. Chi tiết nhỏ tự quyết và
   ghi vào mục "Giả định" của báo cáo. Mục "Điều chỉnh từ chat tổng" trong prompt được ưu tiên hơn card.
4. **Chỉ làm đúng phạm vi card.** Việc phát sinh ngoài phạm vi → ghi vào "Đề xuất", không tự làm.
5. **Chỉ dừng khi bị chặn thật**: thiếu khóa/quyền/tên miền mạng, cần người dùng duyệt nguồn, hoặc yêu cầu mâu thuẫn
   làm đổi kết quả. Khi đó: không đoán, không thay bằng dữ liệu giả; làm xong mọi phần làm được; kết thúc task với
   trạng thái ⛔/⚠️/⏸️ và ghi **chính xác** thứ còn thiếu trong "Cần anh làm".
6. Nếu phiên đã có sẵn nhánh làm việc do hệ thống tạo, dùng nhánh đó; nếu không, tạo `task/<ID>-<slug>` từ `main`.

## Kết thúc task (tự động, không chờ lệnh)
1. `pytest -q`, `ruff check .`, `ruff format --check .`, `python scripts/check_secrets.py` — tất cả xanh.
2. Viết `docs/tasks/reports/<ID>.md` theo mẫu báo cáo dưới (bản đầy đủ: thêm mục "Chi tiết" — file chính đã đổi,
   quyết định kỹ thuật, vấn đề tồn đọng).
3. Cập nhật **chỉ dòng của task mình** trong `docs/TASKS.md`: trạng thái + ngày + link báo cáo.
   Card sai/thiếu so với thực tế → sửa card và ghi lại trong báo cáo.
4. Git: commit (thông điệp `<ID>: <tóm tắt>`), `git fetch origin main` rồi hợp nhất `main` mới nhất vào nhánh task,
   chạy lại bước 1, rồi `merge --no-ff` vào `main` và push `main` + nhánh task.
   - Task ⛔ hoặc code chưa ổn định: **không** merge vào `main`; chỉ push nhánh task.
   - Push lên `main` bị từ chối: push nhánh, mở pull request nếu được, ghi link và trạng thái "chờ merge".
5. **Tin nhắn cuối cùng** của khung chat là khối báo cáo rút gọn dưới đây — không viết gì sau nó.

```text
=== BÁO CÁO TASK <ID> — <Tên task> ===
Trạng thái: ✅ Hoàn thành | ⚠️ Hoàn thành một phần | ⛔ Bị chặn | ⏸️ Chờ anh duyệt/chọn
Ngày: dd/mm/yyyy · Commit trên main: <hash hoặc "chưa merge"> · Nhánh: <tên> · PR: <link hoặc không>
Kết quả:
- ... (tối đa 5 dòng)
Tiêu chí hoàn thành: [x] ... / [ ] ... (đủ mọi mục trong card)
Kiểm thử: pytest <N> passed · ruff OK · check_secrets OK
Thay đổi phần dùng chung: ... | Không
Giả định đã tự quyết: ... | Không
Cần anh làm: ... | Không
Thử thật (tùy chọn): ... | Không áp dụng
Đề xuất task kế tiếp: <ID> — <lý do; điều chỉnh card nếu cần>
Báo cáo đầy đủ: docs/tasks/reports/<ID>.md
=== HẾT BÁO CÁO ===
```

## Kiến trúc — luật cứng
1. Mỗi tính năng là một thư mục `src/assistant/modules/<key>/` có `module.py` (lớp con `BaseModule`
   + `async def setup(bot)`). Mẫu: `modules/system/module.py`.
2. **Module không import module khác.** Phối hợp qua `bot.events` (EventBus) hoặc dịch vụ trong
   `src/assistant/services/` lấy bằng `bot.services`. `core` không import `services`/`modules`.
3. Dịch vụ mới: interface + adapter trong `services/`, đăng ký ở `bootstrap.py`, tên trong `ServiceNames`.
4. Module mới phải có mục trong `config/settings.example.yaml` (mặc định `enabled: false` cho tới khi xong).
5. Mọi câu trả lời có dữ liệu phải kèm `format_provenance(...)` (tên nguồn + thời điểm lấy).
6. Mọi truy cập nguồn ngoài của bot phải qua cổng duyệt nguồn (`SourceGate`, từ T02) và bộ tải `HttpFetcher` (từ T04).
7. Code gọi hệ thống ngoài (web, Google, Gemini) phải test offline bằng fake/fixture — test không được gọi mạng thật.
8. Chỉ sửa phần dùng chung (`core/`, `services/` của task khác, `bootstrap.py`) khi card cho phép; nếu sửa, ghi rõ
   trong báo cáo.

## Nguồn dữ liệu mới
Không đưa nguồn dữ liệu mới (website, API, dịch vụ trả phí) vào code khi chưa được duyệt. Task khảo sát (spike) chỉ
đề xuất trong ADR và kết thúc ⏸️; nguồn chỉ được code khi prompt ghi rõ "nguồn đã duyệt". Không scrape trang cần đăng
nhập; tôn trọng robots.txt; giới hạn tần suất.

## Bí mật — tuyệt đối
- Chỉ commit: mã nguồn, test, fixture, tài liệu `.md`, file cấu hình **mẫu** (`.env.example`,
  `config/*.example.yaml`, `pyproject.toml`, `.gitignore`, CI).
- KHÔNG BAO GIỜ commit: `.env*` (trừ `.env.example`), `config/settings.yaml`, `*.json` chứa
  credential/token, `*.pem`/`*.key`, `data/`, `logs/`.
- Không in, log hay dán giá trị bí mật vào chat/báo cáo — chỉ nêu **tên** biến.
- Thêm khóa mới: tên biến (để trống) vào `.env.example` + trường trong `Secrets` (`core/config.py`).
- Trước mỗi commit: `python scripts/check_secrets.py` phải xanh. Không dùng `git add -A` mù quáng — xem `git status` trước.

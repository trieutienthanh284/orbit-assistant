# CLAUDE.md — Quy tắc cho Claude Code trong repo này

## Dự án
Trợ lý cá nhân trên Discord dùng Gemini API: tra cứu suất chiếu (#cinema-booking), phòng nghỉ
(#room-booking), quản lý lịch Google Calendar (#schedule); sau này ghi chỉ số vào Google Sheets,
nhắc nhở định kỳ. Python ≥ 3.11, discord.py 2.7, google-genai.

Đọc khi bắt đầu mỗi phiên: `docs/ROADMAP.md` → `docs/ARCHITECTURE.md` → báo cáo mới nhất trong
`docs/sessions/`. Quy trình phiên: `docs/WORKFLOW.md`.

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

## Kiến trúc — luật cứng
1. Mỗi tính năng là một thư mục `src/assistant/modules/<key>/` có `module.py` (lớp con `BaseModule`
   + `async def setup(bot)`). Mẫu: `modules/system/module.py`.
2. **Module không import module khác.** Phối hợp qua `bot.events` (EventBus) hoặc dịch vụ trong
   `src/assistant/services/` lấy bằng `bot.services`. `core` không import `services`/`modules`.
3. Dịch vụ mới: interface + adapter trong `services/`, đăng ký ở `bootstrap.py`, tên trong `ServiceNames`.
4. Module mới phải có mục trong `config/settings.example.yaml` (mặc định `enabled: false`).
5. Mọi câu trả lời có dữ liệu phải kèm `format_provenance(...)` (tên nguồn + thời điểm lấy).
6. Mọi truy cập nguồn ngoài của bot phải qua cổng duyệt nguồn (`SourceGate`, có từ Phiên 02).
7. Code gọi hệ thống ngoài (web, Google, Gemini) phải test offline bằng fake/fixture — test không
   được gọi mạng thật.
8. Chỉ sửa phần dùng chung (`core/`, `services/`, `bootstrap.py`) khi phiên yêu cầu; nếu sửa, ghi rõ
   trong báo cáo phiên.

## Nguồn dữ liệu mới
Trước khi thêm nguồn dữ liệu mới (website, API, dịch vụ trả phí) vào code: **đề xuất cho người dùng
(tên, URL, lý do, chi phí, điều khoản) và chờ duyệt.** Không scrape trang cần đăng nhập; tôn trọng
robots.txt; giới hạn tần suất.

## Bí mật — tuyệt đối
- Chỉ commit: mã nguồn, test, tài liệu `.md`, file cấu hình **mẫu** (`.env.example`,
  `config/*.example.yaml`, `pyproject.toml`, `.gitignore`, CI).
- KHÔNG BAO GIỜ commit: `.env*` (trừ `.env.example`), `config/settings.yaml`, `*.json` chứa
  credential/token, `*.pem`/`*.key`, `data/`, `logs/`.
- Không in, log hay dán giá trị bí mật vào chat/báo cáo — chỉ nêu **tên** biến.
- Thêm khóa mới: tên biến (để trống) vào `.env.example` + trường trong `Secrets` (`core/config.py`).
- Trước mỗi commit: `python scripts/check_secrets.py` phải xanh. Không dùng `git add -A` mù quáng —
  xem `git status` trước.

## Git
- Mỗi phiên làm trên nhánh `session/NN-<slug>` tạo từ `main`; commit nhỏ, thông điệp rõ ràng.
- Cuối phiên (sau khi test + quét bí mật xanh): merge `--no-ff` vào `main`, push cả hai nhánh.

## Kết thúc phiên
Phiên **chỉ kết thúc khi người dùng nói "kết thúc phiên"** (hoặc tương tự). Không tự kết thúc.
Khi kết thúc:
1. `pytest -q`, `ruff check .`, `python scripts/check_secrets.py` — tất cả xanh.
2. Viết `docs/sessions/SESSION-NN.md` theo mẫu báo cáo trong `docs/WORKFLOW.md`.
3. Cập nhật `docs/ROADMAP.md`: trạng thái phiên, mục "Lịch sử phiên", điều chỉnh nếu có.
4. Commit, merge vào `main`, push.
5. In khối `=== BÁO CÁO PHIÊN NN ... === HẾT BÁO CÁO ===` để người dùng dán về chat tổng.

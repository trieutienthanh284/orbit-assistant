# T02 — Lưu trữ SQLite + danh bạ nguồn + logic cổng duyệt nguồn

| Phòng ban | Phụ thuộc | Cổng | Mạng cần | Cỡ |
|---|---|---|---|---|
| Hạ tầng tra cứu | T01 | — | Chỉ PyPI | M |

## Mục tiêu
Có nơi lưu trạng thái bền vững và hiện thực nguyên tắc **"mọi nguồn ngoài phải được duyệt trước khi truy cập"**
ở mức logic (chưa có giao diện Discord — đó là T03).

## Làm
1. **Vòng đời dịch vụ** (sửa `core/services.py`, `core/bot.py` — được phép trong task này):
   `ServiceContainer.start_all()` / `close_all()` gọi `async start()` / `async close()` của dịch vụ nào có;
   bot gọi `start_all()` đầu `setup_hook`, `close_all()` trong `close()`. Lỗi một dịch vụ không chặn dịch vụ khác (log lại).
2. **Cấu hình**: thêm `storage.path` (mặc định `data/assistant.db`) vào `AppConfig` + `settings.example.yaml`.
3. **`services/storage/`**: `Database` (aiosqlite) — `start()` tạo thư mục + mở kết nối + chạy migration;
   `execute`, `fetchone`, `fetchall`, `close`. Migration là danh sách SQL đánh số, lưu `schema_version`.
   Module/dịch vụ khác thêm migration bằng cách đăng ký (`register_migration(name, sql)`), không sửa file của nhau.
4. **`services/sources/`**:
   - `SourceKind` (enum: `cinema_showtimes`, `hotel_rooms`, `calendar`, `web_general`).
   - `SourceSpec`: `ref: SourceRef` (từ `core/provenance`), `kind`, `description`, `domains: tuple[str, ...]`
     (tên miền được phép gọi), `terms_url: str | None`, `requires_secret: str | None` (tên biến môi trường).
   - `SourceRegistry`: `register`, `get`, `all`, `by_kind`.
   - `ApprovalDecision`: `ALLOW_ONCE`, `ALLOW_ALWAYS`, `DENY`, `DENY_ALWAYS`, `TIMEOUT`.
   - `ApprovalStore` (bảng `source_approvals`): lưu/đọc/thu hồi quyết định *lâu dài* (`ALLOW_ALWAYS`, `DENY_ALWAYS`).
   - `ApprovalContext`: `channel_id`, `requested_by` (user id), `purpose` (câu tiếng Việt: lấy gì, để làm gì).
   - `ApprovalPrompter` (Protocol): `async ask(specs: Sequence[SourceSpec], ctx) -> dict[str, ApprovalDecision]`
     — hỏi **một lần cho nhiều nguồn**. Mặc định `DenyAllPrompter` (an toàn khi chưa có UI).
   - `SourceGate`: `async allowed(keys, ctx) -> list[str]` (trả các key được phép; chỉ hỏi những nguồn chưa có
     quyết định lâu dài; lưu quyết định lâu dài) và `async ensure_allowed(key, ctx)` (ném `SourceDenied`).
     `set_prompter(prompter)` để T03 gắn UI Discord.
5. Đăng ký trong `bootstrap.py` + `ServiceNames`: `STORAGE`, `SOURCE_REGISTRY`, `SOURCE_GATE`.

## Hợp đồng phải giữ (task sau dựa vào)
`SourceSpec`, `SourceRegistry`, `SourceGate.allowed/ensure_allowed/set_prompter`, `ApprovalPrompter.ask`,
`ApprovalContext`, `Database.register_migration`, tên dịch vụ trong `ServiceNames`.

## Không làm
Giao diện nút bấm Discord, lệnh `/sources` (T03); tải HTTP (T04); nguồn thật nào.

## Tiêu chí hoàn thành
- [ ] Test offline: migration chạy 1 lần & idempotent; store lưu/đọc/thu hồi; gate không hỏi lại nguồn đã
      "luôn duyệt", chặn nguồn "luôn từ chối", hỏi gộp nhiều nguồn một lần, `TIMEOUT` = không cho phép lần này.
- [ ] Bot vẫn khởi động được với cấu hình mẫu (test `load_enabled_modules` + `start_all/close_all`).
- [ ] `data/` không bị commit; pytest, ruff, check_secrets xanh.

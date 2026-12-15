-- Saturn (schedule): nhật ký ghi lịch, bản nháp, cài đặt nhỏ.
CREATE TABLE IF NOT EXISTS sch_event_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    gcal_event_id TEXT NOT NULL,
    calendar_id TEXT NOT NULL,
    action TEXT NOT NULL,            -- created | updated | deleted | undone
    title TEXT,
    start_at TEXT,
    end_at TEXT,
    color_id TEXT,
    task_id TEXT,
    batch_id TEXT,                   -- các sự kiện ghi cùng một lần xác nhận (F6: 3 sự kiện)
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_sch_event_log_batch ON sch_event_log (batch_id);

CREATE TABLE IF NOT EXISTS sch_drafts (
    id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL,
    task_id TEXT,
    kind TEXT NOT NULL,              -- event | plan | slots | conflict
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sch_kv (
    key TEXT PRIMARY KEY,
    value_json TEXT
);

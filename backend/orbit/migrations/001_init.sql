-- Migration core 001: bảng dùng chung (spec mục 9). Thời gian lưu UTC ISO 8601.
CREATE TABLE IF NOT EXISTS rooms (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('group', 'dm')),
    name TEXT NOT NULL,
    bot_module_id TEXT,
    position INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    last_read_at TEXT
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id TEXT NOT NULL REFERENCES rooms(id),
    sender_kind TEXT NOT NULL CHECK (sender_kind IN ('user', 'bot', 'system')),
    sender_module_id TEXT,
    text TEXT NOT NULL DEFAULT '',
    blocks_json TEXT NOT NULL DEFAULT '[]',
    task_id TEXT,
    client_msg_id TEXT,
    archived INTEGER NOT NULL DEFAULT 0,
    compressed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_messages_room_id ON messages(room_id, id);
CREATE INDEX IF NOT EXISTS ix_messages_task ON messages(task_id);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL,
    module_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'closed', 'cancelled')),
    title TEXT,
    state_json TEXT NOT NULL DEFAULT '{}',
    summary TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    closed_at TEXT,
    close_reason TEXT
);
CREATE INDEX IF NOT EXISTS ix_tasks_room_module ON tasks(room_id, module_id, status);

CREATE TABLE IF NOT EXISTS pending_actions (
    id TEXT PRIMARY KEY,
    task_id TEXT,
    module_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL CHECK (status IN ('pending', 'confirmed', 'cancelled', 'expired')),
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    module_id TEXT NOT NULL,
    name TEXT NOT NULL,
    base_url TEXT NOT NULL,
    purpose TEXT,
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'denied', 'revoked')),
    approved_at TEXT,
    health TEXT NOT NULL DEFAULT 'unknown' CHECK (health IN ('ok', 'degraded', 'broken', 'unknown')),
    last_ok_at TEXT,
    last_error_at TEXT,
    last_error_kind TEXT,
    last_error_msg TEXT
);

CREATE TABLE IF NOT EXISTS fetch_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    task_id TEXT,
    target TEXT,
    status TEXT NOT NULL,
    http_status INTEGER,
    items INTEGER,
    duration_ms INTEGER,
    error_kind TEXT,
    fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cache (
    key TEXT PRIMARY KEY,
    source_id TEXT,
    payload_json TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS geo_places (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query_norm TEXT NOT NULL UNIQUE,
    display_name TEXT,
    lat REAL,
    lon REAL,
    precision TEXT,
    opening_hours TEXT,
    provider TEXT,
    fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS geo_routes (
    key TEXT PRIMARY KEY,
    from_lat REAL, from_lon REAL, to_lat REAL, to_lon REAL,
    profile TEXT,
    minutes REAL,
    km REAL,
    provider TEXT,
    fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profile (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS llm_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module_id TEXT,
    task_id TEXT,
    model TEXT,
    purpose TEXT,
    input_tokens INTEGER,
    output_tokens INTEGER,
    latency_ms INTEGER,
    created_at TEXT NOT NULL
);

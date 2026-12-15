-- Venus (cinema): rạp, phim, suất chiếu (cache), kết quả tra cứu (để nút trên card tham chiếu).
CREATE TABLE IF NOT EXISTS cin_cinemas (
    id TEXT PRIMARY KEY,               -- "<source>:<id nguồn>"
    chain TEXT,
    name TEXT NOT NULL,
    slug TEXT,
    address TEXT,
    lat REAL,
    lon REAL,
    area TEXT,
    source_refs_json TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cin_movies (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    title_norm TEXT NOT NULL,
    title_en TEXT,
    runtime_min INTEGER,
    age_rating TEXT,
    source_refs_json TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cin_showtimes (
    id TEXT PRIMARY KEY,
    movie_id TEXT NOT NULL,
    cinema_id TEXT NOT NULL,
    start_at TEXT NOT NULL,
    end_at TEXT,
    format TEXT,
    language TEXT,
    price_vnd INTEGER,
    seats_left INTEGER,
    booking_url TEXT,
    source_id TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_cin_showtimes_start ON cin_showtimes (start_at);
CREATE TABLE IF NOT EXISTS cin_queries (
    id TEXT PRIMARY KEY,
    room_id TEXT NOT NULL,
    items_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

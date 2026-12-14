"""Hồ sơ người dùng (bảng `profile`, spec mục 9). Module đọc qua `profile.get`; chỉ Terra ghi (`profile.set`)."""

from __future__ import annotations

import json
from typing import Any

from orbit.core.storage import Database, utcnow

PROFILE_DEFAULTS: dict[str, Any] = {
    "home.address": None,
    "home.lat": None,
    "home.lon": None,
    "home.precision": None,
    "cinema.near_me_radius_km": 2.5,
    "cinema.default_area": "Hà Nội",
    "room.radius_km": 10,
    "room.default_guests": 1,
    "room.budget_per_night_vnd": None,
    "room.price_bucket_vnd": 50000,
    "schedule.reminder_minutes": 60,
    "schedule.allowed_window": "00:00-23:59",
    "travel.city_factor": 1.0,
    "travel.peak_hours": ["07:00-09:00", "16:30-19:30"],
    "travel.peak_buffer_min": 20,
    "travel.buffer_short_min": 5,
    "travel.buffer_long_min": 10,
}

PROFILE_LABELS = {
    "home.address": "Địa chỉ nhà",
    "home.lat": "Vĩ độ",
    "home.lon": "Kinh độ",
    "home.precision": "Độ chính xác",
    "cinema.near_me_radius_km": "Bán kính tìm rạp (km)",
    "cinema.default_area": "Khu vực xem phim mặc định",
    "room.radius_km": "Bán kính tìm phòng (km)",
    "room.default_guests": "Số khách mặc định",
    "room.budget_per_night_vnd": "Ngân sách mỗi đêm (VND)",
    "schedule.reminder_minutes": "Nhắc trước (phút)",
}

INTERNAL_PREFIXES = ("ui.", "terra.")  # không phải hồ sơ người dùng


def flatten(data: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in data.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        else:
            out[key] = v
    return out


class ProfileStore:
    def __init__(self, db: Database):
        self.db = db

    async def seed(self, seed: dict[str, Any]) -> None:
        """Ghi giá trị mặc định + profile.local.yaml (chỉ khi khóa chưa có)."""
        values = {**PROFILE_DEFAULTS, **{k: v for k, v in flatten(seed).items() if v is not None}}
        for key, val in values.items():
            await self.db.execute(
                "INSERT OR IGNORE INTO profile (key, value_json, updated_at) VALUES (:k, :v, :t)",
                {"k": key, "v": json.dumps(val, ensure_ascii=False), "t": utcnow()},
            )

    async def get(self, keys: list[str] | None = None) -> dict[str, Any]:
        rows = await self.db.fetch_all("SELECT key, value_json FROM profile")
        data = {
            r["key"]: json.loads(r["value_json"]) for r in rows if not r["key"].startswith(INTERNAL_PREFIXES)
        }
        if keys is None:
            return data
        return {k: data.get(k, PROFILE_DEFAULTS.get(k)) for k in keys}

    async def get_one(self, key: str, default: Any = None) -> Any:
        row = await self.db.fetch_one("SELECT value_json FROM profile WHERE key = :k", {"k": key})
        return json.loads(row["value_json"]) if row else default

    async def set(self, values: dict[str, Any]) -> None:
        for key, val in values.items():
            await self.db.execute(
                "INSERT INTO profile (key, value_json, updated_at) VALUES (:k, :v, :t)"
                " ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at",
                {"k": key, "v": json.dumps(val, ensure_ascii=False), "t": utcnow()},
            )


class ProfileReader:
    """Bản chỉ đọc cấp cho module (spec 4.2: `profile` chỉ đọc; ghi qua Terra)."""

    def __init__(self, store: ProfileStore):
        self._store = store

    async def get(self, keys: list[str] | None = None) -> dict[str, Any]:
        return await self._store.get(keys)

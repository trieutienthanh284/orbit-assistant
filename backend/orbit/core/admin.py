"""Dịch vụ quản trị — chỉ cấp cho module `system` (Terra): ghi hồ sơ, thống kê token, dọn dẹp DB."""

from __future__ import annotations

import base64
import zlib
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from orbit.config import Settings
from orbit.core.bus import Bus
from orbit.core.profile import ProfileStore
from orbit.core.storage import Database

LOCAL_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
COMPRESS_AFTER_DAYS = 90


def compress_text(s: str) -> str:
    return base64.b64encode(zlib.compress(s.encode("utf-8"), 9)).decode("ascii")


def decompress_text(s: str) -> str:
    return zlib.decompress(base64.b64decode(s)).decode("utf-8")


class SystemAdmin:
    def __init__(
        self,
        db: Database,
        bus: Bus,
        profile: ProfileStore,
        settings: Settings,
        llm: Any,
        gateway: Any,
        geo: Any,
        google: Any = None,
    ):
        self.google = google
        self.gateway = gateway  # SourceGateway đầy đủ: Terra duyệt / thu hồi nguồn
        self.geo = geo
        self.db = db
        self.bus = bus
        self.profile_store = profile
        self.settings = settings
        self.llm = llm

    # ---- cấu hình ----
    def secret_status(self) -> dict[str, bool]:
        return {
            k: bool(self.settings.secret(k)) for k in ("GEMINI_API_KEY", "ORS_API_KEY", "NOMINATIM_EMAIL")
        }

    def calendar_status(self) -> dict[str, Any]:
        if self.google is not None:
            return self.google.status()
        sec = self.settings.paths.secrets_dir
        return {
            "client_secret": (sec / "google_client_secret.json").exists(),
            "token": (sec / "token.json").exists(),
            "connected": False,
            "error": None,
        }

    async def google_login(self) -> bool:
        """Mở trình duyệt đăng nhập Google (OAuth Desktop). Chỉ Terra gọi."""
        if self.google is None:
            return False
        return bool(await self.google.login())

    def models(self) -> dict[str, str]:
        return dict(getattr(self.llm, "models", {}) or {})

    # ---- hồ sơ ----
    async def set_profile(self, values: dict[str, Any], *, by: str = "system") -> None:
        await self.profile_store.set(values)
        await self.bus.publish("profile.changed", {"keys": sorted(values), "by": by})

    async def get_internal(self, key: str, default: Any = None) -> Any:
        return await self.profile_store.get_one(key, default)

    async def set_internal(self, key: str, value: Any) -> None:
        await self.profile_store.set({key: value})

    # ---- token ----
    async def usage_month(self, now: datetime | None = None) -> dict[str, Any]:
        now_local = (now or datetime.now(UTC)).astimezone(LOCAL_TZ)
        start_local = now_local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        start = start_local.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
        rows = await self.db.fetch_all(
            "SELECT module_id, model, COUNT(*) AS calls, COALESCE(SUM(input_tokens),0) AS input_tokens,"
            " COALESCE(SUM(output_tokens),0) AS output_tokens FROM llm_usage WHERE created_at >= :s"
            " GROUP BY module_id, model ORDER BY module_id, model",
            {"s": start},
        )
        total_in = sum(r["input_tokens"] for r in rows)
        total_out = sum(r["output_tokens"] for r in rows)
        return {
            "month": start_local.strftime("%m/%Y"),
            "rows": rows,
            "calls": sum(r["calls"] for r in rows),
            "input_tokens": total_in,
            "output_tokens": total_out,
        }

    # ---- dọn dẹp ----
    async def cleanup(self, older_than_days: int = COMPRESS_AFTER_DAYS) -> dict[str, int]:
        cutoff = (
            (datetime.now(UTC) - timedelta(days=older_than_days))
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
        rows = await self.db.fetch_all(
            "SELECT id, blocks_json FROM messages WHERE archived = 1 AND compressed = 0 AND created_at < :c",
            {"c": cutoff},
        )
        for r in rows:
            await self.db.execute(
                "UPDATE messages SET blocks_json = :b, compressed = 1 WHERE id = :id",
                {"b": compress_text(r["blocks_json"] or "[]"), "id": r["id"]},
            )
        expired = await self.db.fetch_one(
            "SELECT COUNT(*) AS n FROM cache WHERE expires_at < :now", {"now": cutoff_now()}
        )
        await self.db.execute("DELETE FROM cache WHERE expires_at < :now", {"now": cutoff_now()})
        await self.db.vacuum()
        return {"compressed": len(rows), "cache_removed": expired["n"] if expired else 0}


def cutoff_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")

"""geo: geocode (Nominatim) + thời gian di chuyển (OpenRouteService) theo spec mục 8.

Mọi request đi qua Source Gateway. ORS lỗi/hết quota → ước tính thô (chim bay × 1,4 ÷ 25 km/h).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from orbit.core.sources import SourceError, SourceGateway
from orbit.core.storage import Database, utcnow
from orbit.core.text import fold

LOCAL_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

NOMINATIM = ("nominatim", "Nominatim (OpenStreetMap)", "https://nominatim.openstreetmap.org")
ORS = ("ors", "OpenRouteService", "https://api.openrouteservice.org")

TRAVEL_DEFAULTS: dict[str, Any] = {
    "city_factor": 1.0,
    "peak_hours": ["07:00-09:00", "16:30-19:30"],
    "peak_buffer_min": 20,
    "buffer_short_min": 5,
    "buffer_long_min": 10,
    "short_threshold_min": 15,
    "rough_speed_kmh": 25.0,
    "rough_detour_factor": 1.4,
}
ROUTE_CACHE_DAYS = 7
PLACE_CACHE_DAYS = 30


# ---- công thức (thuần, dễ test) ----
def _parse_hhmm(s: str) -> time:
    h, m = s.strip().split(":")
    return time(int(h), int(m))


def is_peak(depart_local: datetime, peak_hours: list[str]) -> bool:
    t = depart_local.time()
    for rng in peak_hours:
        start, end = (_parse_hhmm(x) for x in rng.split("-"))
        if start <= t < end:
            return True
    return False


def travel_minutes(
    base_minutes: float, depart_local: datetime | None, cfg: dict[str, Any] | None = None
) -> int:
    """Spec mục 8: base × city_factor + dự trù (cao điểm 20; ≤15 phút → 5; còn lại 10), làm tròn LÊN bội 5."""
    c = {**TRAVEL_DEFAULTS, **(cfg or {})}
    base = base_minutes * float(c["city_factor"])
    if depart_local is not None and is_peak(depart_local, c["peak_hours"]):
        buffer = c["peak_buffer_min"]
    else:
        buffer = c["buffer_short_min"] if base <= c["short_threshold_min"] else c["buffer_long_min"]
    total = base + buffer
    return int(math.ceil(total / 5 - 1e-9) * 5)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def rough_minutes(km_straight: float, cfg: dict[str, Any] | None = None) -> float:
    c = {**TRAVEL_DEFAULTS, **(cfg or {})}
    return km_straight * float(c["rough_detour_factor"]) / float(c["rough_speed_kmh"]) * 60


def nominatim_precision(item: dict[str, Any]) -> str:
    """house = có số nhà; street = chỉ ra tới tên đường; area = phường/xã/tỉnh hoặc POI không rõ."""
    addr = item.get("address") or {}
    if addr.get("house_number"):
        return "house"
    kind = (item.get("addresstype") or item.get("type") or "").lower()
    cls = (item.get("class") or item.get("category") or "").lower()
    if cls == "highway" or kind in ("road", "street", "residential"):
        return "street"
    if cls in ("amenity", "building", "shop", "tourism", "leisure", "office") or kind in (
        "building",
        "house",
    ):
        return "house"
    return "area"


@dataclass
class Place:
    query: str
    display_name: str
    lat: float
    lon: float
    precision: str
    provider: str = "nominatim"
    opening_hours: str | None = None  # thẻ OSM opening_hours (nếu có)

    @property
    def osm_url(self) -> str:
        return f"https://www.openstreetmap.org/?mlat={self.lat:.6f}&mlon={self.lon:.6f}#map=18/{self.lat:.6f}/{self.lon:.6f}"

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "osm_url": self.osm_url}


@dataclass
class Route:
    minutes: int  # đã cộng dự trù, làm tròn bội 5
    base_minutes: float  # ORS (hoặc ước tính thô) trước dự trù
    km: float
    provider: str  # ors | rough
    rough: bool
    peak: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _round_coord(x: float) -> float:
    return round(x, 3)  # ~100 m


class Geo:
    def __init__(
        self,
        db: Database,
        gateway: SourceGateway,
        *,
        ors_key: str | None,
        travel_cfg: dict[str, Any] | None = None,
    ):
        self.db = db
        self.gw = gateway
        self.ors_key = ors_key
        self.travel_cfg = {**TRAVEL_DEFAULTS, **(travel_cfg or {})}

    async def register_sources(self) -> None:
        # Hạ tầng lõi do người dùng cấu hình (spec mục 11 "core") → tự duyệt, vẫn đi qua gateway (rate limit, log).
        await self.gw.register(
            *NOMINATIM[:1], "core", NOMINATIM[1], NOMINATIM[2], "Đổi địa chỉ thành tọa độ", auto_approve=True
        )
        await self.gw.register(
            *ORS[:1], "core", ORS[1], ORS[2], "Tính thời gian di chuyển", auto_approve=True
        )

    async def geocode(self, query: str, *, limit: int = 3) -> list[Place]:
        qn = fold(query)
        cutoff = (
            (datetime.now(UTC) - timedelta(days=PLACE_CACHE_DAYS))
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
        row = await self.db.fetch_one(
            "SELECT * FROM geo_places WHERE query_norm = :q AND fetched_at > :c", {"q": qn, "c": cutoff}
        )
        if row and row["lat"] is not None:
            return [
                Place(
                    query,
                    row["display_name"],
                    row["lat"],
                    row["lon"],
                    row["precision"],
                    row["provider"],
                    row["opening_hours"],
                )
            ]
        res = await self.gw.fetch(
            "nominatim",
            "/search",
            params={
                "q": query,
                "format": "jsonv2",
                "addressdetails": 1,
                "extratags": 1,
                "limit": limit,
                "countrycodes": "vn",
                "accept-language": "vi",
            },
            ttl_seconds=PLACE_CACHE_DAYS * 86400,
        )
        items = res.data if isinstance(res.data, list) else []
        places = [
            Place(
                query,
                it.get("display_name", ""),
                float(it["lat"]),
                float(it["lon"]),
                nominatim_precision(it),
                opening_hours=(it.get("extratags") or {}).get("opening_hours"),
            )
            for it in items
            if "lat" in it and "lon" in it
        ]
        if places:
            p = places[0]
            await self.db.execute(
                "INSERT INTO geo_places (query_norm, display_name, lat, lon, precision, opening_hours, provider,"
                " fetched_at) VALUES (:q, :d, :la, :lo, :p, :oh, :pr, :t) ON CONFLICT(query_norm) DO UPDATE SET"
                " display_name = excluded.display_name, lat = excluded.lat, lon = excluded.lon,"
                " precision = excluded.precision, opening_hours = excluded.opening_hours,"
                " fetched_at = excluded.fetched_at",
                {
                    "q": qn,
                    "d": p.display_name,
                    "la": p.lat,
                    "lo": p.lon,
                    "p": p.precision,
                    "oh": p.opening_hours,
                    "pr": p.provider,
                    "t": utcnow(),
                },
            )
        return places

    async def route(
        self, origin: tuple[float, float], dest: tuple[float, float], depart_at: datetime | None = None
    ) -> Route:
        """origin/dest = (lat, lon). depart_at: thời điểm bắt đầu chặng (aware hoặc giờ VN)."""
        depart_local = None
        if depart_at is not None:
            depart_local = (
                depart_at.astimezone(LOCAL_TZ) if depart_at.tzinfo else depart_at.replace(tzinfo=LOCAL_TZ)
            )
        peak = depart_local is not None and is_peak(depart_local, self.travel_cfg["peak_hours"])
        base, km, provider = await self._base_route(origin, dest)
        rough = provider == "rough"
        return Route(
            travel_minutes(base, depart_local, self.travel_cfg),
            round(base, 1),
            round(km, 2),
            provider,
            rough,
            peak,
        )

    async def _base_route(
        self, origin: tuple[float, float], dest: tuple[float, float]
    ) -> tuple[float, float, str]:
        o = (_round_coord(origin[0]), _round_coord(origin[1]))
        d = (_round_coord(dest[0]), _round_coord(dest[1]))
        key = f"driving-car:{o[0]},{o[1]}->{d[0]},{d[1]}"
        cutoff = (
            (datetime.now(UTC) - timedelta(days=ROUTE_CACHE_DAYS))
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
        row = await self.db.fetch_one(
            "SELECT * FROM geo_routes WHERE key = :k AND fetched_at > :c", {"k": key, "c": cutoff}
        )
        if row:
            return float(row["minutes"]), float(row["km"]), row["provider"]
        if self.ors_key:
            try:
                res = await self.gw.fetch(
                    "ors",
                    "/v2/directions/driving-car",
                    method="POST",
                    json_body={"coordinates": [[origin[1], origin[0]], [dest[1], dest[0]]]},
                    headers={"Authorization": self.ors_key, "Accept": "application/json"},
                )
                summary = res.data["routes"][0]["summary"]
                minutes, km = float(summary["duration"]) / 60, float(summary["distance"]) / 1000
                await self.db.execute(
                    "INSERT OR REPLACE INTO geo_routes (key, from_lat, from_lon, to_lat, to_lon, profile, minutes, km,"
                    " provider, fetched_at) VALUES (:k, :a, :b, :c, :d, 'driving-car', :m, :km, 'ors', :t)",
                    {
                        "k": key,
                        "a": o[0],
                        "b": o[1],
                        "c": d[0],
                        "d": d[1],
                        "m": minutes,
                        "km": km,
                        "t": utcnow(),
                    },
                )
                return minutes, km, "ors"
            except (SourceError, KeyError, IndexError, TypeError, ValueError):
                pass  # → ước tính thô
        km_straight = haversine_km(origin[0], origin[1], dest[0], dest[1])
        return (
            rough_minutes(km_straight, self.travel_cfg),
            km_straight * self.travel_cfg["rough_detour_factor"],
            "rough",
        )


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)

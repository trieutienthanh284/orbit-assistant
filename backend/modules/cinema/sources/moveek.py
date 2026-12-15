"""Adapter Moveek (docs/sources/moveek.md). Chỉ dùng đường dẫn robots.txt cho phép và truy cập được bằng
User-Agent thật của Orbit: trang khu vực, trang rạp, API giá. Parse theo thuộc tính `data-*` (không theo class CSS).
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import asdict, dataclass
from typing import Any

from orbit.core.sources import LayoutChanged

SOURCE_ID = "moveek"
NAME = "Moveek"
BASE = "https://moveek.com"
REGION_PATHS = {
    "ha noi": "ha-noi",
    "ho chi minh": "ho-chi-minh",
    "da nang": "da-nang",
    "hai phong": "hai-phong",
}
TAG_RE = re.compile(r"<(a|details|section|div)\b([^>]*)>", re.I)
ATTR_RE = re.compile(r'([\w:-]+)="([^"]*)"')
RUNTIME_RE = re.compile(r"(\d{2,3})\s*phút")


def _attrs(s: str) -> dict[str, str]:
    return {k: html.unescape(v) for k, v in ATTR_RE.findall(s)}


def _text(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


@dataclass
class Cinema:
    source_ref: str  # id rạp trên Moveek
    slug: str
    name: str
    chain: str | None
    lat: float | None
    lon: float | None
    address: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Showtime:
    reference: str
    movie: str
    movie_slug: str | None
    runtime_min: int | None
    age_rating: str | None
    start: str  # ISO có offset +07:00
    format_code: str | None
    format_label: str | None
    sell: str | None
    past: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_region_page(text: str) -> list[dict[str, Any]]:
    """Trang `/rap-khu-vuc/<khu-vuc>/` → danh sách rạp (kèm tọa độ do Moveek cung cấp)."""
    out: list[dict[str, Any]] = []
    for m in re.finditer(r"<a\b([^>]*\bdata-cinema-row=\"[^\"]+\"[^>]*)>", text):
        a = _attrs(m.group(1))
        if not a.get("data-cinema-slug"):
            continue
        out.append(
            Cinema(
                source_ref=a["data-cinema-row"],
                slug=a["data-cinema-slug"],
                name=a.get("data-cinema-name") or a["data-cinema-slug"],
                chain=a.get("data-cineplex"),
                lat=float(a["data-lat"]) if a.get("data-lat") else None,
                lon=float(a["data-lng"]) if a.get("data-lng") else None,
            ).to_dict()
        )
    if not out:
        raise LayoutChanged("trang khu vực không còn a[data-cinema-row]")
    return out


def _jsonld_theater(text: str) -> dict[str, Any] | None:
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        for node in data.get("@graph", [data]) if isinstance(data, dict) else []:
            if isinstance(node, dict) and node.get("@type") == "MovieTheater":
                return node
    return None


def parse_cinema_page(text: str) -> dict[str, Any]:
    """Trang `/rap/<slug>?date=…` → {address, lat, lon, showtimes: [...]}."""
    theater = _jsonld_theater(text) or {}
    addr = (theater.get("address") or {}).get("streetAddress")
    geo = theater.get("geo") or {}
    shows: list[dict[str, Any]] = []
    blocks = re.split(r"(?=<details\b[^>]*\bdata-movie-row=)", text)
    for blk in blocks[1:]:
        end = blk.find("</details>")
        blk = blk if end < 0 else blk[:end]
        mt = re.search(r'<a\b[^>]*href="/phim/([^/"]+)/?"[^>]*>(.*?)</a>', blk, re.S)
        if not mt:
            continue
        title = _text(mt.group(2))
        rt = RUNTIME_RE.search(_text(blk[mt.end() : mt.end() + 600]))
        age = re.search(r">\s*(P|K|T13|T16|T18|C13|C16|C18)\s*<", blk)
        labels: dict[str, str] = {}
        for fm in re.finditer(r'<div\b[^>]*data-format="([^"]+)"[^>]*>\s*<p\b[^>]*>(.*?)</p>', blk, re.S):
            labels[fm.group(1)] = _text(fm.group(2))
        for am in re.finditer(r"<a\b([^>]*\bdata-starts-at=\"[^\"]+\"[^>]*)>", blk):
            a = _attrs(am.group(1))
            code = a.get("data-format")
            shows.append(
                Showtime(
                    reference=a.get("data-reference", ""),
                    movie=title,
                    movie_slug=mt.group(1),
                    runtime_min=int(rt.group(1)) if rt else None,
                    age_rating=age.group(1) if age else None,
                    start=a["data-starts-at"],
                    format_code=code,
                    format_label=labels.get(code or ""),
                    sell=a.get("data-sell"),
                    past=a.get("data-past") == "1",
                ).to_dict()
            )
    if not shows and "data-movie-row" not in text and "data-cinema-id" not in text:
        raise LayoutChanged("trang rạp không còn data-movie-row / data-cinema-id")
    return {
        "address": addr,
        "lat": float(geo["latitude"]) if geo.get("latitude") else None,
        "lon": float(geo["longitude"]) if geo.get("longitude") else None,
        "showtimes": shows,
    }


def parse_now_showing(text: str) -> list[dict[str, str]]:
    """`/dang-chieu/` → [{slug, title}] (tên phim lấy từ `img[alt]` hoặc `<p>` trong thẻ link)."""
    seen: dict[str, str] = {}
    for m in re.finditer(r'<a\b[^>]*href="/phim/([^/"?#]+)/?[^"]*"[^>]*>(.*?)</a>', text, re.S):
        body = m.group(2)
        alt = re.search(r'<img\b[^>]*\balt="([^"]+)"', body)
        ps = [_text(x) for x in re.findall(r"<p\b[^>]*>(.*?)</p>", body, re.S)]
        title = html.unescape(alt.group(1)) if alt else next((x for x in ps if not x.startswith("Từ ")), "")
        if title:
            seen.setdefault(m.group(1), title.strip())
    if not seen:
        raise LayoutChanged("trang đang chiếu không còn link /phim/")
    return [{"slug": k, "title": v} for k, v in seen.items()]


def split_format(label: str | None, code: str | None) -> tuple[str | None, str | None]:
    """ "IMAX 2D Phụ Đề Việt" → ("IMAX 2D", "Phụ đề"); "2D Lồng Tiếng" → ("2D", "Lồng tiếng")."""
    s = label or (code or "").replace("-", " ")
    low = s.lower()
    lang = None
    if "lồng tiếng" in low or "dub" in low:
        lang = "Lồng tiếng"
    elif "thuyết minh" in low:
        lang = "Thuyết minh"
    elif "phụ đề" in low or "sub" in low:
        lang = "Phụ đề"
    fmt = re.split(r"(?i)\s*(phụ đề|lồng tiếng|thuyết minh|sub|dub)", s)[0].strip() or None
    return (fmt.upper() if fmt and len(fmt) <= 3 else fmt), lang


def booking_url(st: dict[str, Any], cinema_slug: str) -> str:
    """Link cho người dùng bấm (app không tự mở `/booking/`)."""
    if st.get("sell") == "moveek" and st.get("reference"):
        return f"{BASE}/booking/{st['reference']}"
    return f"{BASE}/rap/{cinema_slug}"


# ---------------- gọi qua Source Gateway ----------------
async def register(sources: Any) -> None:
    await sources.register(SOURCE_ID, NAME, BASE, "Lấy lịch chiếu và giá vé theo rạp")


async def fetch_region(sources: Any, area_key: str, **kw: Any) -> Any:
    path = REGION_PATHS.get(area_key, "ha-noi")
    return await sources.fetch(
        SOURCE_ID,
        f"/rap-khu-vuc/{path}/",
        ttl_seconds=30 * 86400,
        parse=lambda r: parse_region_page(r.text),
        count_items=len,
        **kw,
    )


async def fetch_cinema(sources: Any, slug: str, day: str, **kw: Any) -> Any:
    return await sources.fetch(
        SOURCE_ID,
        f"/rap/{slug}",
        params={"date": day},
        ttl_seconds=30 * 60,
        parse=lambda r: parse_cinema_page(r.text),
        count_items=lambda d: len(d["showtimes"]),
        **kw,
    )


async def fetch_prices(sources: Any, refs: list[str], **kw: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    refs = sorted(set(r for r in refs if r))
    for i in range(0, len(refs), 100):
        chunk = refs[i : i + 100]
        res = await sources.fetch(
            SOURCE_ID,
            "/api/booking/v1/showtimes/prices",
            method="POST",
            json_body={"showtimeIds": chunk},
            headers={"Accept": "application/json"},
            ttl_seconds=30 * 60,
            parse=lambda r: (r.json() or {}).get("prices") or {},
            **kw,
        )
        out.update({k: int(v) for k, v in (res.data or {}).items() if isinstance(v, int | float)})
    return out


async def fetch_now_showing(sources: Any, **kw: Any) -> Any:
    return await sources.fetch(
        SOURCE_ID,
        "/dang-chieu/",
        ttl_seconds=6 * 3600,
        parse=lambda r: parse_now_showing(r.text),
        count_items=len,
        **kw,
    )

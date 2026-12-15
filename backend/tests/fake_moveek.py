"""Moveek giả: sinh HTML theo đúng các thuộc tính `data-*` mà adapter đọc (docs/sources/moveek.md).

Toàn bộ tên rạp/phim/địa chỉ là dữ liệu giả — không phải fixture của trang thật.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass
class FakeShow:
    start: str  # ISO +07:00
    fmt: str = "2d-sub-vi"
    label: str = "2D Phụ Đề Việt"
    ref: str = ""
    sell: str = "moveek"
    past: bool = False
    price: int | None = 90000


@dataclass
class FakeCinema:
    ref: str
    slug: str
    name: str
    lat: float
    lon: float
    address: str
    movies: dict[str, list[FakeShow]] = field(default_factory=dict)  # tên phim → suất


class FakeMoveek:
    host = "moveek.com"

    def __init__(self) -> None:
        self.cinemas: list[FakeCinema] = []
        self.movies: dict[str, dict[str, Any]] = {}  # tên → {slug, runtime, age}
        self.requests: list[httpx.Request] = []
        self.broken = False
        self._n = 0

    def add_movie(self, title: str, slug: str, runtime: int = 120, age: str = "T13") -> None:
        self.movies[title] = {"slug": slug, "runtime": runtime, "age": age}

    def add_cinema(
        self, ref: str, name: str, lat: float, lon: float, address: str = "1 Phố Giả, Hà Nội"
    ) -> FakeCinema:
        c = FakeCinema(ref, f"rap-gia-{ref}", name, lat, lon, address)
        self.cinemas.append(c)
        return c

    def add_show(self, cinema: FakeCinema, movie: str, start: str, **kw: Any) -> FakeShow:
        self._n += 1
        s = FakeShow(start, ref=kw.pop("ref", f"00000000-0000-0000-0000-{self._n:012d}"), **kw)
        cinema.movies.setdefault(movie, []).append(s)
        return s

    # ---------- HTML ----------
    def _region(self) -> str:
        rows = "".join(
            f'<a href="/rap/{c.slug}/" data-cinema-row="{c.ref}" data-cinema-slug="{c.slug}" '
            f'data-cinema-name="{c.name}" data-cineplex="chuoi-gia" data-lat="{c.lat}" data-lng="{c.lon}">{c.name}</a>'
            for c in self.cinemas
        )
        return f"<html><body><main>{rows}</main></body></html>"

    def _cinema(self, c: FakeCinema, day: str) -> str:
        ld = json.dumps(
            {
                "@context": "https://schema.org",
                "@type": "MovieTheater",
                "name": c.name,
                "address": {"@type": "PostalAddress", "streetAddress": c.address},
                "geo": {"@type": "GeoCoordinates", "latitude": c.lat, "longitude": c.lon},
            },
            ensure_ascii=False,
        )
        blocks = []
        for i, (title, shows) in enumerate(c.movies.items()):
            m = self.movies[title]
            todays = [s for s in shows if s.start.startswith(day)]
            if not todays:
                continue
            by_fmt: dict[str, list[FakeShow]] = {}
            for s in todays:
                by_fmt.setdefault(s.fmt, []).append(s)
            fmts = "".join(
                f'<div data-format="{f}"><p class="text-xs">{ss[0].label}</p><div>'
                + "".join(
                    f'<a href="/booking/{s.ref}" data-starts-at="{s.start}" data-reference="{s.ref}" '
                    f'data-format="{f}" data-cinema="{c.ref}" data-sell="{s.sell}"'
                    + (' data-past="1"' if s.past else "")
                    + f">{s.start[11:16]}</a>"
                    for s in ss
                )
                + "</div></div>"
                for f, ss in by_fmt.items()
            )
            blocks.append(
                f'<details data-movie-row="{i + 1}" data-order="{i}"><summary>'
                f'<a href="/phim/{m["slug"]}/">{title}</a><span>{m["age"]}</span>'
                f"<span>{m['runtime']} phút · Drama</span></summary>{fmts}</details>"
            )
        return (
            f'<html><head><script type="application/ld+json">{ld}</script></head><body>'
            f'<section data-controller="cinema-showtimes" data-cinema-id="{c.ref}"><div data-date="{day}">'
            f"<div data-movie-list>{''.join(blocks)}</div></div></section></body></html>"
        )

    def _now_showing(self) -> str:
        links = "".join(
            f'<a href="/phim/{m["slug"]}/?ref=now-{i}#lich-chieu"><div><img alt="{t}"></div><p>{t}</p><p>Từ 01/12</p></a>'
            for i, (t, m) in enumerate(self.movies.items())
        )
        return f"<html><body>{links}</body></html>"

    # ---------- transport ----------
    def handle(self, req: httpx.Request) -> httpx.Response:
        self.requests.append(req)
        path = req.url.path.rstrip("/")
        if self.broken:
            return httpx.Response(200, text="<html><body>Trang đã đổi</body></html>")
        if path == "/rap-khu-vuc/ha-noi":
            return httpx.Response(200, text=self._region())
        if path == "/dang-chieu":
            return httpx.Response(200, text=self._now_showing())
        if path.startswith("/rap/"):
            slug = path.split("/")[2]
            c = next((x for x in self.cinemas if x.slug == slug), None)
            if c is None:
                return httpx.Response(404)
            return httpx.Response(200, text=self._cinema(c, req.url.params.get("date", "")))
        if path == "/api/booking/v1/showtimes/prices" and req.method == "POST":
            ids = json.loads(req.content)["showtimeIds"]
            prices = {
                s.ref: s.price
                for c in self.cinemas
                for shows in c.movies.values()
                for s in shows
                if s.ref in ids and s.price is not None
            }
            return httpx.Response(200, json={"prices": prices})
        if "/booking/" in path or "/showtime/" in path or path.startswith("/phim/"):
            raise AssertionError(f"adapter không được gọi {path} (robots / 406)")
        return httpx.Response(404)

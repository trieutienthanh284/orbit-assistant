"""Phần thuần (không I/O) của Venus: hiểu câu hỏi bằng luật, so khớp tên phim, lọc, sắp xếp, định dạng dòng."""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

from orbit.core.vntime import find_day, find_times, fold_keep

NEAR_RE = re.compile(r"\b(quanh (?:toi|day|nha)|gan (?:day|toi|nha|minh)|xung quanh)\b")
LOC_RE = re.compile(
    r"\b(?:dang o|o gan|gan|o|tai)\s+(?!(?:day|toi|nha|minh)\b)(.+?)(?=[,.;!?]|\s+(?:tu|luc|sau|truoc|toi nay)\b|$)"
)
PERIODS = {
    "sang": (time(8), time(12)),
    "trua": (time(11), time(14)),
    "chieu": (time(12), time(18)),
    "toi": (time(17, 30), time(23, 59)),
    "dem": (time(21), time(23, 59)),
}
AFTER_RE = re.compile(r"\b(?:tu|sau|tro di)\b")
BEFORE_RE = re.compile(r"\b(?:truoc|den truoc)\b")
FILLER = {
    "phim",
    "xem",
    "toi",
    "muon",
    "di",
    "co",
    "gi",
    "hay",
    "suat",
    "chieu",
    "rap",
    "nao",
    "khong",
    "nay",
    "mai",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


@dataclass
class Query:
    day: date
    time_from: time
    time_to: time
    movie: str | None = None
    location_text: str | None = None
    near_me: bool = False
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "day": self.day.isoformat(),
            "time_from": self.time_from.strftime("%H:%M"),
            "time_to": self.time_to.strftime("%H:%M"),
            "movie": self.movie,
            "location_text": self.location_text,
            "near_me": self.near_me,
        }


def parse_query(raw: str, now: datetime) -> Query:
    t = fold_keep(raw.lower())
    today = now.date()
    day = today
    fd = find_day(t, today)
    if fd:
        day = fd[0]
    elif re.search(r"\bcuoi tuan\b", t):
        day = today + timedelta(days=(5 - today.weekday()) % 7)
    t_from, t_to = time(0), time(23, 59)
    start, end, _spans = find_times(t)
    if start is not None:
        before = BEFORE_RE.search(t) and not AFTER_RE.search(t)
        if before:
            t_to = start
        else:
            t_from = start
            if end is not None:
                t_to = end
    else:
        for word, (a, b) in PERIODS.items():
            if re.search(rf"\b{word}\b", t) and not re.search(rf"\b{word}\s+(?:o|tai)\b", t):
                t_from, t_to = a, b
                break
    if day == today and t_from < now.time():
        t_from = now.time().replace(second=0, microsecond=0)
    loc = None
    m = LOC_RE.search(t)
    if m:
        loc = raw[m.start(1) : m.end(1)].strip(" ,.") or None
    return Query(day, t_from, t_to, location_text=loc, near_me=bool(NEAR_RE.search(t)))


def match_movie(text: str, titles: list[str], *, cutoff: float = 0.82) -> str | None:
    """Tìm phim (trong danh sách đang chiếu) mà câu nói tới. So khớp không dấu: chứa trọn tên, hoặc gần giống."""
    nt = f" {norm(text)} "
    best, best_len = None, 0
    for title in titles:
        n = norm(title)
        heads = {n, norm(re.split(r"[:\-–(]", title)[0])}
        for h in heads:
            if len(h) >= 3 and f" {h} " in nt and len(h) > best_len:
                best, best_len = title, len(h)
    if best:
        return best
    words = nt.split()
    if all(w in FILLER for w in words):
        return None
    scored: list[tuple[float, str]] = []
    for title in titles:
        n = norm(re.split(r"[:\-–(]", title)[0])
        k = len(n.split())
        for i in range(len(words)):
            for j in (k - 1, k, k + 1):
                if j <= 0 or i + j > len(words) or all(w in FILLER for w in words[i : i + j]):
                    continue
                r = difflib.SequenceMatcher(None, " ".join(words[i : i + j]), n).ratio()
                scored.append((r, title))
    scored.sort(reverse=True)
    return scored[0][1] if scored and scored[0][0] >= cutoff else None


def same_movie(a: str, b: str) -> bool:
    na, nb = norm(a), norm(b)
    return na == nb or difflib.SequenceMatcher(None, na, nb).ratio() >= 0.9


def in_window(start: datetime, q: Query) -> bool:
    if start.date() != q.day:
        return False
    t = start.time()
    return q.time_from <= t <= q.time_to


def dedupe(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gộp suất trùng giữa các nguồn: cùng rạp + cùng giờ + cùng phim (khớp mờ) → giữ bản đủ thông tin hơn."""
    out: list[dict[str, Any]] = []
    for it in items:
        dup = next(
            (
                o
                for o in out
                if o["cinema_id"] == it["cinema_id"]
                and o["start"] == it["start"]
                and same_movie(o["movie"], it["movie"])
                and o.get("format") == it.get("format")
            ),
            None,
        )
        if dup is None:
            out.append(it)
        else:
            for k, v in it.items():
                if dup.get(k) is None and v is not None:
                    dup[k] = v
    return out


def sort_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Spec F7.5: giờ chiếu tăng dần, sau đó khoảng cách tăng dần (không biết khoảng cách → cuối)."""
    return sorted(items, key=lambda s: (s["start"], s.get("distance_km") is None, s.get("distance_km") or 0))


def vnd(v: int) -> str:
    return f"{v:,}".replace(",", ".") + "đ"


def line(s: dict[str, Any]) -> str:
    """Dạng chữ một dòng (spec F7.6) — dùng cho văn bản/log; card tự render từ data."""
    hm = s["start"][11:16]
    parts = [f"{hm} → {s['end'][11:16]}" if s.get("end") else hm, s["movie"]]
    parts += [x for x in (s.get("format"), s.get("language")) if x]
    if s.get("price_vnd") is not None:
        parts.append(vnd(s["price_vnd"]))
    if s.get("seats_left") is not None:
        parts.append(f"còn {s['seats_left']} ghế")
    where = f"📍 {s['cinema']}" + (f" — {s['address']}" if s.get("address") else "")
    if s.get("distance_km") is not None:
        where += f" · {s['distance_km']:.1f} km".replace(".", ",")
    return " · ".join(parts) + "\n" + where

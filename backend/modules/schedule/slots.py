"""Khoảng trống + giờ mở cửa OSM + chọn phương án (F6). Thuần tính toán, không gọi mạng."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from .gcal import LOCAL_TZ, Event

OSM_DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]


@dataclass
class Window:
    start: datetime
    end: datetime
    prev: Event | None = None  # sự kiện bận liền trước (cùng ngày)
    next: Event | None = None  # sự kiện bận liền sau (cùng ngày)

    @property
    def minutes(self) -> int:
        return int((self.end - self.start).total_seconds() // 60)

    def to_dict(self) -> dict[str, Any]:
        def ev(e: Event | None) -> dict[str, Any] | None:
            return (
                None
                if e is None
                else {
                    "title": e.title,
                    "location": e.location,
                    "start": e.start.isoformat(),
                    "end": e.end.isoformat(),
                }
            )

        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "minutes": self.minutes,
            "prev": ev(self.prev),
            "next": ev(self.next),
        }


def parse_hhmm_range(s: str) -> tuple[time, time]:
    a, b = s.split("-")
    ta = time(*map(int, a.strip().split(":")))
    hb, mb = map(int, b.strip().split(":"))
    tb = time(23, 59) if (hb, mb) >= (24, 0) else time(hb, mb)
    return ta, tb


def ceil_to(dt: datetime, minutes: int = 5) -> datetime:
    dt = dt.replace(second=0, microsecond=0)
    r = dt.minute % minutes
    return dt if r == 0 else dt + timedelta(minutes=minutes - r)


def free_windows(
    events: list[Event],
    start: datetime,
    end: datetime,
    *,
    allowed: str = "00:00-23:59",
    min_minutes: int = 0,
    now: datetime | None = None,
) -> list[Window]:
    """Khoảng trống theo từng ngày (giao với khung cho phép), bỏ quá khứ."""
    busy = sorted((e for e in events if e.busy), key=lambda e: e.start)
    a_t, b_t = parse_hhmm_range(allowed)
    out: list[Window] = []
    d = start.astimezone(LOCAL_TZ).date()
    last = end.astimezone(LOCAL_TZ).date()
    floor = ceil_to(now, 5) if now else None
    while d <= last:
        ws = max(datetime.combine(d, a_t, tzinfo=LOCAL_TZ), start)
        we = min(
            datetime.combine(d, b_t, tzinfo=LOCAL_TZ)
            + (timedelta(minutes=1) if b_t == time(23, 59) else timedelta()),
            end,
        )
        if floor:
            ws = max(ws, floor)
        day_busy = [
            e
            for e in busy
            if e.end > datetime.combine(d, time(0), tzinfo=LOCAL_TZ)
            and e.start < datetime.combine(d, time(0), tzinfo=LOCAL_TZ) + timedelta(days=1)
        ]
        cursor, prev = ws, None
        for e in day_busy:
            if e.end <= cursor:
                prev = e
                continue
            w_end = min(e.start, we)
            if w_end > cursor:
                out.append(Window(cursor, w_end, prev, e))
            cursor = max(cursor, e.end)
            prev = e
            if cursor >= we:
                break
        if cursor < we:
            out.append(Window(cursor, we, prev, None))
        d += timedelta(days=1)
    return [w for w in out if w.minutes >= max(1, min_minutes)]


# ---------------- giờ mở cửa (OSM opening_hours, các dạng phổ biến) ----------------
def _day_list(spec: str) -> set[int]:
    days: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            ia, ib = OSM_DAYS.index(a), OSM_DAYS.index(b)
            rng = range(ia, ib + 1) if ia <= ib else [*range(ia, 7), *range(0, ib + 1)]
            days.update(rng)
        elif part in OSM_DAYS:
            days.add(OSM_DAYS.index(part))
        else:
            raise ValueError(part)
    return days


def parse_opening_hours(spec: str | None) -> dict[int, list[tuple[time, time]]] | None:
    """→ {weekday: [(mở, đóng)]}. None nếu không có/không hiểu (→ ghi chú "chưa rõ giờ mở cửa")."""
    if not spec:
        return None
    s = spec.strip()
    if s == "24/7":
        return {d: [(time(0), time(23, 59))] for d in range(7)}
    out: dict[int, list[tuple[time, time]]] = {}
    try:
        for rule in [r.strip() for r in s.split(";") if r.strip()]:
            m = re.match(r"^((?:Mo|Tu|We|Th|Fr|Sa|Su)(?:[-,](?:Mo|Tu|We|Th|Fr|Sa|Su))*)?\s*(.*)$", rule)
            if not m:
                return None
            days = _day_list(m.group(1)) if m.group(1) else set(range(7))
            rest = m.group(2).strip()
            if rest in ("off", "closed"):
                for d in days:
                    out[d] = []
                continue
            ranges = [parse_hhmm_range(x) for x in rest.split(",") if x.strip()]
            if not ranges:
                return None
            for d in days:
                out[d] = ranges
    except (ValueError, IndexError):
        return None
    return out


def open_intervals(oh: dict[int, list[tuple[time, time]]] | None, d: date) -> list[tuple[datetime, datetime]]:
    if oh is None:
        return [
            (
                datetime.combine(d, time(0), tzinfo=LOCAL_TZ),
                datetime.combine(d, time(0), tzinfo=LOCAL_TZ) + timedelta(days=1),
            )
        ]
    return [
        (datetime.combine(d, a, tzinfo=LOCAL_TZ), datetime.combine(d, b, tzinfo=LOCAL_TZ))
        for a, b in oh.get(d.weekday(), [])
    ]


def pick_options(cands: list[dict[str, Any]], n: int = 3) -> list[dict[str, Any]]:
    """3 phương án sớm nhất, ưu tiên rơi vào các ngày khác nhau."""
    cands = sorted(cands, key=lambda c: c["start"])
    chosen: list[dict[str, Any]] = []
    seen_days: set[date] = set()
    for c in cands:
        if c["start"].date() not in seen_days:
            chosen.append(c)
            seen_days.add(c["start"].date())
        if len(chosen) == n:
            break
    for c in cands:
        if len(chosen) == n:
            break
        if c not in chosen:
            chosen.append(c)
    return sorted(chosen, key=lambda c: c["start"])

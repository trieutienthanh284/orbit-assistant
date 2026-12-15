"""Hiểu ngày/giờ tiếng Việt bằng luật (không cần LLM): khoảng xem lịch, giờ bắt đầu/kết thúc, thời lượng, địa điểm.

Dùng cho F4 (xem lịch) và làm phương án dự phòng cho F5/F6 khi không có Gemini.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

WEEKDAYS = {  # thứ 2 = Monday (0)
    "2": 0,
    "hai": 0,
    "3": 1,
    "ba": 1,
    "4": 2,
    "tu": 2,
    "5": 3,
    "nam": 3,
    "6": 4,
    "sau": 4,
    "7": 5,
    "bay": 5,
}
DOW_NAMES = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


def fold_keep(text: str) -> str:
    """Bỏ dấu + chữ thường nhưng GIỮ NGUYÊN độ dài (để cắt chuỗi gốc theo vị trí khớp)."""
    out = []
    for ch in text:
        if ch in "đĐ":
            out.append("d")
            continue
        base = "".join(c for c in unicodedata.normalize("NFD", ch) if not unicodedata.combining(c)).lower()
        out.append(base if len(base) == 1 else ch)
    return "".join(out)


@dataclass
class Span:
    start: int
    end: int


@dataclass
class ParsedEvent:
    title_raw: str = ""
    day: date | None = None
    start: time | None = None
    end: time | None = None
    duration_min: int | None = None
    location: str | None = None
    used: list[Span] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "title_raw": self.title_raw,
            "date": self.day.isoformat() if self.day else None,
            "start": self.start.strftime("%H:%M") if self.start else None,
            "end": self.end.strftime("%H:%M") if self.end else None,
            "duration_min": self.duration_min,
            "location": self.location,
        }


# ---------------- ngày ----------------
DATE_RE = re.compile(r"(?<!\d)(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?(?!\d)")
WEEKDAY_RE = re.compile(r"\b(?:thu|t)\s*(2|3|4|5|6|7|hai|ba|tu|nam|sau|bay)\b|\b(chu nhat|cn)\b")
NEXT_WEEK_RE = re.compile(r"\btuan (?:sau|toi)\b")


def _weekday_date(today: date, wd: int, next_week: bool) -> date:
    delta = (wd - today.weekday()) % 7
    d = today + timedelta(days=delta)
    if next_week:
        monday_next = today - timedelta(days=today.weekday()) + timedelta(days=7)
        d = monday_next + timedelta(days=wd)
    return d


def find_day(t: str, today: date) -> tuple[date, Span] | None:
    """t = fold_keep(text). Trả về ngày đầu tiên nói tới."""
    m = DATE_RE.search(t)
    if m:
        dd, mm = int(m.group(1)), int(m.group(2))
        yy = int(m.group(3)) if m.group(3) else today.year
        if yy < 100:
            yy += 2000
        try:
            d = date(yy, mm, dd)
        except ValueError:
            d = None
        if d is not None:
            if not m.group(3) and d < today - timedelta(days=60):
                d = d.replace(year=d.year + 1)
            return d, Span(m.start(), m.end())
    for pat, delta in (
        (r"\bhom nay\b|\bbua nay\b|\btoi nay\b|\bsang nay\b|\bchieu nay\b", 0),
        (r"\bngay kia\b|\bngay mot\b", 2),
        (r"\bngay mai\b|\bmai\b|\btoi mai\b|\bsang mai\b|\bchieu mai\b", 1),
    ):
        m = re.search(pat, t)
        if m:
            # "tối nay"/"sáng mai": chỉ ăn phần chỉ ngày, phần buổi để find_times đọc
            word = m.group(0)
            span_end = m.end()
            if word.startswith(("toi ", "sang ", "chieu ")):
                return today + timedelta(days=delta), Span(m.start() + word.index(" ") + 1, span_end)
            return today + timedelta(days=delta), Span(m.start(), span_end)
    m = WEEKDAY_RE.search(t)
    if m:
        wd = 6 if m.group(2) else WEEKDAYS[m.group(1)]
        nw = NEXT_WEEK_RE.search(t)
        end = m.end()
        if nw and nw.start() <= m.end() + 2:
            end = nw.end()
        return _weekday_date(today, wd, bool(nw)), Span(m.start(), end)
    m = re.search(r"\bngay (\d{1,2})\b", t)
    if m:
        dd = int(m.group(1))
        y, mo = today.year, today.month
        if dd < today.day:
            mo += 1
            if mo > 12:
                y, mo = y + 1, 1
        try:
            return date(y, mo, dd), Span(m.start(), m.end())
        except ValueError:
            return None
    return None


def parse_range(text: str, today: date) -> tuple[date, date, str]:
    """Khoảng xem lịch [start, end] (gồm cả hai đầu) + nhãn. Mặc định: hôm nay."""
    t = fold_keep(text)
    monday = today - timedelta(days=today.weekday())
    if re.search(r"\btuan (?:sau|toi)\b", t) and not WEEKDAY_RE.search(t):
        s = monday + timedelta(days=7)
        return s, s + timedelta(days=6), "Lịch tuần sau"
    if re.search(r"\bcuoi tuan\b", t):
        sat = _weekday_date(today, 5, bool(NEXT_WEEK_RE.search(t)))
        if today.weekday() == 6:
            sat = today - timedelta(days=1)
        return max(sat, today), sat + timedelta(days=1), "Lịch cuối tuần"
    if re.search(r"\btuan nay\b|\bca tuan\b|\btrong tuan\b|\btuan\b", t) and not WEEKDAY_RE.search(t):
        return today, monday + timedelta(days=6), "Lịch tuần này"
    m = re.search(r"\b(\d{1,2}) ngay (?:toi|nua|sap toi)\b", t)
    if m:
        n = max(1, min(31, int(m.group(1))))
        return today, today + timedelta(days=n - 1), f"Lịch {n} ngày tới"
    found = find_day(t, today)
    if found:
        d = found[0]
        if d == today:
            return d, d, "Lịch hôm nay"
        if d == today + timedelta(days=1):
            return d, d, "Lịch ngày mai"
        return d, d, f"Lịch {DOW_NAMES[d.weekday()]}, {d.strftime('%d/%m')}"
    return today, today, "Lịch hôm nay"


# ---------------- giờ ----------------
TIME_RE = re.compile(
    r"(?<![\d/])(\d{1,2})\s*(?:(?:gio|h|g)\s*(\d{1,2})?(?:\s*(?:p|phut)\b)?|:(\d{2}))(?:\s*(ruoi))?"
    r"(?:\s*(sang|trua|chieu|toi|dem))?(?![\d/])"
)
PERIOD_RE = re.compile(r"\b(sang|trua|chieu|toi|dem)\b")
RANGE_SEP_RE = re.compile(r"^\s*(?:-|–|den|->|toi\s+(?=\d))\s*")
DURATION_RE = re.compile(
    r"(?:trong\s+)?(\d+(?:[.,]\d+)?)\s*(tieng|phut)(?:\s*(ruoi))?|(?:trong\s+)(\d+(?:[.,]\d+)?)\s*(?:h|gio)\b"
    r"|(nua tieng|mot tieng ruoi|mot tieng)"
)


def _apply_period(h: int, period: str | None) -> int:
    if period in ("chieu", "toi") and h < 12:
        return h + 12
    if period == "dem" and 6 <= h < 12:
        return h + 12
    if period == "trua" and h < 3:
        return h + 12
    return h


def find_times(t: str) -> tuple[time | None, time | None, list[Span]]:
    spans: list[Span] = []
    matches = list(TIME_RE.finditer(t))
    # bỏ các "2h" thuộc cụm thời lượng ("trong 2h")
    matches = [m for m in matches if not re.search(r"trong\s*$", t[: m.start()])]
    if not matches:
        return None, None, spans

    def to_time(m: re.Match[str], period: str | None) -> time | None:
        h = int(m.group(1))
        mi = int(m.group(2) or m.group(3) or 0)
        if m.group(4):
            mi = 30
        h = _apply_period(h, m.group(5) or period)
        if h > 23 or mi > 59:
            return None
        return time(h, mi)

    first = matches[0]
    # buổi nói trước giờ ("tối nay 8h") hoặc sau giờ ("8h tối")
    period = first.group(5)
    if period is None:
        pm = PERIOD_RE.search(t[max(0, first.start() - 12) : first.start()])
        if pm is None:
            later = matches[1] if len(matches) > 1 else None
            pm2 = PERIOD_RE.search(t[first.end() : (later.start() if later else len(t))][:12])
            period = pm2.group(1) if pm2 else None
        else:
            period = pm.group(1)
    start = to_time(first, period)
    spans.append(Span(first.start(), first.end()))
    end = None
    if len(matches) > 1:
        second = matches[1]
        between = t[first.end() : second.start()]
        if RANGE_SEP_RE.match(between) and len(between.strip()) <= 4:
            end = to_time(second, second.group(5) or period)
            if end and start and end <= start and end.hour < 12:
                end = time(end.hour + 12, end.minute) if end.hour + 12 < 24 else end
            spans.append(Span(first.end(), second.end()))
    for pm in PERIOD_RE.finditer(t):
        if any(s.start - 12 <= pm.start() <= s.end + 1 for s in spans):
            spans.append(Span(pm.start(), pm.end()))
    return start, end, spans


def find_duration(t: str) -> tuple[int | None, Span | None]:
    m = DURATION_RE.search(t)
    if not m:
        return None, None
    if m.group(5):
        word = m.group(5)
        return {"nua tieng": 30, "mot tieng": 60, "mot tieng ruoi": 90}[word], Span(m.start(), m.end())
    if m.group(4):
        return round(float(m.group(4).replace(",", ".")) * 60), Span(m.start(), m.end())
    n = float(m.group(1).replace(",", "."))
    minutes = n * 60 if m.group(2) == "tieng" else n
    if m.group(3):
        minutes += 30
    return round(minutes), Span(m.start(), m.end())


RANGE_WORDS_RE = re.compile(
    r"\b(?:trong\s+)?(?:tuan nay|tuan sau|tuan toi|cuoi tuan|ca tuan|\d{1,2} ngay (?:toi|nua|sap toi))\b"
)
LOC_RE = re.compile(r"(?:^|\s)(?:o|tai)\s+(?!nha\b(?:\s|$))")
STOP_RE = re.compile(
    r"\s(?:luc|vao|tu|trong|ngay|hom nay|mai|toi nay|sang|chieu|toi|chu nhat|cn|tuan (?:nay|sau|toi))\b"
    r"|\s(?:thu|t)\s*(?:\d|hai|ba|tu|nam|sau|bay)\b|\s\d{1,2}\s*(?:h|g|:|/)"
)
COMMAND_RE = re.compile(
    r"^(?:(?:hay|giup|nho|vui long)\s+)*(?:(?:them|tao|dat|ghi|len|xep|nhac)\s+(?:cho\s+)?(?:toi|minh|em|tui)?\s*)?"
    r"(?:(?:vao\s+)?(?:lich|lich hen|su kien|cuoc hen|nhac nho|nhac)\s*)?(?:la\s+|:\s*)?"
)


def parse_event(text: str, today: date) -> ParsedEvent:
    t = fold_keep(text)
    ev = ParsedEvent()
    found = find_day(t, today)
    if found:
        ev.day, sp = found
        ev.used.append(sp)
    ev.start, ev.end, spans = find_times(t)
    ev.used += spans
    ev.duration_min, dsp = find_duration(t)
    if dsp:
        ev.used.append(dsp)
    for rm in RANGE_WORDS_RE.finditer(t):
        ev.used.append(Span(rm.start(), rm.end()))
    lm = LOC_RE.search(t)
    if lm:
        rest = t[lm.end() :]
        stop = STOP_RE.search(" " + rest)
        cut = (stop.start() - 1) if stop else len(rest)
        loc = text[lm.end() : lm.end() + max(0, cut)].strip(" ,.;")
        if loc:
            ev.location = loc
            ev.used.append(Span(lm.start(), lm.end() + max(0, cut)))
    # tiêu đề = phần còn lại sau khi bỏ lệnh, ngày, giờ, địa điểm
    keep = [True] * len(text)
    for s in ev.used:
        for i in range(max(0, s.start), min(len(text), s.end)):
            keep[i] = False
    rest = "".join(ch if k else "\x00" for ch, k in zip(text, keep, strict=False))
    # bỏ từ nối đứng ngay trước / sau phần đã cắt ("lúc 8h", "từ 18:00", "ở <nơi>")
    rest = re.sub(r"(?i)(?<!\w)(?:vào lúc|lúc|vào|từ|đến|trong|ngày|buổi|ở|tại)\s*(?=\x00)", "", rest)
    rest = re.sub(r"\x00+", " ", rest)
    rest = re.sub(r"\s+", " ", rest).strip(" ,.;-–")
    cm = COMMAND_RE.match(fold_keep(rest))
    if cm and cm.end():
        rest = rest[cm.end() :]
    rest = re.sub(r"(?i)\b(lúc|vào|từ|đến|trong|ngày|buổi)\s*$", "", rest.strip()).strip(" ,.;-–")
    rest = re.sub(r"(?i)^(lúc|vào|buổi)\s+", "", rest)
    ev.title_raw = rest[:1].upper() + rest[1:] if rest else ""
    return ev


def combine(d: date, t: time, tz: Any) -> datetime:
    return datetime.combine(d, t, tzinfo=tz)

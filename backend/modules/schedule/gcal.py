"""Google Calendar API v3 qua `ctx.google` (OAuth của core). Chuẩn hoá sự kiện về dict gọn cho Saturn."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo

API = "https://www.googleapis.com/calendar/v3"
LOCAL_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
DEFAULT_HOLIDAY_CAL = "vi.vietnamese#holiday@group.v.calendar.google.com"


def iso(dt: datetime) -> str:
    return dt.astimezone(LOCAL_TZ).isoformat(timespec="seconds")


@dataclass
class Event:
    id: str
    calendar_id: str
    title: str
    start: datetime
    end: datetime
    all_day: bool = False
    location: str | None = None
    color_id: str | None = None
    transparent: bool = False
    holiday: bool = False
    orbit: bool = False
    html_link: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def busy(self) -> bool:
        """Chỉ sự kiện opaque có giờ mới tính là bận (spec mục 7). Cả ngày / "rảnh" / ngày lễ thì không."""
        return not (self.transparent or self.all_day or self.holiday)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "calendar_id": self.calendar_id,
            "title": self.title,
            "start": iso(self.start),
            "end": iso(self.end),
            "all_day": self.all_day,
            "location": self.location,
            "color_id": self.color_id,
            "transparent": self.transparent,
            "holiday": self.holiday,
            "orbit": self.orbit,
            "html_link": self.html_link,
        }


def parse_event(raw: dict[str, Any], calendar_id: str, *, holiday: bool = False) -> Event | None:
    if raw.get("status") == "cancelled":
        return None
    s, e = raw.get("start", {}), raw.get("end", {})
    if "date" in s:
        sd = date.fromisoformat(s["date"])
        ed = date.fromisoformat(e.get("date", s["date"]))
        start = datetime.combine(sd, time(0), tzinfo=LOCAL_TZ)
        end = datetime.combine(ed, time(0), tzinfo=LOCAL_TZ)
        all_day = True
    elif "dateTime" in s:
        start = datetime.fromisoformat(s["dateTime"].replace("Z", "+00:00")).astimezone(LOCAL_TZ)
        end = datetime.fromisoformat(e["dateTime"].replace("Z", "+00:00")).astimezone(LOCAL_TZ)
        all_day = False
    else:
        return None
    priv = (raw.get("extendedProperties") or {}).get("private") or {}
    return Event(
        id=raw.get("id", ""),
        calendar_id=calendar_id,
        title=raw.get("summary") or "(Không tiêu đề)",
        start=start,
        end=end,
        all_day=all_day,
        location=raw.get("location"),
        color_id=raw.get("colorId"),
        transparent=raw.get("transparency") == "transparent",
        holiday=holiday,
        orbit=priv.get("orbit") == "1",
        html_link=raw.get("htmlLink"),
    )


class Calendar:
    def __init__(self, google: Any):
        self.g = google

    async def calendar_list(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        token = None
        while True:
            params: dict[str, Any] = {"maxResults": 250}
            if token:
                params["pageToken"] = token
            body = await self.g.api("GET", f"{API}/users/me/calendarList", params=params)
            out += body.get("items", [])
            token = body.get("nextPageToken")
            if not token:
                return out

    async def holiday_calendar_id(self) -> str:
        for c in await self.calendar_list():
            if str(c.get("id", "")).endswith("#holiday@group.v.calendar.google.com") and "vietnam" in str(
                c.get("id", "")
            ):
                return str(c["id"])
        return DEFAULT_HOLIDAY_CAL

    async def events(
        self, calendar_id: str, start: datetime, end: datetime, *, q: str | None = None, holiday: bool = False
    ) -> list[Event]:
        out: list[Event] = []
        token = None
        while True:
            params: dict[str, Any] = {
                "timeMin": iso(start),
                "timeMax": iso(end),
                "singleEvents": "true",
                "orderBy": "startTime",
                "maxResults": 250,
                "timeZone": "Asia/Ho_Chi_Minh",
            }
            if q:
                params["q"] = q
            if token:
                params["pageToken"] = token
            body = await self.g.api(
                "GET", f"{API}/calendars/{quote(calendar_id, safe='')}/events", params=params
            )
            for raw in body.get("items", []):
                ev = parse_event(raw, calendar_id, holiday=holiday)
                if ev:
                    out.append(ev)
            token = body.get("nextPageToken")
            if not token:
                return out

    async def insert(self, calendar_id: str, body: dict[str, Any]) -> dict[str, Any]:
        return await self.g.api(
            "POST", f"{API}/calendars/{quote(calendar_id, safe='')}/events", json_body=body
        )

    async def get(self, calendar_id: str, event_id: str) -> dict[str, Any]:
        return await self.g.api(
            "GET", f"{API}/calendars/{quote(calendar_id, safe='')}/events/{quote(event_id, safe='')}"
        )

    async def delete(self, calendar_id: str, event_id: str) -> None:
        await self.g.api(
            "DELETE", f"{API}/calendars/{quote(calendar_id, safe='')}/events/{quote(event_id, safe='')}"
        )

    async def colors(self) -> dict[str, Any]:
        return await self.g.api("GET", f"{API}/colors")

    async def create_calendar(self, summary: str) -> dict[str, Any]:
        return await self.g.api(
            "POST", f"{API}/calendars", json_body={"summary": summary, "timeZone": "Asia/Ho_Chi_Minh"}
        )


def event_body(
    *,
    title: str,
    start: datetime,
    end: datetime,
    color_id: str | None,
    reminder_minutes: int,
    location: str | None = None,
    description: str | None = None,
    task_id: str | None = None,
    module: str = "schedule",
    recurrence: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "summary": title,
        "start": {"dateTime": iso(start), "timeZone": "Asia/Ho_Chi_Minh"},
        "end": {"dateTime": iso(end), "timeZone": "Asia/Ho_Chi_Minh"},
        "reminders": {
            "useDefault": False,
            "overrides": [{"method": "popup", "minutes": int(reminder_minutes)}],
        },
        "extendedProperties": {"private": {"orbit": "1", "task_id": task_id or "", "module": module}},
    }
    if color_id:
        body["colorId"] = str(color_id)
    if location:
        body["location"] = location
    if description:
        body["description"] = description
    if recurrence:
        body["recurrence"] = [recurrence if recurrence.startswith("RRULE:") else f"RRULE:{recurrence}"]
    return body


def day_bounds(d: date) -> tuple[datetime, datetime]:
    s = datetime.combine(d, time(0), tzinfo=LOCAL_TZ)
    return s, s + timedelta(days=1)

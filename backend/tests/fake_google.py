"""Google OAuth + Calendar API v3 giả (httpx.MockTransport) — test không bao giờ gọi Google thật.

Kèm Nominatim giả cho các địa điểm trong test. Dữ liệu hoàn toàn giả.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import httpx

CLIENT = {
    "installed": {
        "client_id": "fake-client.apps.googleusercontent.com",
        "client_secret": "fake-secret",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": ["http://localhost"],
    }
}


def _fold(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).casefold()


def write_secrets(cfg_root: Path, *, token: bool = True) -> Path:
    sec = cfg_root / "secrets"
    sec.mkdir(parents=True, exist_ok=True)
    (sec / "google_client_secret.json").write_text(json.dumps(CLIENT), encoding="utf-8")
    if token:
        (sec / "token.json").write_text(json.dumps(fake_token()), encoding="utf-8")
    return sec


def fake_token() -> dict[str, Any]:
    return {
        "token": "stale",
        "refresh_token": "fake-refresh",
        "token_uri": "https://oauth2.googleapis.com/token",
        "client_id": CLIENT["installed"]["client_id"],
        "client_secret": "fake-secret",
        "scopes": ["https://www.googleapis.com/auth/calendar"],
        "expiry": "2000-01-01T00:00:00Z",
    }


def _parse(v: dict[str, Any]) -> datetime:
    if "dateTime" in v:
        return datetime.fromisoformat(v["dateTime"].replace("Z", "+00:00"))
    return datetime.fromisoformat(v["date"] + "T00:00:00+07:00")


class FakeGoogle:
    def __init__(self) -> None:
        self.others: dict[str, Any] = {}  # host → handler (vd Moveek giả)
        self.access = "ya-fake-access-1"
        self.revoked = False
        self.refreshes = 0
        self.calendars: dict[str, dict[str, Any]] = {
            "primary": {"id": "primary", "summary": "Lịch chính", "events": {}},
            "vi.vietnamese#holiday@group.v.calendar.google.com": {
                "id": "vi.vietnamese#holiday@group.v.calendar.google.com",
                "summary": "Ngày lễ ở Việt Nam",
                "events": {},
            },
        }
        self.places: dict[str, dict[str, Any]] = {}
        self.requests: list[httpx.Request] = []
        self._n = 0

    # ---- dữ liệu ----
    def add_event(self, cal: str = "primary", **ev: Any) -> dict[str, Any]:
        self._n += 1
        ev.setdefault("id", f"ev{self._n}")
        for k in ("start", "end"):
            if isinstance(ev.get(k), str):
                ev[k] = {"date": ev[k]} if len(ev[k]) == 10 else {"dateTime": ev[k]}
        self.calendars[cal]["events"][ev["id"]] = ev
        return ev

    def events(self, cal: str = "primary") -> list[dict[str, Any]]:
        return list(self.calendars[cal]["events"].values())

    def add_place(self, query: str, lat: float, lon: float, opening_hours: str | None = None) -> None:
        self.places[_fold(query)] = {
            "display_name": f"{query}, Hà Nội, Việt Nam",
            "lat": str(lat),
            "lon": str(lon),
            "addresstype": "building",
            "address": {"house_number": "1", "road": "Phố Giả"},
            "extratags": {"opening_hours": opening_hours} if opening_hours else {},
        }

    # ---- transport ----
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def handle(self, req: httpx.Request) -> httpx.Response:
        self.requests.append(req)
        host = req.url.host
        if host in self.others:
            return self.others[host](req)
        if host == "oauth2.googleapis.com":
            if self.revoked:
                return httpx.Response(
                    400, json={"error": "invalid_grant", "error_description": "Token revoked"}
                )
            self.refreshes += 1
            self.access = f"ya-fake-access-{self.refreshes + 1}"
            return httpx.Response(200, json={"access_token": self.access, "expires_in": 3600})
        if host == "nominatim.openstreetmap.org":
            q = _fold(req.url.params.get("q", ""))
            hit = next((v for k, v in self.places.items() if k in q or q in k), None)
            return httpx.Response(200, json=[hit] if hit else [])
        if host != "www.googleapis.com":
            return httpx.Response(404)
        if req.headers.get("Authorization") != f"Bearer {self.access}":
            return httpx.Response(401, json={"error": {"code": 401, "message": "Invalid Credentials"}})
        path = unquote(req.url.raw_path.decode().split("?")[0]).removeprefix("/calendar/v3")
        if path == "/users/me/calendarList":
            return httpx.Response(
                200,
                json={"items": [{"id": c["id"], "summary": c["summary"]} for c in self.calendars.values()]},
            )
        if path == "/colors":
            return httpx.Response(200, json={"event": {str(i): {"background": "#000"} for i in range(1, 12)}})
        if path == "/calendars" and req.method == "POST":
            body = json.loads(req.content)
            cid = f"cal{len(self.calendars)}@group.calendar.google.com"
            self.calendars[cid] = {"id": cid, "summary": body["summary"], "events": {}}
            return httpx.Response(200, json={"id": cid, "summary": body["summary"]})
        m = re.match(r"^/calendars/([^/]+)/events(?:/([^/]+))?$", path)
        if not m:
            return httpx.Response(404, json={"error": {"code": 404, "message": "not found"}})
        cid, eid = m.group(1), m.group(2)
        cal = self.calendars.get(cid)
        if cal is None:
            return httpx.Response(404, json={"error": {"code": 404, "message": "calendar not found"}})
        if req.method == "GET" and not eid:
            tmin = datetime.fromisoformat(req.url.params["timeMin"])
            tmax = datetime.fromisoformat(req.url.params["timeMax"])
            q = _fold(req.url.params.get("q", ""))
            items = [
                e
                for e in cal["events"].values()
                if _parse(e["start"]) < tmax
                and _parse(e["end"]) > tmin
                and (not q or q in _fold(e.get("summary", "")))
            ]
            items.sort(key=lambda e: _parse(e["start"]))
            return httpx.Response(200, json={"items": items})
        if req.method == "POST":
            body = json.loads(req.content)
            self._n += 1
            body["id"] = f"new{self._n}"
            body["htmlLink"] = f"https://calendar.google.com/event?eid=new{self._n}"
            cal["events"][body["id"]] = body
            return httpx.Response(200, json=body)
        if req.method == "DELETE" and eid:
            if eid not in cal["events"]:
                return httpx.Response(410, json={"error": {"code": 410, "message": "deleted"}})
            del cal["events"][eid]
            return httpx.Response(204)
        if req.method == "GET" and eid:
            return httpx.Response(200, json=cal["events"][eid])
        return httpx.Response(405)

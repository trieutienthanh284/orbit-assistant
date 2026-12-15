"""Saturn — Lịch trình (spec F4 xem lịch, F5 thêm sự kiện, F6 tự xếp lịch có di chuyển, F9 nhận bản nháp).

Chỉ ghi Google Calendar sau khi người dùng bấm [Xác nhận] trên bản nháp. Mọi sự kiện Orbit ghi có
`extendedProperties.private.orbit = "1"`; Hoàn tác chỉ xoá đúng các sự kiện trong `sch_event_log` của lần ghi đó.
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from orbit.core.blocks import Action, Block, notice_block, text_block
from orbit.core.modules import BotModule, CardAction, IncomingMessage, ModuleContext, TurnContext
from orbit.core.text import fold
from orbit.core.vntime import DOW_NAMES, find_times, fold_keep, parse_event, parse_range

from .gcal import LOCAL_TZ, Calendar, Event, day_bounds, event_body, iso
from .naming import Naming, color_hex, load_rules, split_emoji
from .schemas import (
    CreateDraftIn,
    CreateDraftOut,
    EventExtract,
    FreeWindowsIn,
    FreeWindowsOut,
    ListEventsIn,
    ListEventsOut,
    PlanExtract,
)
from .slots import ceil_to, free_windows, open_intervals, parse_opening_hours, pick_options

UNDO_MINUTES = 10
DEFAULT_DURATION = 60
HISTORY_DAYS = 90


def _parse_dt(s: str) -> datetime:
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return dt.astimezone(LOCAL_TZ) if dt.tzinfo else dt.replace(tzinfo=LOCAL_TZ)


def _hm(dt: datetime) -> str:
    return dt.astimezone(LOCAL_TZ).strftime("%H:%M")


def _day_label(d: date) -> str:
    return f"{DOW_NAMES[d.weekday()]}, {d.strftime('%d/%m')}"


def _short_place(s: str | None) -> str:
    return (s or "").split(",")[0].strip() or "nơi hẹn"


class Bot(BotModule):
    async def setup(self, ctx: ModuleContext) -> None:
        await super().setup(ctx)
        self.naming = Naming(load_rules(ctx.config_dir))
        self.cal = Calendar(ctx.google)
        self.now = lambda: datetime.now(LOCAL_TZ)
        self._bg: set[asyncio.Task[Any]] = set()
        bus = ctx.bus
        bus.register(
            "schedule.list_events",
            "schedule",
            self._cap_list_events,
            input_model=ListEventsIn,
            output_model=ListEventsOut,
        )
        bus.register(
            "schedule.free_windows",
            "schedule",
            self._cap_free_windows,
            input_model=FreeWindowsIn,
            output_model=FreeWindowsOut,
        )
        bus.register(
            "schedule.create_event_draft",
            "schedule",
            self._cap_create_draft,
            input_model=CreateDraftIn,
            output_model=CreateDraftOut,
        )
        bus.subscribe("google.connected", self._on_connected)
        bus.subscribe("app.started", self._on_started)

    # ================= tiện ích =================
    @property
    def db(self) -> Any:
        return self.ctx.db

    def _stamp(self) -> str:
        return self.now().astimezone(UTC).isoformat(timespec="seconds")

    def _spawn(self, coro: Any) -> None:
        t = asyncio.create_task(coro)
        self._bg.add(t)
        t.add_done_callback(self._bg.discard)

    async def _kv_get(self, key: str, default: Any = None) -> Any:
        row = await self.db.fetch_one("SELECT value_json FROM sch_kv WHERE key = :k", {"k": key})
        return json.loads(row["value_json"]) if row and row["value_json"] is not None else default

    async def _kv_set(self, key: str, value: Any) -> None:
        await self.db.execute(
            "INSERT INTO sch_kv (key, value_json) VALUES (:k, :v) ON CONFLICT(key) DO UPDATE SET value_json = :v",
            {"k": key, "v": json.dumps(value, ensure_ascii=False)},
        )

    async def _prefs(self) -> dict[str, Any]:
        p = await self.ctx.profile.get(
            ["schedule.reminder_minutes", "schedule.allowed_window", "home.lat", "home.lon", "home.address"]
        )
        return {
            "reminder": int(p.get("schedule.reminder_minutes") or 60),
            "allowed": str(p.get("schedule.allowed_window") or "00:00-23:59"),
            "home": (p["home.lat"], p["home.lon"]) if p.get("home.lat") is not None else None,
        }

    async def _target_calendar(self) -> tuple[str, str]:
        """(calendar_id, tên) nơi ghi sự kiện: lịch chính, hoặc lịch phụ "Orbit Test" khi đang ở chế độ thử."""
        if await self._kv_get("write_target") == "test":
            cid = await self._kv_get("test_calendar_id")
            if cid:
                return cid, self._test_name()
        return "primary", "Lịch chính"

    def _test_name(self) -> str:
        return str(self.ctx.config.get("test_calendar_name") or "Orbit Test")

    def _not_connected(self) -> Block:
        return notice_block(
            self.manifest.id,
            "Saturn chưa kết nối được Google Calendar. Làm theo Phụ lục B (tạo `secrets/google_client_secret.json`)"
            ", rồi nhắn **@terra đăng nhập google**.",
            "warning",
            "Chưa kết nối Google Calendar",
        )

    # ================= khởi động / kết nối =================
    async def _on_started(self, _e: str, _d: dict[str, Any]) -> None:
        if self.ctx.google.connected:
            self._spawn(self._after_connect())

    async def _on_connected(self, _e: str, _d: dict[str, Any]) -> None:
        self._spawn(self._after_connect())

    async def _after_connect(self) -> None:
        try:
            await self._ensure_test_calendar()
            await self._check_colors()
        except Exception as e:  # mạng / quyền — không chặn Saturn
            self.ctx.log.warning("sau khi kết nối Google: %s", e)

    async def _ensure_test_calendar(self) -> str | None:
        """Lịch phụ "Orbit Test" (người dùng đã đồng ý): tạo một lần, lưu id."""
        if self.ctx.config.get("create_test_calendar", True) is False:
            return None
        cid = await self._kv_get("test_calendar_id")
        cals = await self.cal.calendar_list()
        if cid and any(c.get("id") == cid for c in cals):
            return cid
        name = self._test_name()
        for c in cals:
            if c.get("summary") == name:
                await self._kv_set("test_calendar_id", c["id"])
                return str(c["id"])
        created = await self.cal.create_calendar(name)
        await self._kv_set("test_calendar_id", created["id"])
        self.ctx.log.info("đã tạo lịch phụ %s", name)
        return str(created["id"])

    async def _check_colors(self) -> None:
        colors = (await self.cal.colors()).get("event", {})
        used = {str(c.get("color_id")) for c in self.naming.categories.values() if c.get("color_id")}
        missing = sorted(used - set(colors))
        if missing:
            self.ctx.log.warning("colorId không có trên Calendar: %s", missing)
        await self._kv_set("colors_checked", {"missing": missing})

    # ================= đọc lịch =================
    async def _events(self, start: datetime, end: datetime, *, holidays: bool = True) -> list[Event]:
        evs = await self.cal.events("primary", start, end)
        test_id = await self._kv_get("test_calendar_id")
        if test_id and await self._kv_get("write_target") == "test":
            evs += await self.cal.events(test_id, start, end)
        if holidays:
            try:
                hid = await self._kv_get("holiday_calendar_id")
                if not hid:
                    hid = await self.cal.holiday_calendar_id()
                    await self._kv_set("holiday_calendar_id", hid)
                evs += await self.cal.events(hid, start, end, holiday=True)
            except Exception as e:  # lịch ngày lễ là phụ
                self.ctx.log.info("không đọc được lịch ngày lễ: %s", e)
        return sorted(evs, key=lambda e: (e.start, e.end))

    @staticmethod
    def _conflicts(evs: list[Event]) -> set[str]:
        busy = [e for e in evs if e.busy]
        bad: set[str] = set()
        for i, a in enumerate(busy):
            for b in busy[i + 1 :]:
                if b.start >= a.end:
                    break
                if a.start < b.end and b.start < a.end:
                    bad.update({a.id, b.id})
        return bad

    def _event_row(self, e: Event, conflicts: set[str]) -> dict[str, Any]:
        return {
            "id": e.id,
            "title": e.title,
            "start": iso(e.start),
            "end": iso(e.end),
            "all_day": e.all_day,
            "location": e.location,
            "color": "#9AA0A6" if e.holiday else color_hex(e.color_id),
            "holiday": e.holiday,
            "free": e.transparent and not e.all_day,
            "conflict": e.id in conflicts,
            "orbit": e.orbit,
        }

    async def _event_list_block(self, d0: date, d1: date, title: str) -> Block:
        start, _ = day_bounds(d0)
        _, end = day_bounds(d1)
        evs = await self._events(start, end)
        conflicts = self._conflicts(evs)
        days = []
        d = d0
        while d <= d1:
            ds, de = day_bounds(d)
            items = [self._event_row(e, conflicts) for e in evs if e.start < de and e.end > ds]
            days.append({"date": iso(ds), "events": items})
            d += timedelta(days=1)
        n = sum(1 for e in evs if not e.holiday)
        block = Block(
            type="event_list",
            owner_module=self.manifest.id,
            data={
                "title": title,
                "days": days,
                "empty_text": "Trống lịch.",
                "summary": f"{n} sự kiện" + (f", {len(conflicts)} trùng giờ ⚠" if conflicts else ""),
            },
        )
        return block

    # ================= capability =================
    async def _cap_list_events(self, p: ListEventsIn) -> ListEventsOut:
        evs = await self._events(_parse_dt(p.start), _parse_dt(p.end), holidays=p.include_holidays)
        return ListEventsOut(
            events=[{**e.to_dict(), "color": "#9AA0A6" if e.holiday else color_hex(e.color_id)} for e in evs]
        )

    async def _cap_free_windows(self, p: FreeWindowsIn) -> FreeWindowsOut:
        prefs = await self._prefs()
        start, end = _parse_dt(p.start), _parse_dt(p.end)
        evs = await self._events(start, end, holidays=False)
        wins = free_windows(
            evs,
            start,
            end,
            allowed=p.allowed_window or prefs["allowed"],
            min_minutes=p.min_minutes,
            now=self.now(),
        )
        return FreeWindowsOut(windows=[w.to_dict() for w in wins])

    async def _cap_create_draft(self, p: CreateDraftIn) -> CreateDraftOut:
        """F9: module khác nhờ Saturn đăng bản nháp (dưới tên Saturn) — có thời gian đi/về."""
        start, end = _parse_dt(p.start), _parse_dt(p.end)
        named = self.naming.apply(p.category, p.title)
        desc = "\n".join(x for x in [p.description, p.source_link] if x) or None
        main = self._ev(named, start, end, p.location, desc)
        events = [main]
        travel_note = None
        if p.location:
            dest = (p.lat, p.lon) if p.lat is not None and p.lon is not None else None
            legs = await self._travel_legs(p.location, start, end, back=p.category != "stay", dest=dest)
            if legs:
                go, back, rough = legs
                place = _short_place(p.location)
                events = [
                    self._travel_ev(f"Nhà → {place}", start - timedelta(minutes=go), start),
                    main,
                ]
                if back:
                    events.append(self._travel_ev(f"{place} → Nhà", end, end + timedelta(minutes=back)))
                travel_note = {"minutes": go, "back_minutes": back, "rough": rough}
        draft_id = await self._save_draft(
            p.room_id, p.task_id, "plan", {"events": events, "origin": p.requester}
        )
        block = await self._draft_block(draft_id, events, travel=travel_note)
        msg = None
        if self.ctx.post:
            msg = await self.ctx.post(p.room_id, [block], task_id=None)
        return CreateDraftOut(draft_id=draft_id, message_id=(msg or {}).get("id"))

    # ================= tin nhắn =================
    async def on_message(self, msg: IncomingMessage, turn: TurnContext) -> list[Block]:
        from orbit.core.router import MENTION_RE

        raw = MENTION_RE.sub("", msg.text).strip()
        t = fold(raw)
        if re.search(r"\b(dung|ghi vao|chuyen sang) lich (thu|phu|test)\b|\borbit test\b", t):
            return [await self._set_target("test")]
        if re.search(r"\b(dung|ghi vao|chuyen sang|ve) lich chinh\b", t):
            return [await self._set_target("primary")]
        if not self.ctx.google.connected:
            return [self._not_connected()]
        state = turn.state or {}
        today = self.now().date()
        try:
            if state.get("stage") == "need_time":
                return await self._continue_need_time(raw, state, turn)
            if state.get("stage") == "plan_need":
                from orbit.core.vntime import find_duration

                partial = dict(state.get("partial") or {})
                minutes, _ = find_duration(fold_keep(raw))
                if not minutes:
                    await turn.ask("Bao lâu? Ví dụ: 2 tiếng, 90 phút.", ["1 tiếng", "2 tiếng", "3 tiếng"])
                    return []
                partial["duration_min"] = minutes
                await turn.set_state({})
                return await self._plan_options(
                    partial, date.fromisoformat(partial["d0"]), date.fromisoformat(partial["d1"]), turn
                )
            if re.search(r"\bxep\b", t) and not re.search(r"\b(xem|co gi)\b", t):
                return await self._plan(raw, turn)
            if re.search(r"\b(gio trong|thoi gian ranh|luc nao ranh|khi nao ranh|ranh luc nao|tim gio)\b", t):
                return [await self._free_block(raw, today)]
            is_add = re.search(r"\b(them|tao|dat|ghi|nhac|hen|len lich|add)\b", t) is not None
            start, _, _ = find_times(fold_keep(raw))
            is_view = re.search(r"\b(lich|xem|co gi|ban gi|ranh khong)\b", t) is not None
            if is_add or (start is not None and not is_view):
                return await self._add(raw, turn)
            if is_view or re.search(r"\b(hom nay|ngay mai|tuan|thu \d|chu nhat|cuoi tuan)\b", t):
                d0, d1, label = parse_range(raw, today)
                return [await self._event_list_block(d0, d1, label)]
        except Exception as e:
            from orbit.core.google_auth import GoogleApiError, GoogleAuthRequired

            if isinstance(e, GoogleAuthRequired):
                return [self._not_connected()]
            if isinstance(e, GoogleApiError):
                return [notice_block(self.manifest.id, f"Google Calendar báo lỗi: {e}", "error")]
            raise
        await turn.ask(
            "Bạn muốn xem lịch hay thêm sự kiện?",
            ["Lịch hôm nay", "Lịch tuần này", "Tìm giờ trống"],
        )
        return []

    async def _set_target(self, target: str) -> Block:
        if target == "test":
            if not self.ctx.google.connected:
                return self._not_connected()
            cid = await self._ensure_test_calendar()
            if not cid:
                return notice_block(self.manifest.id, "Lịch thử đang tắt trong cấu hình.", "warning")
            await self._kv_set("write_target", "test")
            return notice_block(
                self.manifest.id,
                f'Từ giờ Saturn ghi vào lịch phụ **{self._test_name()}** (để thử). Nhắn "dùng lịch chính" để quay lại.',
                "info",
            )
        await self._kv_set("write_target", "primary")
        return notice_block(self.manifest.id, "Từ giờ Saturn ghi vào **lịch chính**.", "info")

    async def _free_block(self, raw: str, today: date) -> Block:
        t = fold(raw)
        if re.search(r"\b(hom nay|ngay mai|mai|thu|chu nhat|cn|\d{1,2}/\d{1,2})\b", t):
            d0, d1, _ = parse_range(raw, today)
        else:
            d0, d1 = today, today + timedelta(days=6)
        prefs = await self._prefs()
        s, _ = day_bounds(d0)
        _, e = day_bounds(d1)
        evs = await self._events(s, e, holidays=False)
        wins = free_windows(evs, s, e, allowed=prefs["allowed"], min_minutes=30, now=self.now())
        if not wins:
            return text_block(self.manifest.id, "Không còn khoảng trống ≥ 30 phút trong khoảng này.")
        lines = []
        cur = None
        for w in wins[:20]:
            if w.start.date() != cur:
                cur = w.start.date()
                lines.append(f"\n**{_day_label(cur)}**")
            h, m = divmod(w.minutes, 60)
            dur = (f"{h} giờ " if h else "") + (f"{m} phút" if m else "")
            lines.append(
                f"- {_hm(w.start)}–{_hm(w.end) if w.end.time() != time(0) else '24:00'} ({dur.strip()})"
            )
        return text_block(self.manifest.id, "Giờ trống:" + "\n".join(lines))

    # ================= F5: thêm sự kiện =================
    async def _extract(self, raw: str, turn: TurnContext) -> dict[str, Any]:
        today = self.now().date()
        rule = parse_event(raw, today).to_dict()
        if self.ctx.llm is not None and self.ctx.llm.available:
            try:
                res = await self.ctx.llm.generate(
                    module_id=self.manifest.id,
                    purpose="extract_event",
                    system=(
                        "Trích xuất sự kiện lịch từ câu tiếng Việt. Hôm nay là "
                        f"{_day_label(today)} {today.isoformat()} (giờ Việt Nam). Chỉ điền trường có trong câu."
                    ),
                    contents=[{"role": "user", "text": raw}],
                    schema=EventExtract,
                    task_id=turn.task_id,
                )
                data: EventExtract = res.data
                out = data.model_dump()
                for k in ("date", "start", "end", "duration_min", "location"):
                    out[k] = out.get(k) or rule.get(k)
                return out
            except Exception as e:
                self.ctx.log.info("Gemini trích xuất lỗi → dùng luật: %s", e)
        rule["category"] = None
        return rule

    async def _add(self, raw: str, turn: TurnContext) -> list[Block]:
        ex = await self._extract(raw, turn)
        if not ex.get("start"):
            await turn.set_state({"stage": "need_time", "partial": ex})
            await turn.ask(
                f"**{ex.get('title_raw') or 'Sự kiện'}** bắt đầu lúc mấy giờ?", ["08:00", "14:00", "19:00"]
            )
            return []
        return await self._build_event(ex, turn)

    async def _continue_need_time(self, raw: str, state: dict[str, Any], turn: TurnContext) -> list[Block]:
        partial = dict(state.get("partial") or {})
        st, en, _ = find_times(fold_keep(raw))
        if st is None:
            await turn.ask("Mình chưa hiểu giờ. Ví dụ: 19:30 hoặc 7h tối.", ["08:00", "14:00", "19:00"])
            return []
        partial["start"] = st.strftime("%H:%M")
        if en:
            partial["end"] = en.strftime("%H:%M")
        await turn.set_state({})
        return await self._build_event(partial, turn)

    async def _category_for(self, ex: dict[str, Any]) -> dict[str, Any]:
        title_raw = ex.get("title_raw") or "Sự kiện"
        cat = ex.get("category")
        if not cat or cat == "other":
            cat = self.naming.guess_category(title_raw)
        if cat and cat != "other":
            return self.naming.apply(cat, title_raw)
        learned = await self._learn_from_history(title_raw)
        if learned:
            return learned
        out = self.naming.apply("other", title_raw)
        out["category_options"] = self.naming.options()
        return out

    async def _learn_from_history(self, title_raw: str) -> dict[str, Any] | None:
        """Nhóm mới: tìm sự kiện tiêu đề tương tự trong 90 ngày → dùng lại emoji + màu (spec mục 7)."""
        _, plain = split_emoji(title_raw)
        words = fold(plain).split()
        if not words:
            return None
        q = " ".join(plain.split()[:2])
        now = self.now()
        try:
            past = await self.cal.events(
                "primary", now - timedelta(days=HISTORY_DAYS), now + timedelta(days=1), q=q
            )
        except Exception:
            return None
        key = " ".join(words[:2])
        for e in sorted(past, key=lambda e: e.start, reverse=True):
            emoji, etitle = split_emoji(e.title)
            if key and key in fold(etitle):
                title = f"{emoji} {plain}".strip() if emoji else plain
                return {
                    "title": title,
                    "color_id": e.color_id,
                    "color_name": "theo sự kiện cũ",
                    "color": color_hex(e.color_id),
                    "category": "learned",
                    "label": f"Theo “{e.title}”",
                    "learned_from": e.title,
                }
        return None

    async def _build_event(self, ex: dict[str, Any], turn: TurnContext) -> list[Block]:
        now = self.now()
        day = date.fromisoformat(ex["date"]) if ex.get("date") else now.date()
        st = time.fromisoformat(ex["start"])
        start = datetime.combine(day, st, tzinfo=LOCAL_TZ)
        if not ex.get("date") and start < now:
            start += timedelta(days=1)
        if ex.get("end"):
            end = datetime.combine(start.date(), time.fromisoformat(ex["end"]), tzinfo=LOCAL_TZ)
            if end <= start:
                end += timedelta(days=1)
        else:
            end = start + timedelta(minutes=int(ex.get("duration_min") or DEFAULT_DURATION))
        named = await self._category_for(ex)
        location = ex.get("location") or named.get("location")
        main = self._ev(named, start, end, location, ex.get("description"), recurrence=ex.get("recurrence"))
        travel = None
        if location:
            legs = await self._travel_legs(location, start, end, back=False)
            if legs:
                travel = {"minutes": legs[0], "rough": legs[2]}
        payload = {"events": [main], "travel": travel, "category_options": named.get("category_options")}
        conflicts = await self._busy_overlaps(start, end)
        if conflicts:
            draft_id = await self._save_draft(turn.room_id, turn.task_id, "conflict", payload)
            return [self._conflict_block(draft_id, main, conflicts)]
        draft_id = await self._save_draft(turn.room_id, turn.task_id, "event", payload)
        return [
            await self._draft_block(draft_id, [main], travel=travel, options=named.get("category_options"))
        ]

    def _ev(
        self,
        named: dict[str, Any],
        start: datetime,
        end: datetime,
        location: str | None,
        description: str | None = None,
        *,
        recurrence: str | None = None,
    ) -> dict[str, Any]:
        return {
            "title": named["title"],
            "start": iso(start),
            "end": iso(end),
            "location": location,
            "description": description,
            "color_id": named.get("color_id"),
            "color": named.get("color"),
            "color_name": named.get("color_name"),
            "category": named.get("category"),
            "recurrence": recurrence,
        }

    def _travel_ev(self, label: str, start: datetime, end: datetime) -> dict[str, Any]:
        named = self.naming.apply("travel", label)
        return {**self._ev(named, start, end, None), "travel": True}

    async def _busy_overlaps(self, start: datetime, end: datetime) -> list[Event]:
        evs = await self._events(start - timedelta(hours=12), end + timedelta(hours=12), holidays=False)
        return [e for e in evs if e.busy and e.start < end and e.end > start]

    def _conflict_block(self, draft_id: str, main: dict[str, Any], conflicts: list[Event]) -> Block:
        return Block(
            type="conflict_warning",
            owner_module=self.manifest.id,
            data={
                "draft_id": draft_id,
                "message": "Sự kiện mới",
                "new_event": {"title": main["title"], "start": main["start"], "end": main["end"]},
                "conflicts": [
                    {
                        "title": e.title,
                        "start": iso(e.start),
                        "end": iso(e.end),
                        "color": color_hex(e.color_id),
                    }
                    for e in conflicts
                ],
            },
            actions=[
                Action(id="force", label="Vẫn tạo", style="primary", payload={"draft_id": draft_id}),
                Action(id="other_time", label="Chọn giờ khác", payload={"draft_id": draft_id}),
                Action(id="cancel", label="Huỷ", payload={"draft_id": draft_id}),
            ],
        )

    async def _draft_block(
        self,
        draft_id: str,
        events: list[dict[str, Any]],
        *,
        travel: dict[str, Any] | None = None,
        options: list[dict[str, str]] | None = None,
    ) -> Block:
        prefs = await self._prefs()
        cal_id, cal_name = await self._target_calendar()
        main = next((e for e in events if not e.get("travel")), events[0])
        data: dict[str, Any] = {
            "draft_id": draft_id,
            "title": main["title"],
            "start": main["start"],
            "end": main["end"],
            "location": main.get("location"),
            "description": main.get("description"),
            "color": main.get("color"),
            "color_name": main.get("color_name"),
            "category": main.get("category"),
            "reminder_minutes": prefs["reminder"],
            "calendar": cal_name,
        }
        if travel:
            data["travel"] = travel
        if options:
            data["category_options"] = options
        if len(events) > 1:
            data["events"] = events
        actions = [
            Action(id="confirm", label="Xác nhận", style="primary", payload={"draft_id": draft_id}),
            Action(id="cancel", label="Huỷ", payload={"draft_id": draft_id}),
        ]
        return Block(type="event_draft", owner_module=self.manifest.id, data=data, actions=actions)

    # ================= F6: tự xếp lịch =================
    async def _plan(self, raw: str, turn: TurnContext) -> list[Block]:
        today = self.now().date()
        rule = parse_event(raw, today)
        ex: dict[str, Any] = {
            "activity": re.sub(
                r"(?i)^(xếp|sắp xếp)\s+(cho\s+)?(tôi|mình|em)?\s*(lịch\s+)?", "", rule.title_raw
            ).strip(),
            "duration_min": rule.duration_min,
            "location": rule.location,
        }
        t = fold(raw)
        if re.search(r"\b(tuan|cuoi tuan|ngay toi)\b", t) or rule.day:
            d0, d1, _ = parse_range(raw, today)
        else:
            d0, d1 = today, today + timedelta(days=6)
        if self.ctx.llm is not None and self.ctx.llm.available:
            try:
                res = await self.ctx.llm.generate(
                    module_id=self.manifest.id,
                    purpose="extract_plan",
                    system=f"Trích xuất yêu cầu xếp lịch. Hôm nay {today.isoformat()} (giờ Việt Nam).",
                    contents=[{"role": "user", "text": raw}],
                    schema=PlanExtract,
                    task_id=turn.task_id,
                )
                pe: PlanExtract = res.data
                ex["activity"] = pe.activity or ex["activity"]
                ex["duration_min"] = pe.duration_min or ex["duration_min"]
                ex["location"] = pe.location or ex["location"]
                if pe.date_from:
                    d0 = date.fromisoformat(pe.date_from)
                if pe.date_to:
                    d1 = date.fromisoformat(pe.date_to)
            except Exception as e:
                self.ctx.log.info("Gemini trích xuất lỗi → dùng luật: %s", e)
        if not ex["duration_min"]:
            await turn.ask(
                f"**{ex['activity'] or 'Việc này'}** cần bao lâu?", ["1 tiếng", "2 tiếng", "3 tiếng"]
            )
            await turn.set_state(
                {"stage": "plan_need", "partial": {**ex, "d0": d0.isoformat(), "d1": d1.isoformat()}}
            )
            return []
        return await self._plan_options(ex, d0, d1, turn)

    async def _plan_options(self, ex: dict[str, Any], d0: date, d1: date, turn: TurnContext) -> list[Block]:
        prefs = await self._prefs()
        if prefs["home"] is None:
            return [
                notice_block(
                    self.manifest.id,
                    "Cần địa chỉ nhà để tính đường đi. Nhắn **@terra tôi chuyển nhà đến <địa chỉ>**.",
                    "warning",
                )
            ]
        place = None
        if ex.get("location"):
            res = await self.ctx.bus.request("geo.geocode", {"query": ex["location"]})
            place = res[0] if res else None
            if place is None:
                return [
                    notice_block(
                        self.manifest.id,
                        f"Không tìm thấy “{ex['location']}” trên bản đồ. Ghi rõ hơn (số nhà, đường, quận) nhé.",
                        "warning",
                    )
                ]
        dur = int(ex["duration_min"])
        oh = parse_opening_hours(place.get("opening_hours") if place else None)
        start, _ = day_bounds(d0)
        _, end = day_bounds(d1)
        evs = await self._events(start, end, holidays=False)
        wins = free_windows(evs, start, end, allowed=prefs["allowed"], min_minutes=dur, now=self.now())
        dest = (place["lat"], place["lon"]) if place else prefs["home"]
        cands: list[dict[str, Any]] = []
        for w in wins:
            origin, o_name = await self._endpoint(w.prev, prefs["home"])
            back_to, b_name = await self._endpoint(w.next, prefs["home"])
            before = await self._route(origin, dest, w.start) if place else 0
            for o_s, o_e in open_intervals(oh, w.start.date()):
                s = ceil_to(max(w.start + timedelta(minutes=before), o_s), 5)
                e = s + timedelta(minutes=dur)
                if e > o_e or e > w.end:
                    continue
                after = await self._route(dest, back_to, e) if place else 0
                if e + timedelta(minutes=after) <= w.end:
                    cands.append(
                        {"start": s, "end": e, "before": before, "after": after, "from": o_name, "to": b_name}
                    )
                    break
            if len(cands) >= 12:
                break
        chosen = pick_options(cands, 3)
        if not chosen:
            return [
                notice_block(
                    self.manifest.id,
                    "Không tìm được khung giờ đủ chỗ (kể cả đường đi) trong khoảng này.",
                    "warning",
                )
            ]
        note = None if oh is not None or not place else "chưa rõ giờ mở cửa"
        options = []
        for i, c in enumerate(chosen):
            bits = []
            if c["from"] != "Nhà":
                bits.append(f"đi từ {c['from']}")
            if c["to"] != "Nhà":
                bits.append(f"sau đó tới {c['to']}")
            if note:
                bits.append(note)
            options.append(
                {
                    "id": f"o{i + 1}",
                    "start": iso(c["start"]),
                    "end": iso(c["end"]),
                    "travel_before": c["before"] or None,
                    "travel_after": c["after"] or None,
                    "note": " · ".join(bits) or None,
                }
            )
        payload = {
            "activity": ex.get("activity") or "Việc riêng",
            "location": ex.get("location"),
            "place_name": _short_place(ex.get("location")),
            "options": [
                {**o, "from": c["from"], "to": c["to"]} for o, c in zip(options, chosen, strict=True)
            ],
        }
        draft_id = await self._save_draft(turn.room_id, turn.task_id, "slots", payload)
        named = self._named_activity(payload["activity"])
        return [
            Block(
                type="slot_options",
                owner_module=self.manifest.id,
                data={"draft_id": draft_id, "title": f"Chọn giờ: {named['title']}", "options": options},
                actions=[
                    Action(id="choose", label="Chọn", style="primary", payload={"draft_id": draft_id}),
                    Action(id="cancel", label="Huỷ", payload={"draft_id": draft_id}),
                ],
            )
        ]

    def _named_activity(self, activity: str) -> dict[str, Any]:
        cat = self.naming.guess_category(activity) or "other"
        return self.naming.apply(cat, activity)

    async def _endpoint(self, ev: Event | None, home: tuple[float, float]) -> tuple[tuple[float, float], str]:
        if ev is None or not ev.location:
            return home, "Nhà"
        try:
            res = await self.ctx.bus.request("geo.geocode", {"query": ev.location})
        except Exception:
            res = None
        if res:
            return (res[0]["lat"], res[0]["lon"]), _short_place(ev.location)
        return home, "Nhà"

    async def _route(self, a: tuple[float, float], b: tuple[float, float], depart: datetime) -> int:
        if a == b:
            return 0
        r = await self.ctx.bus.request(
            "geo.route", {"origin": list(a), "dest": list(b), "depart_at": iso(depart)}
        )
        return int(r["minutes"])

    async def _travel_legs(
        self,
        location: str,
        start: datetime,
        end: datetime,
        *,
        back: bool,
        dest: tuple[float, float] | None = None,
    ) -> tuple[int, int, bool] | None:
        prefs = await self._prefs()
        if prefs["home"] is None:
            return None
        try:
            if dest is None:
                res = await self.ctx.bus.request("geo.geocode", {"query": location})
                if not res:
                    return None
                dest = (res[0]["lat"], res[0]["lon"])
            r1 = await self.ctx.bus.request(
                "geo.route",
                {
                    "origin": list(prefs["home"]),
                    "dest": list(dest),
                    "depart_at": iso(start - timedelta(minutes=30)),
                },
            )
            go = int(r1["minutes"])
            r2 = None
            if back:
                r2 = await self.ctx.bus.request(
                    "geo.route", {"origin": list(dest), "dest": list(prefs["home"]), "depart_at": iso(end)}
                )
            return go, int(r2["minutes"]) if r2 else 0, bool(r1.get("rough"))
        except Exception as e:
            self.ctx.log.info("không tính được đường đi: %s", e)
            return None

    # ================= bản nháp =================
    async def _save_draft(self, room_id: str, task_id: str | None, kind: str, payload: dict[str, Any]) -> str:
        draft_id = "d_" + uuid.uuid4().hex[:12]
        await self.db.execute(
            "INSERT INTO sch_drafts (id, room_id, task_id, kind, payload_json, status, created_at)"
            " VALUES (:i, :r, :t, :k, :p, 'open', :c)",
            {
                "i": draft_id,
                "r": room_id,
                "t": task_id,
                "k": kind,
                "p": json.dumps(payload, ensure_ascii=False),
                "c": self._stamp(),
            },
        )
        return draft_id

    async def _load_draft(self, draft_id: str) -> dict[str, Any] | None:
        row = await self.db.fetch_one("SELECT * FROM sch_drafts WHERE id = :i", {"i": draft_id})
        if not row:
            return None
        return {**row, "payload": json.loads(row["payload_json"])}

    async def _set_draft(
        self, draft_id: str, *, status: str | None = None, payload: dict[str, Any] | None = None
    ) -> None:
        if status:
            await self.db.execute(
                "UPDATE sch_drafts SET status = :s WHERE id = :i", {"s": status, "i": draft_id}
            )
        if payload is not None:
            await self.db.execute(
                "UPDATE sch_drafts SET payload_json = :p WHERE id = :i",
                {"p": json.dumps(payload, ensure_ascii=False), "i": draft_id},
            )

    # ================= nút trên card =================
    async def on_action(self, action: CardAction, turn: TurnContext) -> list[Block]:
        p = action.payload
        if action.action_id == "undo":
            return await self._undo(action, turn)
        draft = await self._load_draft(str(p.get("draft_id", "")))
        if draft is None:
            return [notice_block(self.manifest.id, "Bản nháp này không còn.", "warning")]
        if draft["status"] != "open":
            return [notice_block(self.manifest.id, "Bản nháp này đã được xử lý.", "info")]
        pay = draft["payload"]
        aid = action.action_id
        if aid == "cancel":
            await self._set_draft(draft["id"], status="cancelled")
            await turn.update_card(action.message_id, action.block_id, state="cancelled", actions=[])
            await turn.close_task("Đã huỷ bản nháp", reason="cancelled")
            return []
        if aid == "set_category":
            named = self.naming.apply(str(p.get("category")), pay["events"][0]["title"])
            ev = pay["events"][0]
            pay["events"][0] = {
                **ev,
                **{k: named[k] for k in ("title", "color_id", "color", "color_name", "category")},
            }
            pay["category_options"] = None
            await self._set_draft(draft["id"], payload=pay)
            block = await self._draft_block(draft["id"], pay["events"], travel=pay.get("travel"))
            await turn.update_card(
                action.message_id,
                action.block_id,
                data={**block.data, "category_options": None},
                actions=[a.model_dump() for a in block.actions],
            )
            return []
        if aid == "force":
            await self._set_draft(draft["id"], status="resolved")
            await turn.update_card(action.message_id, action.block_id, state="resolved", actions=[])
            new_id = await self._save_draft(draft["room_id"], draft["task_id"], "event", pay)
            return [
                await self._draft_block(
                    new_id, pay["events"], travel=pay.get("travel"), options=pay.get("category_options")
                )
            ]
        if aid == "other_time":
            await self._set_draft(draft["id"], status="resolved")
            await turn.update_card(action.message_id, action.block_id, state="resolved", actions=[])
            return await self._other_times(pay, draft, turn)
        if aid == "choose":
            return await self._choose(action, draft, turn)
        if aid == "confirm":
            return await self._confirm(action, draft, turn)
        return []

    async def _other_times(
        self, pay: dict[str, Any], draft: dict[str, Any], turn: TurnContext
    ) -> list[Block]:
        ev = pay["events"][0]
        start, end = _parse_dt(ev["start"]), _parse_dt(ev["end"])
        dur = int((end - start).total_seconds() // 60)
        prefs = await self._prefs()
        s0, _ = day_bounds(start.date())
        e0 = s0 + timedelta(days=3)
        evs = await self._events(s0, e0, holidays=False)
        wins = free_windows(evs, s0, e0, allowed=prefs["allowed"], min_minutes=dur, now=self.now())
        cands = []
        for w in wins:
            s = ceil_to(w.start, 15)
            if s + timedelta(minutes=dur) <= w.end:
                cands.append({"start": s, "end": s + timedelta(minutes=dur)})
        chosen = sorted(cands, key=lambda c: abs((c["start"] - start).total_seconds()))[:3]
        chosen.sort(key=lambda c: c["start"])
        if not chosen:
            return [
                notice_block(self.manifest.id, "Không có khung trống phù hợp trong 3 ngày tới.", "warning")
            ]
        options = [
            {"id": f"o{i + 1}", "start": iso(c["start"]), "end": iso(c["end"])} for i, c in enumerate(chosen)
        ]
        new_id = await self._save_draft(
            draft["room_id"], draft["task_id"], "slots", {"retime": pay, "options": options}
        )
        return [
            Block(
                type="slot_options",
                owner_module=self.manifest.id,
                data={"draft_id": new_id, "title": f"Giờ khác cho {ev['title']}", "options": options},
                actions=[
                    Action(id="choose", label="Chọn", style="primary", payload={"draft_id": new_id}),
                    Action(id="cancel", label="Huỷ", payload={"draft_id": new_id}),
                ],
            )
        ]

    async def _choose(self, action: CardAction, draft: dict[str, Any], turn: TurnContext) -> list[Block]:
        pay = draft["payload"]
        opt = next((o for o in pay["options"] if o["id"] == action.payload.get("option_id")), None)
        if opt is None:
            return [notice_block(self.manifest.id, "Chọn một phương án trong danh sách.", "warning")]
        await self._set_draft(draft["id"], status="resolved")
        await turn.update_card(
            action.message_id, action.block_id, state="chosen", data={"chosen_id": opt["id"]}, actions=[]
        )
        start, end = _parse_dt(opt["start"]), _parse_dt(opt["end"])
        if "retime" in pay:  # chọn giờ khác cho sự kiện F5
            ev = {**pay["retime"]["events"][0], "start": iso(start), "end": iso(end)}
            new_pay = {**pay["retime"], "events": [ev]}
            new_id = await self._save_draft(draft["room_id"], draft["task_id"], "event", new_pay)
            return [await self._draft_block(new_id, [ev], travel=new_pay.get("travel"))]
        named = self._named_activity(pay["activity"])
        main = self._ev(named, start, end, pay.get("location"))
        events = [main]
        if opt.get("travel_before"):
            events.insert(
                0,
                self._travel_ev(
                    f"{opt['from']} → {pay['place_name']}",
                    start - timedelta(minutes=int(opt["travel_before"])),
                    start,
                ),
            )
        if opt.get("travel_after"):
            events.append(
                self._travel_ev(
                    f"{pay['place_name']} → {opt['to']}",
                    end,
                    end + timedelta(minutes=int(opt["travel_after"])),
                )
            )
        new_id = await self._save_draft(draft["room_id"], draft["task_id"], "plan", {"events": events})
        return [await self._draft_block(new_id, events)]

    async def _confirm(self, action: CardAction, draft: dict[str, Any], turn: TurnContext) -> list[Block]:
        pay = draft["payload"]
        events = [dict(e) for e in pay["events"]]
        fields = action.payload.get("fields") or {}
        if fields:  # người dùng sửa trên bản nháp (sự kiện chính)
            idx = next((i for i, e in enumerate(events) if not e.get("travel")), 0)
            main = events[idx]
            for k in ("title", "location", "description"):
                if k in fields and fields[k] is not None:
                    main[k] = (
                        str(fields[k]).strip() or None if k != "title" else str(fields[k]).strip() or main[k]
                    )
            for k in ("start", "end"):
                if fields.get(k):
                    main[k] = iso(_parse_dt(str(fields[k])))
            if _parse_dt(main["end"]) <= _parse_dt(main["start"]):
                return [notice_block(self.manifest.id, "Giờ kết thúc phải sau giờ bắt đầu.", "warning")]
        prefs = await self._prefs()
        cal_id, cal_name = await self._target_calendar()
        batch_id = "b_" + uuid.uuid4().hex[:12]
        created: list[dict[str, Any]] = []
        try:
            for e in events:
                body = event_body(
                    title=e["title"],
                    start=_parse_dt(e["start"]),
                    end=_parse_dt(e["end"]),
                    color_id=e.get("color_id"),
                    reminder_minutes=prefs["reminder"] if not e.get("travel") else 0,
                    location=e.get("location"),
                    description=e.get("description"),
                    task_id=draft["task_id"] or turn.task_id,
                    recurrence=e.get("recurrence"),
                )
                res = await self.cal.insert(cal_id, body)
                created.append({**e, "gcal_id": res["id"], "html_link": res.get("htmlLink")})
                await self._log(res["id"], cal_id, "created", e, draft["task_id"], batch_id)
        except Exception as ex:
            for c in created:  # ghi dở → xoá phần đã ghi để không để lại rác
                try:
                    await self.cal.delete(cal_id, c["gcal_id"])
                    await self._log(c["gcal_id"], cal_id, "deleted", c, draft["task_id"], batch_id)
                except Exception:
                    pass
            return [notice_block(self.manifest.id, f"Ghi lịch thất bại: {ex}", "error")]
        await self._set_draft(draft["id"], status="confirmed")
        await turn.update_card(action.message_id, action.block_id, state="confirmed", actions=[])
        main = next((c for c in created if not c.get("travel")), created[0])
        await self.ctx.bus.publish(
            "schedule.event_created", {"batch_id": batch_id, "titles": [c["title"] for c in created]}
        )
        block = Block(
            type="event_created",
            owner_module=self.manifest.id,
            data={
                "title": main["title"],
                "start": main["start"],
                "end": main["end"],
                "html_link": main.get("html_link"),
                "calendar": cal_name,
                "batch_id": batch_id,
                "undo_until": iso(self.now() + timedelta(minutes=UNDO_MINUTES)),
                **(
                    {"events": [{k: c[k] for k in ("title", "start", "end")} for c in created]}
                    if len(created) > 1
                    else {}
                ),
            },
            actions=[Action(id="undo", label="Hoàn tác", payload={"batch_id": batch_id})],
        )
        when = f"{_day_label(_parse_dt(main['start']).date())} {_hm(_parse_dt(main['start']))}"
        await turn.close_task(f"Đã ghi “{main['title']}” — {when}", reason="done")
        if self.ctx.post:  # đăng sau khi đóng task → card còn hiện (nút Hoàn tác dùng được)
            await self.ctx.post(turn.room_id, [block])
            return []
        return [block]

    async def _log(
        self, gid: str, cal_id: str, act: str, e: dict[str, Any], task_id: str | None, batch_id: str
    ) -> None:
        await self.db.execute(
            "INSERT INTO sch_event_log (gcal_event_id, calendar_id, action, title, start_at, end_at, color_id,"
            " task_id, batch_id, created_at) VALUES (:g, :c, :a, :t, :s, :e, :co, :tk, :b, :at)",
            {
                "g": gid,
                "c": cal_id,
                "a": act,
                "t": e.get("title"),
                "s": _parse_dt(e["start"]).astimezone().isoformat(timespec="seconds")
                if e.get("start")
                else None,
                "e": _parse_dt(e["end"]).astimezone().isoformat(timespec="seconds") if e.get("end") else None,
                "co": e.get("color_id"),
                "tk": task_id,
                "b": batch_id,
                "at": self._stamp(),
            },
        )

    async def _undo(self, action: CardAction, turn: TurnContext) -> list[Block]:
        batch_id = str(action.payload.get("batch_id", ""))
        rows = await self.db.fetch_all(
            "SELECT * FROM sch_event_log WHERE batch_id = :b AND action = 'created'", {"b": batch_id}
        )
        if not rows:
            return [notice_block(self.manifest.id, "Không tìm thấy sự kiện để hoàn tác.", "warning")]
        done = await self.db.fetch_one(
            "SELECT 1 AS x FROM sch_event_log WHERE batch_id = :b AND action IN ('undone', 'deleted')",
            {"b": batch_id},
        )
        if done:
            return [notice_block(self.manifest.id, "Đã hoàn tác rồi.", "info")]
        created_at = datetime.fromisoformat(rows[0]["created_at"])
        if self.now() - created_at > timedelta(minutes=UNDO_MINUTES):
            await turn.update_card(action.message_id, action.block_id, state="expired", actions=[])
            return [
                notice_block(
                    self.manifest.id,
                    f"Đã quá {UNDO_MINUTES} phút nên không hoàn tác được nữa — xoá trực tiếp trên Google Calendar nhé.",
                    "warning",
                )
            ]
        for r in rows:
            await self.cal.delete(r["calendar_id"], r["gcal_event_id"])
            await self.db.execute(
                "INSERT INTO sch_event_log (gcal_event_id, calendar_id, action, title, start_at, end_at, color_id,"
                " task_id, batch_id, created_at) VALUES (:g, :c, 'undone', :t, :s, :e, :co, :tk, :b, :at)",
                {
                    "g": r["gcal_event_id"],
                    "c": r["calendar_id"],
                    "t": r["title"],
                    "s": r["start_at"],
                    "e": r["end_at"],
                    "co": r["color_id"],
                    "tk": r["task_id"],
                    "b": batch_id,
                    "at": self._stamp(),
                },
            )
        await turn.update_card(action.message_id, action.block_id, state="undone", actions=[])
        n = len(rows)
        return [
            notice_block(self.manifest.id, f"Đã hoàn tác: xoá {n} sự kiện khỏi Google Calendar.", "success")
        ]

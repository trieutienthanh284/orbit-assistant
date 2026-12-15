"""Venus — tra suất chiếu phim (F7) và nhờ Saturn thêm vào lịch (F9).

Nguồn: Moveek (chính) qua Source Gateway; MoMo dự phòng (đang `blocked`, xem docs/sources/momo.md).
Gemini (nếu có) chỉ trích tham số; lọc, khớp tên, khoảng cách, sắp xếp, định dạng đều do code.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from orbit.core.blocks import Action, Block, BlockMeta, SourceRef, notice_block, text_block
from orbit.core.geo import haversine_km
from orbit.core.modules import BotModule, CardAction, IncomingMessage, ModuleContext, TurnContext
from orbit.core.sources import SourceError

from .logic import Query, dedupe, in_window, match_movie, norm, parse_query, same_movie, sort_items
from .schemas import CinemaExtract
from .sources import momo, moveek

LOCAL_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
PAGE = 12
DEFAULT_RUNTIME = 120
DOW = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
STOP_KINDS = {"not_approved", "denied", "revoked"}


def _utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Bot(BotModule):
    async def setup(self, ctx: ModuleContext) -> None:
        await super().setup(ctx)
        self.now = lambda: datetime.now(LOCAL_TZ)
        cfg = ctx.config or {}
        self.area = str(cfg.get("area") or "Hà Nội")
        self.radius_km = float(cfg.get("near_me_radius_km") or 2.5)
        self.max_cinemas = int(cfg.get("max_cinemas") or 8)
        self.source_order = list(cfg.get("sources") or ["moveek", "momo"])
        if ctx.sources is not None:
            await moveek.register(ctx.sources)
            await momo.register(ctx.sources)

    @property
    def db(self) -> Any:
        return self.ctx.db

    # ================= tin nhắn =================
    async def on_message(self, msg: IncomingMessage, turn: TurnContext) -> list[Block]:
        now = self.now()
        q = await self._extract(msg.text, now, turn)
        kw = {"room_id": turn.room_id, "task_id": turn.task_id}
        try:
            titles = [m["title"] for m in (await moveek.fetch_now_showing(self.ctx.sources, **kw)).data]
        except SourceError as e:
            if e.kind in STOP_KINDS:
                return [self._not_allowed(e)]
            titles = []
        # Gemini đưa tên phim → khớp với danh sách đang chiếu; không có → tìm tên phim ngay trong câu
        movie = (match_movie(q.movie, titles) or q.movie) if q.movie else match_movie(msg.text, titles)
        q.movie = movie
        origin, origin_label = await self._origin(q)
        try:
            items, refs = await self._collect(q, origin, kw)
        except SourceError as e:
            if e.kind in STOP_KINDS:
                return [self._not_allowed(e)]
            return await self._fallback(q, e, kw)
        if not items and movie and titles and not any(same_movie(movie, t) for t in titles):
            sample = ", ".join(titles[:6])
            return [
                text_block(
                    self.manifest.id,
                    f"Mình không thấy phim **{movie}** trong danh sách đang chiếu. Một số phim đang chiếu: {sample}.",
                )
            ]
        qid = await self._save_query(turn.room_id, q, items)
        return [self._list_block(qid, q, items, 0, refs, origin_label)]

    async def _extract(self, raw: str, now: datetime, turn: TurnContext) -> Query:
        q = parse_query(raw, now)
        llm = self.ctx.llm
        if llm is not None and getattr(llm, "available", False):
            try:
                res = await llm.generate(
                    module_id=self.manifest.id,
                    purpose="extract_showtime_query",
                    system=(
                        "Trích tham số tra suất chiếu phim từ câu tiếng Việt. Hôm nay là "
                        f"{DOW[now.weekday()]} {now.date().isoformat()} (giờ Việt Nam). "
                        "Chỉ điền trường có trong câu; không đoán tên phim."
                    ),
                    contents=[{"role": "user", "text": raw}],
                    schema=CinemaExtract,
                    task_id=turn.task_id,
                )
                x: CinemaExtract = res.data
                if x.date:
                    q.day = datetime.fromisoformat(x.date).date()
                if x.time_from:
                    q.time_from = time.fromisoformat(x.time_from)
                if x.time_to:
                    q.time_to = time.fromisoformat(x.time_to)
                if q.day == now.date() and q.time_from < now.time():
                    q.time_from = now.time().replace(second=0, microsecond=0)
                q.movie = x.movie or None
                q.location_text = x.location_text or q.location_text
                q.near_me = x.near_me or q.near_me
            except Exception as e:
                self.ctx.log.info("Gemini trích tham số lỗi → dùng luật: %s", e)
        return q

    async def _origin(self, q: Query) -> tuple[tuple[float, float] | None, str | None]:
        if q.location_text:
            try:
                res = await self.ctx.bus.request("geo.geocode", {"query": q.location_text})
                if res:
                    return (res[0]["lat"], res[0]["lon"]), q.location_text
            except Exception as e:
                self.ctx.log.info("không geocode được điểm gốc: %s", e)
            q.notes.append(f"Không tìm thấy vị trí “{q.location_text}” — tính khoảng cách từ nhà.")
        p = await self.ctx.profile.get(["home.lat", "home.lon"]) if self.ctx.profile else {}
        if p.get("home.lat") is not None:
            return (float(p["home.lat"]), float(p["home.lon"])), "nhà"
        if q.near_me:
            q.notes.append("Chưa có địa chỉ nhà nên không lọc được “gần tôi” — đang xem toàn khu vực.")
        return None, None

    # ================= lấy dữ liệu =================
    async def _cinemas(self, kw: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        res = await moveek.fetch_region(self.ctx.sources, norm(self.area), **kw)
        rows = res.data
        stamp = _utc()
        for c in rows:
            cid = f"moveek:{c['source_ref']}"
            old = await self.db.fetch_one("SELECT address FROM cin_cinemas WHERE id = :id", {"id": cid})
            await self.db.execute(
                "INSERT OR REPLACE INTO cin_cinemas (id, chain, name, slug, address, lat, lon, area, "
                "source_refs_json, updated_at) VALUES (:id, :chain, :name, :slug, :address, :lat, :lon, :area, "
                ":refs, :t)",
                {
                    "id": cid,
                    "chain": c.get("chain"),
                    "name": c["name"],
                    "slug": c["slug"],
                    "address": (old or {}).get("address"),
                    "lat": c.get("lat"),
                    "lon": c.get("lon"),
                    "area": self.area,
                    "refs": json.dumps({"moveek": c["source_ref"]}),
                    "t": stamp,
                },
            )
        return rows, res.source_ref()

    async def _collect(
        self, q: Query, origin: tuple[float, float] | None, kw: dict[str, Any]
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        cinemas, region_ref = await self._cinemas(kw)
        for c in cinemas:
            c["distance_km"] = (
                round(haversine_km(origin[0], origin[1], c["lat"], c["lon"]), 1)
                if origin and c.get("lat") is not None
                else None
            )
        if q.near_me and origin:
            cinemas = [
                c for c in cinemas if c["distance_km"] is not None and c["distance_km"] <= self.radius_km
            ]
        cinemas.sort(key=lambda c: (c["distance_km"] is None, c["distance_km"] or 0, c["name"]))
        cinemas = cinemas[: self.max_cinemas]
        refs = [region_ref]
        items: list[dict[str, Any]] = []
        day = q.day.isoformat()
        failures = 0
        for c in cinemas:
            try:
                res = await moveek.fetch_cinema(self.ctx.sources, c["slug"], day, **kw)
            except SourceError as e:
                if e.kind in STOP_KINDS:
                    raise
                failures += 1
                continue
            page = res.data
            if page.get("address"):
                await self.db.execute(
                    "UPDATE cin_cinemas SET address = :a WHERE id = :id",
                    {"a": page["address"], "id": f"moveek:{c['source_ref']}"},
                )
            refs.append(res.source_ref())
            for st in page["showtimes"]:
                if st["past"] or (q.movie and not same_movie(st["movie"], q.movie)):
                    continue
                start = datetime.fromisoformat(st["start"]).astimezone(LOCAL_TZ)
                if not in_window(start, q):
                    continue
                fmt, lang = moveek.split_format(st.get("format_label"), st.get("format_code"))
                runtime = st.get("runtime_min")
                items.append(
                    {
                        "movie": st["movie"],
                        "start": start.isoformat(),
                        "end": (start + timedelta(minutes=runtime)).isoformat() if runtime else None,
                        "runtime_min": runtime,
                        "age_rating": st.get("age_rating"),
                        "format": fmt,
                        "language": lang,
                        "price_vnd": None,
                        "seats_left": None,
                        "cinema": c["name"],
                        "cinema_id": f"moveek:{c['source_ref']}",
                        "address": page.get("address"),
                        "lat": c.get("lat"),
                        "lon": c.get("lon"),
                        "distance_km": c["distance_km"],
                        "booking_url": moveek.booking_url(st, c["slug"]),
                        "reference": st.get("reference"),
                        "sell": st.get("sell"),
                        "source": moveek.NAME,
                    }
                )
        if cinemas and failures == len(cinemas):
            raise SourceError(moveek.SOURCE_ID, "unknown", "không đọc được trang rạp nào")
        sellable = [i["reference"] for i in items if i.get("sell") == "moveek"]
        if sellable:
            try:
                prices = await moveek.fetch_prices(self.ctx.sources, sellable, **kw)
                for i in items:
                    i["price_vnd"] = prices.get(i.get("reference") or "")
            except SourceError as e:
                self.ctx.log.info("không lấy được giá: %s", e)
        items = sort_items(dedupe(items))
        await self._cache_showtimes(items)
        return items, refs

    async def _cache_showtimes(self, items: list[dict[str, Any]]) -> None:
        stamp = _utc()
        for i in items:
            mid = "moveek:" + norm(i["movie"]).replace(" ", "-")
            await self.db.execute(
                "INSERT OR REPLACE INTO cin_movies (id, title, title_norm, runtime_min, age_rating, "
                "source_refs_json, updated_at) VALUES (:id, :t, :n, :r, :a, '{}', :u)",
                {
                    "id": mid,
                    "t": i["movie"],
                    "n": norm(i["movie"]),
                    "r": i.get("runtime_min"),
                    "a": i.get("age_rating"),
                    "u": stamp,
                },
            )
            await self.db.execute(
                "INSERT OR REPLACE INTO cin_showtimes (id, movie_id, cinema_id, start_at, end_at, format, language, "
                "price_vnd, seats_left, booking_url, source_id, fetched_at) VALUES (:id, :m, :c, :s, :e, :f, :l, "
                ":p, NULL, :b, 'moveek', :u)",
                {
                    "id": i.get("reference") or uuid.uuid4().hex,
                    "m": mid,
                    "c": i["cinema_id"],
                    "s": datetime.fromisoformat(i["start"]).astimezone(UTC).isoformat(),
                    "e": datetime.fromisoformat(i["end"]).astimezone(UTC).isoformat()
                    if i.get("end")
                    else None,
                    "f": i.get("format"),
                    "l": i.get("language"),
                    "p": i.get("price_vnd"),
                    "b": i.get("booking_url"),
                    "u": stamp,
                },
            )
        cutoff = (datetime.now(UTC) - timedelta(days=2)).isoformat()
        await self.db.execute("DELETE FROM cin_showtimes WHERE start_at < :c", {"c": cutoff})

    async def _fallback(self, q: Query, err: SourceError, kw: dict[str, Any]) -> list[Block]:
        """Moveek hỏng → thử nguồn dự phòng theo thứ tự config. MoMo hiện bị chặn bot → báo rõ, không vượt."""
        tried = []
        for sid in self.source_order:
            if sid == moveek.SOURCE_ID:
                continue
            if sid == momo.SOURCE_ID:
                tried.append(momo.NAME)
                if await momo.showtimes(self.ctx.sources, query=q.to_dict(), **kw):
                    break  # (chưa có trường hợp này — MoMo đang blocked)
        extra = f" Nguồn dự phòng ({', '.join(tried)}) hiện không truy cập được." if tried else ""
        return [
            notice_block(
                self.manifest.id,
                f"Không lấy được lịch chiếu từ Moveek ({err.kind}).{extra} Terra đã ghi nhận lỗi nguồn — "
                "bạn thử lại sau ít phút nhé.",
                level="warning",
                title="Nguồn lịch chiếu đang lỗi",
            )
        ]

    def _not_allowed(self, e: SourceError) -> Block:
        return notice_block(
            self.manifest.id,
            "Mình cần được duyệt truy cập **Moveek** để lấy suất chiếu. Bạn duyệt ở card Terra gửi "
            "hoặc trong phòng Terra → Nguồn dữ liệu, rồi hỏi lại nhé.",
            level="warning",
            title="Chưa được phép dùng nguồn",
        )

    # ================= card =================
    async def _save_query(self, room_id: str, q: Query, items: list[dict[str, Any]]) -> str:
        qid = uuid.uuid4().hex[:12]
        await self.db.execute(
            "INSERT INTO cin_queries (id, room_id, items_json, created_at) VALUES (:id, :r, :j, :t)",
            {"id": qid, "r": room_id, "j": json.dumps({"query": q.to_dict(), "items": items}), "t": _utc()},
        )
        return qid

    def _subtitle(self, q: Query, origin_label: str | None) -> str:
        today = self.now().date()
        if q.day == today:
            d = "hôm nay"
        elif q.day == today + timedelta(days=1):
            d = "ngày mai"
        else:
            d = f"{DOW[q.day.weekday()]}, {q.day.strftime('%d/%m')}"
        parts = [d]
        if q.time_from > time(0, 0) or q.time_to < time(23, 59):
            parts.append(f"{q.time_from.strftime('%H:%M')}–{q.time_to.strftime('%H:%M')}")
        if q.near_me and origin_label:
            parts.append(f"trong {self.radius_km:g} km quanh {origin_label}".replace(".", ","))
        elif origin_label:
            parts.append(f"gần {origin_label} nhất")
        return " · ".join(parts)

    def _list_block(
        self,
        qid: str,
        q: Query,
        items: list[dict[str, Any]],
        offset: int,
        refs: list[dict[str, Any]],
        origin_label: str | None,
    ) -> Block:
        page = items[offset : offset + PAGE]
        shown = [{k: v for k, v in it.items() if k not in ("reference", "sell", "lat", "lon")} for it in page]
        actions = [
            Action(
                id="add_to_calendar",
                label="📅 Thêm vào lịch",
                payload={"query_id": qid, "offset": offset},
                style="primary",
            )
        ]
        if offset + PAGE < len(items):
            actions.append(
                Action(id="more", label="Xem thêm suất", payload={"query_id": qid, "offset": offset + PAGE})
            )
        seen: dict[str, dict[str, Any]] = {}
        for r in refs:
            seen.setdefault(r["name"], r)
        data: dict[str, Any] = {
            "title": q.movie or "Suất chiếu",
            "subtitle": self._subtitle(q, origin_label),
            "items": shown,
            "total": len(items),
            "offset": offset,
        }
        if q.notes:
            data["note"] = " ".join(q.notes)
        return Block(
            type="showtime_list",
            owner_module=self.manifest.id,
            data=data,
            actions=actions,
            meta=BlockMeta(
                sources=[
                    SourceRef(**{"name": r["name"], "url": None, "fetched_at": r["fetched_at"]})
                    for r in seen.values()
                ]
            ),
        )

    async def _load_query(self, qid: str) -> dict[str, Any] | None:
        row = await self.db.fetch_one("SELECT * FROM cin_queries WHERE id = :id", {"id": qid})
        return json.loads(row["items_json"]) if row else None

    # ================= nút trên card =================
    async def on_action(self, action: CardAction, turn: TurnContext) -> list[Block]:
        p = action.payload
        saved = await self._load_query(str(p.get("query_id") or ""))
        if saved is None:
            return [
                notice_block(self.manifest.id, "Kết quả này đã cũ — bạn hỏi lại Venus nhé.", level="warning")
            ]
        items = saved["items"]
        if action.action_id == "more":
            qd = saved["query"]
            q = Query(
                day=datetime.fromisoformat(qd["day"]).date(),
                time_from=time.fromisoformat(qd["time_from"]),
                time_to=time.fromisoformat(qd["time_to"]),
                movie=qd.get("movie"),
                near_me=qd.get("near_me", False),
            )
            refs = [{"name": moveek.NAME, "fetched_at": _utc()}]
            return [self._list_block(str(p["query_id"]), q, items, int(p.get("offset") or 0), refs, None)]
        if action.action_id == "add_to_calendar":
            idx = int(p.get("offset") or 0) + int(p.get("item_index") or 0)
            if not 0 <= idx < len(items):
                return [notice_block(self.manifest.id, "Không tìm thấy suất đã chọn.", level="warning")]
            return await self._add_to_calendar(items[idx], turn)
        return []

    async def _add_to_calendar(self, it: dict[str, Any], turn: TurnContext) -> list[Block]:
        start = datetime.fromisoformat(it["start"])
        end = (
            datetime.fromisoformat(it["end"]) if it.get("end") else start + timedelta(minutes=DEFAULT_RUNTIME)
        )
        location = it["cinema"] + (f", {it['address']}" if it.get("address") else "")
        desc = " · ".join(x for x in (it.get("format"), it.get("language")) if x) or None
        payload = {
            "room_id": turn.room_id,
            "category": "movie",
            "title": it["movie"],
            "start": start.isoformat(),
            "end": end.isoformat(),
            "location": location,
            "lat": it.get("lat"),
            "lon": it.get("lon"),
            "source_link": it.get("booking_url"),
            "description": desc,
            "requester": self.manifest.id,
        }
        try:
            await self.ctx.bus.request("schedule.create_event_draft", payload)
        except Exception as e:
            self.ctx.log.info("schedule.create_event_draft lỗi: %s", e)
            return [
                notice_block(
                    self.manifest.id,
                    "Saturn chưa sẵn sàng (có thể chưa kết nối Google Calendar) nên mình chưa thêm vào lịch được.",
                    level="warning",
                )
            ]
        return [
            text_block(
                self.manifest.id,
                f"Mình đã nhờ **Saturn** soạn bản nháp lịch cho suất "
                f"{start.strftime('%H:%M')} — bạn xem và xác nhận ở bản nháp Saturn vừa gửi.",
            )
        ]

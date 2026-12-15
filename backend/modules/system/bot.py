"""Terra — Hệ thống (spec F0, F2, F10).

Hồ sơ & địa chỉ nhà (geocode → `profile_confirm`), duyệt / thu hồi nguồn, thông báo nguồn lỗi, thống kê token,
dọn dẹp lịch sử, kiểm tra cấu hình. Terra KHÔNG tự đổi cấu hình khi chưa có xác nhận của người dùng.
"""

from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from orbit.core.blocks import Action, Block, notice_block, text_block
from orbit.core.conversation import LOBBY_ID
from orbit.core.geo import Place
from orbit.core.modules import BotModule, CardAction, IncomingMessage, ModuleContext, TurnContext
from orbit.core.profile import PROFILE_LABELS
from orbit.core.sources import ERROR_LABELS, SourceError
from orbit.core.text import fold

TERRA_ROOM = "dm:system"
FAILURE_THROTTLE_S = 30 * 60
COORD_RE = re.compile(r"(-?\d{1,2}\.\d{3,})\s*[,; ]\s*(-?\d{1,3}\.\d{3,})")
MOVE_RE = re.compile(
    r"(?:chuyen nha|doi dia chi|dia chi nha(?: moi)?(?: la)?|nha toi o|toi o)\s*(?:den|toi|ve|sang|la|:)?\s*(.+)$"
)
RADIUS_RE = re.compile(r"ban kinh\s*(phim|rap|phong|khach san)?\s*(?:la\s*)?(\d+(?:[.,]\d+)?)\s*km")
PRECISION_LABEL = {
    "house": "tới số nhà",
    "street": "chỉ tới tên đường",
    "area": "chỉ tới khu vực",
    "manual": "nhập tay",
}

HELP = (
    "Mình là **Terra**. Bạn có thể nhắn:\n"
    "- **kiểm tra hệ thống** — xem cấu hình còn thiếu gì\n"
    "- **tôi chuyển nhà đến** <địa chỉ> — cập nhật địa chỉ nhà\n"
    "- **nguồn** — tình trạng các nguồn dữ liệu · **thu hồi** <nguồn> · **duyệt** <nguồn>\n"
    "- **đặt bán kính phim 3km** / **đặt bán kính phòng 10km**\n"
    "- **token tháng này** · **dọn dẹp lịch sử**"
)


class ProfileGetIn(BaseModel):
    keys: list[str] | None = None


class ProfileSetIn(BaseModel):
    values: dict[str, Any]
    room_id: str = TERRA_ROOM
    reason: str = ""


class SourceCheckIn(BaseModel):
    source_id: str
    room_id: str | None = None


class SourceFailureIn(BaseModel):
    source_id: str
    kind: str
    message: str = ""


class SourceCheckOut(BaseModel):
    source_id: str
    status: str
    health: str
    exists: bool = True
    note: str = Field("", description="Giải thích ngắn")


def _fmt(v: Any) -> str:
    if v is None or v == "":
        return "—"
    if isinstance(v, float):
        return f"{v:.6f}".rstrip("0").rstrip(".")
    return str(v)


class Bot(BotModule):
    async def setup(self, ctx: ModuleContext) -> None:
        await super().setup(ctx)
        self.admin = ctx.admin
        assert self.admin is not None, "Terra cần quyền admin"
        self._failure_seen: dict[tuple[str, str], float] = {}
        bus = ctx.bus
        bus.register("profile.get", "system", self._cap_profile_get, input_model=ProfileGetIn)
        bus.register("profile.set", "system", self._cap_profile_set, input_model=ProfileSetIn)
        bus.register(
            "sources.check",
            "system",
            self._cap_sources_check,
            input_model=SourceCheckIn,
            output_model=SourceCheckOut,
        )
        bus.register(
            "sources.report_failure", "system", self._cap_report_failure, input_model=SourceFailureIn
        )
        bus.subscribe("sources.failed", self._on_source_failed)
        bus.subscribe("app.started", self._on_started)
        bus.subscribe("google.auth_required", self._on_google_auth_required)
        bus.subscribe("google.connected", self._on_google_connected)
        self._login_prompted_at = 0.0
        self.admin.gateway.approval_hook = self._post_approval

    # ---------------- capability ----------------
    async def _cap_profile_get(self, p: ProfileGetIn) -> dict[str, Any]:
        return await self.ctx.profile.get(p.keys)

    async def _cap_profile_set(self, p: ProfileSetIn) -> dict[str, str]:
        """Module khác đề nghị đổi hồ sơ → Terra xin xác nhận, không ghi ngay."""
        current = await self.ctx.profile.get(list(p.values))
        changes = [
            {"key": k, "label": PROFILE_LABELS.get(k, k), "old": current.get(k), "new": v}
            for k, v in p.values.items()
        ]
        await self._post(
            p.room_id, self._profile_confirm("Xác nhận thay đổi hồ sơ", changes, note=p.reason or None)
        )
        return {"status": "pending_confirmation"}

    async def _cap_sources_check(self, p: SourceCheckIn) -> SourceCheckOut:
        row = await self.admin.gateway.get(p.source_id)
        if row is None:
            return SourceCheckOut(
                source_id=p.source_id,
                status="unknown",
                health="unknown",
                exists=False,
                note="nguồn chưa đăng ký",
            )
        if row["status"] == "pending" and p.room_id:
            await self._post_approval(row, p.room_id, row["module_id"])
        return SourceCheckOut(source_id=row["id"], status=row["status"], health=row["health"])

    async def _cap_report_failure(self, p: SourceFailureIn) -> dict[str, str]:
        await self.admin.gateway.report_failure(p.source_id, p.kind, p.message)
        return {"status": "reported"}

    # ---------------- F0: khởi động ----------------
    async def _on_started(self, _event: str, _data: dict[str, Any]) -> None:
        await self._post_checklist_if_changed()
        cal = self.admin.calendar_status()
        if cal["client_secret"] and not cal["token"]:
            # Lần đầu có google_client_secret.json → mở trình duyệt đăng nhập (spec 1.1)
            await self._start_google_login("first")
        profile = await self.ctx.profile.get(["home.address", "home.lat"])
        address = profile.get("home.address")
        prompted = await self.admin.get_internal("terra.home_prompted")
        if address and profile.get("home.lat") is None and prompted != address:
            await self.admin.set_internal("terra.home_prompted", address)
            # chạy nền: geocode cần mạng, không chặn khởi động
            coro = self._geocode_and_confirm(TERRA_ROOM, address, title="Xác nhận địa chỉ nhà")
            spawn = getattr(self.admin, "spawn", None)
            if spawn:
                spawn(coro)
            else:
                await coro

    # ---------------- Google ----------------
    def _google_login_block(self, reason: str) -> Block:
        if reason == "invalid_grant":
            msg = (
                "Phiên đăng nhập Google đã hết hạn hoặc bị thu hồi (`invalid_grant`). Mình đã mở lại trang đăng "
                "nhập trong trình duyệt — chọn tài khoản và bấm **Allow**. Nếu thấy cảnh báo \"Google hasn't "
                'verified this app" thì bấm *Advanced → Go to Orbit*.'
            )
            title, level = "Cần đăng nhập lại Google", "warning"
        else:
            msg = (
                "Đã thấy `google_client_secret.json`. Mình đã mở trang đăng nhập Google trong trình duyệt — chọn "
                "tài khoản và bấm **Allow** để Saturn đọc và ghi lịch. Cảnh báo \"Google hasn't verified this "
                'app" là bình thường với app cá nhân: bấm *Advanced → Go to Orbit*.'
            )
            title, level = "Kết nối Google Calendar", "info"
        block = notice_block(self.manifest.id, msg, level, title)
        block.actions = [Action(id="google_login", label="Mở lại trang đăng nhập", style="secondary")]
        return block

    async def _start_google_login(self, reason: str) -> None:
        now = time.monotonic()
        if now - self._login_prompted_at < 120:
            return
        self._login_prompted_at = now
        await self._post(TERRA_ROOM, self._google_login_block(reason))
        if reason == "invalid_grant":
            await self._post(
                LOBBY_ID,
                notice_block(
                    self.manifest.id,
                    "Saturn tạm không đọc được lịch: cần đăng nhập lại Google (xem phòng Terra).",
                    "warning",
                ),
            )
        spawn = getattr(self.admin, "spawn", None)
        if spawn:
            spawn(self._run_login())
        else:
            await self._run_login()

    async def _run_login(self) -> None:
        ok = await self.admin.google_login()
        if not ok:
            await self._post(
                TERRA_ROOM,
                notice_block(
                    self.manifest.id,
                    'Chưa đăng nhập được Google (đã đóng trình duyệt hoặc từ chối). Nhắn "đăng nhập google" '
                    "để thử lại.",
                    "warning",
                ),
            )

    async def _on_google_auth_required(self, _event: str, d: dict[str, Any]) -> None:
        await self._start_google_login(str(d.get("reason") or "invalid_grant"))

    async def _on_google_connected(self, _event: str, _d: dict[str, Any]) -> None:
        await self._post(
            TERRA_ROOM,
            notice_block(self.manifest.id, "Đã kết nối Google Calendar. Saturn đã sẵn sàng.", "success"),
        )
        await self._post_checklist_if_changed()

    def _checklist(self) -> list[dict[str, Any]]:
        sec = self.admin.secret_status()
        cal = self.admin.calendar_status()
        return [
            {"label": "GEMINI_API_KEY (Mercury hiểu câu không có @, tóm tắt)", "ok": sec["GEMINI_API_KEY"]},
            {"label": "ORS_API_KEY (thời gian di chuyển chính xác)", "ok": sec["ORS_API_KEY"]},
            {
                "label": "NOMINATIM_EMAIL (liên hệ khi tra địa chỉ trên OpenStreetMap)",
                "ok": sec["NOMINATIM_EMAIL"],
            },
            {
                "label": "Google Calendar (secrets/google_client_secret.json + đăng nhập)",
                "ok": bool(cal["client_secret"] and cal["connected"]),
            },
        ]

    async def _post_checklist_if_changed(self) -> None:
        items = self._checklist()
        missing = [i for i in items if not i["ok"]]
        sig = ",".join(i["label"].split(" ")[0] for i in missing)
        if await self.admin.get_internal("terra.checklist_sig") == sig:
            return
        await self.admin.set_internal("terra.checklist_sig", sig)
        if missing:
            await self._post(TERRA_ROOM, self._checklist_block(items))

    def _checklist_block(self, items: list[dict[str, Any]]) -> Block:
        missing = [i for i in items if not i["ok"]]
        if not missing:
            return notice_block(
                self.manifest.id, "Cấu hình đầy đủ. Mọi thứ sẵn sàng.", "success", "Kiểm tra hệ thống"
            )
        block = notice_block(
            self.manifest.id,
            "Điền các khóa còn thiếu vào file `.env` trong thư mục Orbit rồi khởi động lại. App vẫn chạy được, "
            "chỉ các tính năng liên quan bị hạn chế.",
            "warning",
            f"Cấu hình còn thiếu ({len(missing)})",
        )
        block.data["items"] = items
        return block

    # ---------------- tin nhắn ----------------
    async def on_message(self, msg: IncomingMessage, turn: TurnContext) -> list[Block]:
        from orbit.core.router import MENTION_RE

        raw = MENTION_RE.sub("", msg.text).strip()
        t = fold(raw)

        coords = COORD_RE.search(raw)
        awaiting = await self.admin.get_internal("terra.awaiting_coords")
        if coords and (awaiting or "toa do" in t):
            lat, lon = float(coords.group(1)), float(coords.group(2))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                return [
                    notice_block(
                        self.manifest.id, "Tọa độ không hợp lệ. Dán dạng `21.0285, 105.8542`.", "warning"
                    )
                ]
            address = (awaiting or {}).get("address") or (await self.ctx.profile.get(["home.address"]))[
                "home.address"
            ]
            await self.admin.set_internal("terra.awaiting_coords", None)
            place = Place(
                query=address or "",
                display_name=address or "Vị trí nhập tay",
                lat=lat,
                lon=lon,
                precision="manual",
                provider="manual",
            )
            return [await self._address_confirm(place, address or place.display_name, "Xác nhận tọa độ nhà")]

        if t in ("kiem tra he thong", "kiem tra", "he thong", "trang thai", "cau hinh"):
            return [self._checklist_block(self._checklist()), await self._source_status_block()]
        if "dang nhap" in t and ("google" in t or "lich" in t):
            if not self.admin.calendar_status()["client_secret"]:
                return [
                    notice_block(
                        self.manifest.id,
                        "Chưa có `secrets/google_client_secret.json`. Làm theo Phụ lục B trong spec rồi thử lại.",
                        "warning",
                    )
                ]
            self._login_prompted_at = 0.0
            await self._start_google_login("manual")
            return []
        if t in ("nguon", "nguon du lieu", "cac nguon", "xem nguon", "tinh trang nguon"):
            return [await self._source_status_block()]
        m = re.match(r"(thu hoi|tat|duyet|bat)\s+(?:nguon\s+)?(.+)$", t)
        if m:
            return [await self._set_source_cmd(m.group(1), m.group(2), raw)]
        if "token" in t:
            return [await self._token_block()]
        if t.startswith(("don dep", "vacuum")):
            return [self._cleanup_confirm()]
        m = RADIUS_RE.search(t)
        if m:
            key = "room.radius_km" if m.group(1) in ("phong", "khach san") else "cinema.near_me_radius_km"
            value = float(m.group(2).replace(",", "."))
            current = (await self.ctx.profile.get([key]))[key]
            return [
                self._profile_confirm(
                    "Xác nhận thay đổi hồ sơ",
                    [{"key": key, "label": PROFILE_LABELS.get(key, key), "old": current, "new": value}],
                )
            ]
        m = MOVE_RE.search(t)
        if m:
            # lấy địa chỉ từ chuỗi gốc (giữ dấu): cắt theo độ dài phần đã fold tương ứng
            address = raw[len(raw) - len(m.group(1)) :].strip(" .:")
            if len(address) < 4:
                return [notice_block(self.manifest.id, "Bạn gửi giúp mình địa chỉ đầy đủ nhé.", "info")]
            blocks = await self._geocode_blocks(address, title="Xác nhận địa chỉ nhà mới")
            return blocks
        return [text_block(self.manifest.id, HELP)]

    # ---------------- hồ sơ / địa chỉ ----------------
    async def _geocode_blocks(self, address: str, *, title: str) -> list[Block]:
        try:
            places = await self.admin.geo.geocode(address)
        except SourceError as exc:
            await self.admin.set_internal("terra.awaiting_coords", {"address": address})
            return [
                notice_block(
                    self.manifest.id,
                    f"Không tra được địa chỉ ({ERROR_LABELS.get(exc.kind, exc.kind)}). Bạn mở Google Maps, nhấn giữ vị trí "
                    "nhà, copy tọa độ rồi dán vào đây (dạng `21.0285, 105.8542`).",
                    "warning",
                    "Chưa tra được địa chỉ",
                )
            ]
        if not places:
            await self.admin.set_internal("terra.awaiting_coords", {"address": address})
            return [
                notice_block(
                    self.manifest.id,
                    "OpenStreetMap không tìm thấy địa chỉ này (địa chỉ sau sáp nhập 2025 có thể chưa cập nhật). "
                    "Bạn thử ghi rõ phường/xã và tỉnh/thành, hoặc dán tọa độ copy từ Google Maps (dạng `21.0285, 105.8542`).",
                    "warning",
                    "Không tìm thấy địa chỉ",
                )
            ]
        return [await self._address_confirm(places[0], address, title)]

    async def _geocode_and_confirm(self, room_id: str, address: str, *, title: str) -> None:
        for block in await self._geocode_blocks(address, title=title):
            await self._post(room_id, block)

    async def _address_confirm(self, place: Place, address: str, title: str) -> Block:
        current = await self.ctx.profile.get(["home.address", "home.lat", "home.lon", "home.precision"])
        new = {
            "home.address": address,
            "home.lat": round(place.lat, 6),
            "home.lon": round(place.lon, 6),
            "home.precision": place.precision,
        }
        changes = [
            {"key": k, "label": PROFILE_LABELS.get(k, k), "old": current.get(k), "new": v}
            for k, v in new.items()
        ]
        note = None
        if place.precision in ("street", "area"):
            note = f"Kết quả {PRECISION_LABEL[place.precision]} — nên kiểm tra trên bản đồ hoặc nhập tọa độ thủ công."
        return self._profile_confirm(
            title,
            changes,
            place=place.to_dict()
            | {"precision_label": PRECISION_LABEL.get(place.precision, place.precision)},
            note=note,
            manual=True,
        )

    def _profile_confirm(
        self,
        title: str,
        changes: list[dict[str, Any]],
        *,
        place: dict[str, Any] | None = None,
        note: str | None = None,
        manual: bool = False,
    ) -> Block:
        actions = [
            Action(
                id="confirm",
                label="Xác nhận",
                style="primary",
                payload={"values": {c["key"]: c["new"] for c in changes}},
            )
        ]
        if manual:
            address = next((c["new"] for c in changes if c["key"] == "home.address"), None)
            actions.append(
                Action(id="manual_coords", label="Nhập tọa độ thủ công", payload={"address": address})
            )
        actions.append(Action(id="cancel", label="Huỷ", style="secondary"))
        data: dict[str, Any] = {
            "title": title,
            "changes": [{**c, "old": _fmt(c["old"]), "new": _fmt(c["new"])} for c in changes],
        }
        if place:
            data["place"] = place
        if note:
            data["note"] = note
        return Block(type="profile_confirm", owner_module=self.manifest.id, data=data, actions=actions)

    # ---------------- nguồn ----------------
    async def _post_approval(self, row: dict[str, Any], room_id: str, requester: str | None) -> None:
        bots = {b["module_id"]: b["name"] for b in (self.ctx.directory() if self.ctx.directory else [])}
        who = bots.get(requester or row["module_id"], requester or row["module_id"])
        block = Block(
            type="approval_request",
            owner_module=self.manifest.id,
            data={
                "source_id": row["id"],
                "name": row["name"],
                "domain": urlparse(row["base_url"]).netloc or row["base_url"],
                "url": row["base_url"],
                "purpose": row["purpose"] or "",
                "requester": who,
                "summary": f"Xin duyệt nguồn {row['name']} cho {who}",
            },
            actions=[
                Action(id="approve", label="Duyệt", style="primary", payload={"source_id": row["id"]}),
                Action(id="deny", label="Từ chối", style="danger", payload={"source_id": row["id"]}),
            ],
        )
        await self._post(room_id, block)

    async def _on_source_failed(self, _event: str, d: dict[str, Any]) -> None:
        key = (d["source_id"], d["kind"])
        now = time.monotonic()
        if now - self._failure_seen.get(key, -1e9) < FAILURE_THROTTLE_S:
            return
        self._failure_seen[key] = now
        label = ERROR_LABELS.get(d["kind"], d["kind"])
        detail = f" ({d['message']})" if d.get("message") else ""
        last_ok = d.get("last_ok_at")
        fix_file = (
            f"modules/{d['module_id']}/sources/{d['source_id']}.py"
            if d["module_id"] != "core"
            else "orbit/core/geo.py"
        )
        message = f"Nguồn **{d['name']}** đang lỗi: *{label}*{detail}."
        message += f" Lần ổn gần nhất: {last_ok}." if last_ok else " Chưa có lần lấy thành công."
        message += f" File cần sửa: `{fix_file}`."
        block = notice_block(self.manifest.id, message, "error", f"⚠️ Nguồn {d['name']} đang lỗi")
        block.data.update(
            {
                "source_id": d["source_id"],
                "kind": d["kind"],
                "kind_label": label,
                "fix_file": fix_file,
                "last_ok_at": last_ok,
                "summary": f"Nguồn {d['name']} lỗi: {label}",
            }
        )
        block.actions = [
            Action(
                id="open_url",
                label="Mở trang",
                style="link",
                payload={"url": d.get("target") or d["base_url"]},
            ),
            Action(id="retry_source", label="Thử lại", payload={"source_id": d["source_id"]}),
            Action(
                id="disable_source",
                label="Tạm tắt nguồn",
                style="danger",
                payload={"source_id": d["source_id"]},
            ),
        ]
        for room in (LOBBY_ID, TERRA_ROOM):
            await self._post(
                room, block.model_copy(deep=True, update={"id": f"{block.id}_{room.replace(':', '_')}"})
            )

    async def _source_status_block(self) -> Block:
        rows = await self.admin.gateway.list()
        items = [
            {
                "id": r["id"],
                "name": r["name"],
                "module_id": r["module_id"],
                "status": r["status"],
                "health": r["health"],
                "last_ok_at": r["last_ok_at"],
                "last_error_kind": r["last_error_kind"],
                "last_error_label": ERROR_LABELS.get(r["last_error_kind"] or "", None),
                "url": r["base_url"],
            }
            for r in rows
        ]
        return Block(
            type="source_status",
            owner_module=self.manifest.id,
            data={"items": items, "summary": f"Tình trạng {len(items)} nguồn"},
        )

    async def _set_source_cmd(self, verb: str, name: str, raw: str) -> Block:
        row = await self.admin.gateway.find(name)
        if row is None:
            names = ", ".join(r["name"] for r in await self.admin.gateway.list()) or "chưa có nguồn nào"
            return notice_block(
                self.manifest.id, f"Không thấy nguồn “{name}”. Các nguồn: {names}.", "warning"
            )
        status = "approved" if verb in ("duyet", "bat") else "revoked"
        await self.admin.gateway.set_status(row["id"], status)
        word = "Đã duyệt" if status == "approved" else "Đã thu hồi"
        return notice_block(self.manifest.id, f"{word} nguồn **{row['name']}**.", "success")

    # ---------------- token / dọn dẹp ----------------
    async def _token_block(self) -> Block:
        u = await self.admin.usage_month()
        if not u["calls"]:
            return text_block(self.manifest.id, f"Tháng {u['month']} chưa dùng token Gemini nào.")
        lines = [
            f"**Token tháng {u['month']}:** {u['calls']} lần gọi · vào {u['input_tokens']:,} · ra {u['output_tokens']:,}".replace(
                ",", "."
            )
        ]
        for r in u["rows"]:
            lines.append(
                f"- {r['module_id']} · `{r['model']}`: {r['calls']} lần, {r['input_tokens'] + r['output_tokens']:,} token".replace(
                    ",", "."
                )
            )
        block = text_block(self.manifest.id, "\n".join(lines))
        block.data["summary"] = f"Token tháng {u['month']}: {u['calls']} lần gọi"
        return block

    def _cleanup_confirm(self) -> Block:
        block = notice_block(
            self.manifest.id,
            "Nén các tin nhắn của task đã đóng hơn 90 ngày, xoá cache hết hạn và chạy `VACUUM` để thu gọn file dữ liệu. "
            "Nội dung vẫn mở lại được.",
            "info",
            "Dọn dẹp lịch sử?",
        )
        block.actions = [
            Action(id="cleanup_confirm", label="Dọn dẹp", style="primary"),
            Action(id="cancel", label="Huỷ"),
        ]
        return block

    # ---------------- nút trên card ----------------
    async def on_action(self, action: CardAction, turn: TurnContext) -> list[Block]:
        p = action.payload
        done = {"actions": []}
        if action.action_id == "google_login":
            if not self.admin.calendar_status()["client_secret"]:
                return [
                    notice_block(
                        self.manifest.id,
                        "Chưa có `secrets/google_client_secret.json` (Phụ lục B).",
                        "warning",
                    )
                ]
            self._login_prompted_at = 0.0
            spawn = getattr(self.admin, "spawn", None)
            if spawn:
                spawn(self._run_login())
            return [text_block(self.manifest.id, "Đã mở trang đăng nhập Google trong trình duyệt.")]
        if action.action_id in ("approve", "deny"):
            status = "approved" if action.action_id == "approve" else "denied"
            try:
                await self.admin.gateway.set_status(p["source_id"], status)
            except SourceError:
                return [notice_block(self.manifest.id, "Nguồn này không còn tồn tại.", "warning")]
            await turn.update_card(action.message_id, action.block_id, state=status, **done)
            return []
        if action.action_id == "confirm":
            values = dict(p.get("values") or {})
            await self.admin.set_profile(values, by="terra")
            await self.admin.set_internal("terra.awaiting_coords", None)
            await turn.update_card(action.message_id, action.block_id, state="confirmed", **done)
            labels = ", ".join(PROFILE_LABELS.get(k, k) for k in values)
            await turn.close_task(summary=f"Đã cập nhật hồ sơ: {labels}"[:200], reason="done")
            return [notice_block(self.manifest.id, f"Đã lưu: {labels}.", "success")]
        if action.action_id == "manual_coords":
            await self.admin.set_internal("terra.awaiting_coords", {"address": p.get("address")})
            await turn.update_card(action.message_id, action.block_id, state="manual", **done)
            return [
                text_block(
                    self.manifest.id,
                    "Bạn mở Google Maps, nhấn giữ vị trí nhà, copy tọa độ rồi dán vào đây "
                    "(dạng `21.0285, 105.8542`).",
                )
            ]
        if action.action_id == "cancel":
            await turn.update_card(action.message_id, action.block_id, state="cancelled", **done)
            return []
        if action.action_id == "cleanup_confirm":
            await turn.update_card(action.message_id, action.block_id, state="confirmed", **done)
            r = await self.admin.cleanup()
            return [
                notice_block(
                    self.manifest.id,
                    f"Đã nén {r['compressed']} tin, xoá {r['cache_removed']} mục cache hết hạn, đã VACUUM.",
                    "success",
                )
            ]
        if action.action_id == "disable_source":
            await self.admin.gateway.set_status(p["source_id"], "revoked")
            await turn.update_card(action.message_id, action.block_id, state="disabled", **done)
            return [
                notice_block(
                    self.manifest.id, "Đã tạm tắt nguồn. Nhắn “duyệt <tên nguồn>” để bật lại.", "info"
                )
            ]
        if action.action_id == "retry_source":
            row = await self.admin.gateway.get(p["source_id"])
            if row is None:
                return []
            try:
                await self.admin.gateway.fetch(row["id"], row["base_url"], parse=lambda r: None)
            except SourceError as exc:
                return [
                    notice_block(
                        self.manifest.id, f"Vẫn lỗi: {ERROR_LABELS.get(exc.kind, exc.kind)}.", "error"
                    )
                ]
            await turn.update_card(action.message_id, action.block_id, state="resolved", **done)
            return [notice_block(self.manifest.id, f"Nguồn **{row['name']}** đã hoạt động lại.", "success")]
        return []

    async def _post(self, room_id: str, block: Block) -> None:
        assert self.ctx.post is not None
        await self.ctx.post(room_id, [block])

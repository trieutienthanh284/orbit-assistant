"""Source Gateway (spec F2, mục 11): cổng duy nhất để app truy cập web bên ngoài.

Duyệt nguồn → rate limit theo domain → cache theo TTL → ghi fetch_log → phân loại lỗi → health.
Không vượt captcha hay chặn truy cập: gặp 403/429/captcha thì đánh dấu `blocked` và dừng.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode, urljoin, urlparse

import httpx

from orbit import __version__
from orbit.core.bus import Bus
from orbit.core.storage import Database, utcnow

log = logging.getLogger(__name__)

ERROR_KINDS = ("blocked", "layout_changed", "timeout", "network", "unknown")
ERROR_LABELS = {
    "blocked": "bị chặn truy cập (403/429/captcha)",
    "layout_changed": "cấu trúc trang thay đổi",
    "timeout": "quá thời gian chờ",
    "network": "lỗi mạng",
    "unknown": "lỗi không xác định",
}
CAPTCHA_MARKERS = ("captcha", "cf-challenge", "just a moment...", "challenge-platform", "are you a robot")
HEALTH_BY_KIND = {"timeout": "degraded", "network": "degraded"}  # còn lại → broken


class SourceError(Exception):
    """kind: một trong ERROR_KINDS, hoặc not_approved / denied / revoked / unknown_source."""

    def __init__(self, source_id: str, kind: str, message: str = ""):
        super().__init__(f"{source_id}: {kind} {message}".strip())
        self.source_id = source_id
        self.kind = kind
        self.message = message


class LayoutChanged(Exception):
    """Parser không tìm thấy dữ liệu đáng lẽ phải có."""


@dataclass
class FetchResult:
    data: Any
    source_id: str
    source_name: str
    url: str
    fetched_at: str
    from_cache: bool

    def source_ref(self) -> dict[str, Any]:
        return {"name": self.source_name, "url": self.url, "fetched_at": self.fetched_at}


ApprovalHook = Callable[[dict[str, Any], str, str | None], Awaitable[None]]


def _parse_default(resp: httpx.Response) -> Any:
    if "json" in resp.headers.get("content-type", ""):
        return resp.json()
    return resp.text


class SourceGateway:
    def __init__(
        self,
        db: Database,
        bus: Bus,
        *,
        rate_limit_seconds: float = 2.0,
        timeout_seconds: float = 15.0,
        approval_timeout_seconds: float = 120.0,
        transport: httpx.AsyncBaseTransport | None = None,
        contact: str | None = None,
    ):
        self.db = db
        self.bus = bus
        self.rate_limit = rate_limit_seconds
        self.approval_timeout = approval_timeout_seconds
        ua = f"Orbit/{__version__} (personal assistant; local app)"
        if contact:
            ua = (
                f"Orbit/{__version__} (personal assistant; contact: {contact})"  # header, không đưa vào query
            )
        self._client = httpx.AsyncClient(
            transport=transport, timeout=timeout_seconds, headers={"User-Agent": ua}, follow_redirects=True
        )
        self._domain_locks: dict[str, asyncio.Lock] = {}
        self._domain_last: dict[str, float] = {}
        self._waiters: dict[str, list[asyncio.Future[str]]] = {}
        self.approval_hook: ApprovalHook | None = None

    async def close(self) -> None:
        await self._client.aclose()

    # ---- đăng ký & trạng thái ----
    async def register(
        self,
        source_id: str,
        module_id: str,
        name: str,
        base_url: str,
        purpose: str = "",
        *,
        auto_approve: bool = False,
    ) -> dict[str, Any]:
        status = "approved" if auto_approve else "pending"
        await self.db.execute(
            "INSERT INTO sources (id, module_id, name, base_url, purpose, status, approved_at)"
            " VALUES (:id, :m, :n, :u, :p, :s, :a)"
            " ON CONFLICT(id) DO UPDATE SET name = excluded.name, base_url = excluded.base_url,"
            " purpose = excluded.purpose",
            {
                "id": source_id,
                "m": module_id,
                "n": name,
                "u": base_url,
                "p": purpose,
                "s": status,
                "a": utcnow() if auto_approve else None,
            },
        )
        row = await self.get(source_id)
        assert row is not None
        return row

    async def get(self, source_id: str) -> dict[str, Any] | None:
        return await self.db.fetch_one("SELECT * FROM sources WHERE id = :id", {"id": source_id})

    async def find(self, name_or_id: str) -> dict[str, Any] | None:
        from orbit.core.text import fold

        key = fold(name_or_id)
        for row in await self.list():
            if fold(row["id"]) == key or fold(row["name"]) == key:
                return row
        return None

    async def list(self) -> list[dict[str, Any]]:
        return await self.db.fetch_all("SELECT * FROM sources ORDER BY module_id, name")

    async def set_status(self, source_id: str, status: str) -> dict[str, Any]:
        if status not in ("pending", "approved", "denied", "revoked"):
            raise ValueError(status)
        row = await self.get(source_id)
        if row is None:
            raise SourceError(source_id, "unknown_source")
        await self.db.execute(
            "UPDATE sources SET status = :s, approved_at = CASE WHEN :s = 'approved' THEN :t ELSE approved_at END"
            " WHERE id = :id",
            {"s": status, "t": utcnow(), "id": source_id},
        )
        for fut in self._waiters.pop(source_id, []):
            if not fut.done():
                fut.set_result(status)
        await self.bus.publish("sources.status_changed", {"source_id": source_id, "status": status})
        row = await self.get(source_id)
        assert row is not None
        return row

    async def ensure_approved(
        self, source_id: str, room_id: str | None = None, requester: str | None = None
    ) -> None:
        row = await self.get(source_id)
        if row is None:
            raise SourceError(source_id, "unknown_source")
        status = row["status"]
        if status == "approved":
            return
        if status in ("denied", "revoked"):
            raise SourceError(
                source_id,
                status,
                f"nguồn {row['name']} đã bị {'từ chối' if status == 'denied' else 'thu hồi'}",
            )
        # pending: xin duyệt (một card cho mọi yêu cầu đang chờ cùng nguồn)
        fut: asyncio.Future[str] = asyncio.get_running_loop().create_future()
        first = source_id not in self._waiters
        self._waiters.setdefault(source_id, []).append(fut)
        if first and self.approval_hook and room_id:
            await self.approval_hook(row, room_id, requester)
        try:
            result = await asyncio.wait_for(fut, self.approval_timeout)
        except TimeoutError as exc:
            waiters = self._waiters.get(source_id, [])
            if fut in waiters:
                waiters.remove(fut)
            if not waiters:
                self._waiters.pop(source_id, None)
            raise SourceError(source_id, "not_approved", "hết thời gian chờ duyệt") from exc
        if result != "approved":
            raise SourceError(source_id, result)

    # ---- lấy dữ liệu ----
    async def fetch(
        self,
        source_id: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        method: str = "GET",
        json_body: Any = None,
        headers: dict[str, str] | None = None,
        ttl_seconds: int = 0,
        cache_key: str | None = None,
        parse: Callable[[httpx.Response], Any] | None = None,
        count_items: Callable[[Any], int] | None = None,
        room_id: str | None = None,
        task_id: str | None = None,
        requester: str | None = None,
    ) -> FetchResult:
        row = await self.get(source_id)
        if row is None:
            raise SourceError(source_id, "unknown_source")
        await self.ensure_approved(source_id, room_id, requester)
        full_url = (
            url if url.startswith("http") else urljoin(row["base_url"].rstrip("/") + "/", url.lstrip("/"))
        )
        target = full_url + ("?" + urlencode(sorted((params or {}).items())) if params else "")
        key = (
            cache_key
            or hashlib.sha1(
                f"{source_id}|{method}|{target}|{json.dumps(json_body, sort_keys=True, default=str)}".encode()
            ).hexdigest()
        )
        if ttl_seconds > 0:
            cached = await self.db.fetch_one(
                "SELECT payload_json, fetched_at FROM cache WHERE key = :k AND expires_at > :now",
                {"k": key, "now": utcnow()},
            )
            if cached:
                return FetchResult(
                    json.loads(cached["payload_json"]),
                    source_id,
                    row["name"],
                    full_url,
                    cached["fetched_at"],
                    True,
                )

        domain = urlparse(full_url).netloc
        lock = self._domain_locks.setdefault(domain, asyncio.Lock())
        started = time.perf_counter()
        http_status: int | None = None
        async with lock:
            wait = self._domain_last.get(domain, 0) + self.rate_limit - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            try:
                resp = await self._client.request(
                    method, full_url, params=params, json=json_body, headers=headers
                )
                http_status = resp.status_code
            except httpx.TimeoutException as exc:
                await self._fail(row, target, task_id, started, None, "timeout", str(exc) or "timeout")
            except httpx.TransportError as exc:
                await self._fail(row, target, task_id, started, None, "network", str(exc))
            finally:
                self._domain_last[domain] = time.monotonic()

        body_head = resp.text[:4000].lower() if "text" in resp.headers.get("content-type", "") else ""
        if resp.status_code in (403, 429) or any(m in body_head for m in CAPTCHA_MARKERS):
            await self._fail(
                row, target, task_id, started, http_status, "blocked", f"HTTP {resp.status_code}"
            )
        if resp.status_code >= 400:
            await self._fail(
                row, target, task_id, started, http_status, "unknown", f"HTTP {resp.status_code}"
            )
        try:
            data = (parse or _parse_default)(resp)
        except LayoutChanged as exc:
            await self._fail(row, target, task_id, started, http_status, "layout_changed", str(exc))
        except Exception as exc:
            await self._fail(row, target, task_id, started, http_status, "unknown", f"parser: {exc}")

        fetched_at = utcnow()
        items = count_items(data) if count_items else (len(data) if isinstance(data, list) else None)
        await self._log(source_id, task_id, target, "ok", http_status, items, started, None)
        await self.db.execute(
            "UPDATE sources SET health = 'ok', last_ok_at = :t WHERE id = :id",
            {"t": fetched_at, "id": source_id},
        )
        if row["health"] != "ok":
            await self.bus.publish("sources.health_changed", {"source_id": source_id, "health": "ok"})
        if ttl_seconds > 0:
            expires = (
                (datetime.now(UTC) + timedelta(seconds=ttl_seconds))
                .isoformat(timespec="seconds")
                .replace("+00:00", "Z")
            )
            await self.db.execute(
                "INSERT INTO cache (key, source_id, payload_json, fetched_at, expires_at) VALUES (:k, :s, :p, :f, :e)"
                " ON CONFLICT(key) DO UPDATE SET payload_json = excluded.payload_json, fetched_at = excluded.fetched_at,"
                " expires_at = excluded.expires_at",
                {
                    "k": key,
                    "s": source_id,
                    "p": json.dumps(data, ensure_ascii=False, default=str),
                    "f": fetched_at,
                    "e": expires,
                },
            )
        return FetchResult(data, source_id, row["name"], full_url, fetched_at, False)

    async def report_failure(
        self, source_id: str, kind: str, message: str = "", *, target: str | None = None
    ) -> None:
        """Module báo lỗi phát hiện sau khi fetch (vd parser ở tầng module) → health + thông báo Terra."""
        row = await self.get(source_id)
        if row is None:
            raise SourceError(source_id, "unknown_source")
        kind = kind if kind in ERROR_KINDS else "unknown"
        await self._mark_failure(row, kind, message, target)

    async def _fail(
        self,
        row: dict[str, Any],
        target: str,
        task_id: str | None,
        started: float,
        http_status: int | None,
        kind: str,
        message: str,
    ) -> None:
        await self._log(row["id"], task_id, target, "error", http_status, None, started, kind)
        await self._mark_failure(row, kind, message, target)
        raise SourceError(row["id"], kind, message)

    async def _mark_failure(self, row: dict[str, Any], kind: str, message: str, target: str | None) -> None:
        health = HEALTH_BY_KIND.get(kind, "broken")
        await self.db.execute(
            "UPDATE sources SET health = :h, last_error_at = :t, last_error_kind = :k, last_error_msg = :m WHERE id = :id",
            {"h": health, "t": utcnow(), "k": kind, "m": message[:500], "id": row["id"]},
        )
        await self.bus.publish("sources.health_changed", {"source_id": row["id"], "health": health})
        await self.bus.publish(
            "sources.failed",
            {
                "source_id": row["id"],
                "name": row["name"],
                "module_id": row["module_id"],
                "base_url": row["base_url"],
                "kind": kind,
                "message": message,
                "target": target,
                "last_ok_at": row["last_ok_at"],
            },
        )

    async def _log(
        self,
        source_id: str,
        task_id: str | None,
        target: str,
        status: str,
        http_status: int | None,
        items: int | None,
        started: float,
        error_kind: str | None,
    ) -> None:
        await self.db.execute(
            "INSERT INTO fetch_log (source_id, task_id, target, status, http_status, items, duration_ms, error_kind,"
            " fetched_at) VALUES (:s, :task, :target, :st, :h, :i, :d, :e, :t)",
            {
                "s": source_id,
                "task": task_id,
                "target": target[:500],
                "st": status,
                "h": http_status,
                "i": items,
                "d": int((time.perf_counter() - started) * 1000),
                "e": error_kind,
                "t": utcnow(),
            },
        )


class SourcesFacade:
    """Phần gateway cấp cho module: đăng ký nguồn của chính mình, fetch, báo lỗi. Không tự duyệt/thu hồi."""

    def __init__(self, gateway: SourceGateway, module_id: str):
        self._gw = gateway
        self.module_id = module_id

    async def register(self, source_id: str, name: str, base_url: str, purpose: str = "") -> dict[str, Any]:
        """Đề xuất/khai báo nguồn → trạng thái `pending` cho tới khi người dùng duyệt."""
        return await self._gw.register(source_id, self.module_id, name, base_url, purpose)

    async def get(self, source_id: str) -> dict[str, Any] | None:
        return await self._gw.get(source_id)

    async def fetch(self, source_id: str, url: str, **kwargs: Any) -> FetchResult:
        kwargs.setdefault("requester", self.module_id)
        return await self._gw.fetch(source_id, url, **kwargs)

    async def report_failure(self, source_id: str, kind: str, message: str = "") -> None:
        await self._gw.report_failure(source_id, kind, message)

"""OAuth Desktop cho Google (spec 4 / Phụ lục B) + gọi Google API có xác thực.

- Đăng nhập: `InstalledAppFlow.run_local_server` (google-auth-oauthlib) chạy trong thread, mở trình duyệt.
- Refresh token và gọi API: httpx (transport tiêm được → test dùng MockTransport, không bao giờ gọi Google thật).
- `invalid_grant` (token bị thu hồi/hết hạn): xoá access token, phát `google.auth_required` để Terra báo
  và mở lại luồng đăng nhập.
Dữ liệu của chính người dùng → không đi qua Source Gateway (không cần duyệt), giống Gemini.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

log = logging.getLogger("orbit.google")

SCOPES = ["https://www.googleapis.com/auth/calendar"]
TOKEN_URI = "https://oauth2.googleapis.com/token"
CLIENT_FILE = "google_client_secret.json"
TOKEN_FILE = "token.json"


class GoogleAuthRequired(Exception):
    """Chưa đăng nhập / token hỏng → cần chạy luồng đăng nhập."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason  # no_client_secret | no_token | invalid_grant


class GoogleApiError(Exception):
    def __init__(self, status: int, message: str, reason: str = ""):
        super().__init__(f"{status} {message}")
        self.status = status
        self.reason = reason


def _default_login(client_file: Path, scopes: list[str]) -> dict[str, Any]:
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(client_file), scopes)
    creds = flow.run_local_server(
        port=0,
        open_browser=True,
        prompt="consent",
        access_type="offline",
        authorization_prompt_message="",
        success_message="Đã kết nối Google Calendar với Orbit. Bạn có thể đóng tab này.",
    )
    return json.loads(creds.to_json())


class GoogleAuth:
    def __init__(
        self,
        secrets_dir: Path,
        *,
        bus: Any = None,
        transport: httpx.AsyncBaseTransport | None = None,
        login_runner: Callable[[Path, list[str]], dict[str, Any]] | None = None,
    ):
        self.dir = secrets_dir
        self.bus = bus
        self.login_runner = login_runner or _default_login
        self.http = httpx.AsyncClient(transport=transport, timeout=20)
        self._lock = asyncio.Lock()
        self._login_task: asyncio.Task[Any] | None = None
        self.last_error: str | None = None

    @property
    def client_file(self) -> Path:
        return self.dir / CLIENT_FILE

    @property
    def token_file(self) -> Path:
        return self.dir / TOKEN_FILE

    def status(self) -> dict[str, Any]:
        tok = self._read_token()
        return {
            "client_secret": self.client_file.exists(),
            "token": tok is not None and bool(tok.get("refresh_token")),
            "connected": tok is not None
            and bool(tok.get("refresh_token"))
            and self.last_error != "invalid_grant",
            "error": self.last_error,
        }

    @property
    def connected(self) -> bool:
        return bool(self.status()["connected"])

    def _read_token(self) -> dict[str, Any] | None:
        if not self.token_file.exists():
            return None
        try:
            return json.loads(self.token_file.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return None

    def _write_token(self, tok: dict[str, Any]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self.token_file.write_text(json.dumps(tok, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- đăng nhập ----
    async def login(self) -> bool:
        """Mở trình duyệt để người dùng cho phép (một luồng tại một thời điểm)."""
        if not self.client_file.exists():
            raise GoogleAuthRequired("no_client_secret")
        if self._login_task and not self._login_task.done():
            return await asyncio.shield(self._login_task)
        self._login_task = asyncio.ensure_future(self._do_login())
        return await asyncio.shield(self._login_task)

    async def _do_login(self) -> bool:
        try:
            tok = await asyncio.to_thread(self.login_runner, self.client_file, SCOPES)
        except Exception as e:  # người dùng đóng trình duyệt, cổng bận…
            log.warning("đăng nhập Google thất bại: %s", e)
            self.last_error = "login_failed"
            return False
        self._write_token(tok)
        self.last_error = None
        if self.bus is not None:
            await self.bus.publish("google.connected", {})
        return True

    # ---- token ----
    async def access_token(self) -> str:
        async with self._lock:
            if not self.client_file.exists():
                raise GoogleAuthRequired("no_client_secret")
            tok = self._read_token()
            if not tok or not tok.get("refresh_token"):
                raise GoogleAuthRequired("no_token")
            if tok.get("token") and not self._expired(tok):
                return str(tok["token"])
            return await self._refresh(tok)

    @staticmethod
    def _expired(tok: dict[str, Any]) -> bool:
        exp = tok.get("expiry")
        if not exp:
            return True
        try:
            at = datetime.fromisoformat(str(exp).replace("Z", "+00:00"))
        except ValueError:
            return True
        if at.tzinfo is None:
            at = at.replace(tzinfo=UTC)
        return at - timedelta(seconds=60) <= datetime.now(UTC)

    async def _refresh(self, tok: dict[str, Any]) -> str:
        r = await self.http.post(
            tok.get("token_uri") or TOKEN_URI,
            data={
                "client_id": tok.get("client_id", ""),
                "client_secret": tok.get("client_secret", ""),
                "refresh_token": tok["refresh_token"],
                "grant_type": "refresh_token",
            },
        )
        body: dict[str, Any] = {}
        with contextlib.suppress(ValueError):
            body = r.json()
        if r.status_code >= 400:
            if body.get("error") == "invalid_grant":
                await self._invalid_grant(tok)
                raise GoogleAuthRequired("invalid_grant")
            raise GoogleApiError(
                r.status_code, str(body.get("error_description") or body.get("error") or r.text)
            )
        tok["token"] = body["access_token"]
        tok["expiry"] = (
            (datetime.now(UTC) + timedelta(seconds=int(body.get("expires_in", 3600))))
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )
        if body.get("refresh_token"):
            tok["refresh_token"] = body["refresh_token"]
        self._write_token(tok)
        self.last_error = None
        return str(tok["token"])

    async def _invalid_grant(self, tok: dict[str, Any]) -> None:
        tok.pop("token", None)
        self._write_token(tok)
        self.last_error = "invalid_grant"
        if self.bus is not None:
            await self.bus.publish("google.auth_required", {"reason": "invalid_grant"})

    # ---- gọi API ----
    async def api(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
    ) -> Any:
        for attempt in range(2):
            token = await self.access_token()
            r = await self.http.request(
                method, url, params=params, json=json_body, headers={"Authorization": f"Bearer {token}"}
            )
            if r.status_code == 401 and attempt == 0:
                tok = self._read_token() or {}
                tok.pop("token", None)
                self._write_token(tok)
                continue
            if r.status_code == 204 or not r.content:
                if r.status_code >= 400:
                    raise GoogleApiError(r.status_code, r.reason_phrase)
                return None
            body = r.json()
            if r.status_code >= 400:
                err = body.get("error", {}) if isinstance(body, dict) else {}
                errs = err.get("errors") or [{}]
                raise GoogleApiError(
                    r.status_code, str(err.get("message", r.text)), str(errs[0].get("reason", ""))
                )
            return body
        raise GoogleAuthRequired("invalid_grant")

    async def close(self) -> None:
        await self.http.aclose()


class GoogleFacade:
    """Phần module được dùng: `connected`, `api()`; không có đăng nhập (do Terra kích hoạt)."""

    def __init__(self, auth: GoogleAuth):
        self._auth = auth

    @property
    def connected(self) -> bool:
        return self._auth.connected

    async def api(self, method: str, url: str, **kw: Any) -> Any:
        return await self._auth.api(method, url, **kw)

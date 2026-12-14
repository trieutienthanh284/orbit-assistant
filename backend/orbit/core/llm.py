"""LLM wrapper cho Gemini (spec mục 1, F3).

Chỉ dùng để hiểu ý, trích tham số (structured output) và tóm tắt. Mọi lần gọi ghi `llm_usage`.
Không có GEMINI_API_KEY → `LLMUnavailable` (app vẫn chạy, Terra báo thiếu key).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from orbit.core.storage import Database, utcnow

log = logging.getLogger(__name__)

API_BASE = "https://generativelanguage.googleapis.com/v1beta"
RETRY_STATUS = {429, 500, 502, 503, 504}
T = TypeVar("T", bound=BaseModel)


class LLMUnavailable(Exception):
    """Chưa cấu hình key hoặc LLM bị tắt."""


class LLMError(Exception):
    pass


@dataclass
class LLMResult:
    data: Any
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int


def to_gemini_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """JSON Schema của pydantic → tập con OpenAPI mà `responseSchema` của Gemini chấp nhận."""
    defs = schema.get("$defs", {})

    def conv(node: Any) -> Any:
        if isinstance(node, list):
            return [conv(n) for n in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return conv(defs[node["$ref"].split("/")[-1]])
        if "anyOf" in node:  # Optional[X] → X nullable
            opts = [o for o in node["anyOf"] if o.get("type") != "null"]
            out = conv(opts[0]) if len(opts) == 1 else {"anyOf": conv(opts)}
            if len(opts) < len(node["anyOf"]):
                out["nullable"] = True
            if "description" in node:
                out["description"] = node["description"]
            return out
        out: dict[str, Any] = {}
        for key, val in node.items():
            if key in ("title", "default", "$defs", "additionalProperties", "examples"):
                continue
            if key == "const":
                out["enum"] = [val]
                continue
            out[key] = conv(val) if key in ("properties", "items") else val
            if key == "properties":
                out[key] = {k: conv(v) for k, v in val.items()}
        if "enum" in out and "type" not in out:
            out["type"] = "string"
        return out

    return conv(schema)


# ---- chọn model qua models.list ----
_VERSION_RE = re.compile(r"gemini-(\d+(?:\.\d+)?)")
_EXCLUDE = (
    "tts",
    "image",
    "embedding",
    "live",
    "audio",
    "vision",
    "learnlm",
    "gemma",
    "robotics",
    "computer-use",
)


def _model_rank(name: str) -> tuple[float, int, int]:
    m = _VERSION_RE.search(name)
    version = float(m.group(1)) if m else 0.0
    stable = 0 if any(t in name for t in ("preview", "exp")) else 1
    plain = 1 if not re.search(r"-\d{3,}$|-latest$", name) else 0  # ưu tiên tên gốc, không bản đánh số
    return (stable, version, plain)


def choose_models(models: list[dict[str, Any]]) -> dict[str, str | None]:
    """fast = flash-lite mới nhất (ổn định trước); smart = flash (không lite) mới nhất."""
    names = []
    for m in models:
        name = str(m.get("name", "")).removeprefix("models/")
        methods = m.get("supportedGenerationMethods") or []
        if not name.startswith("gemini-") or "generateContent" not in methods:
            continue
        if any(x in name for x in _EXCLUDE):
            continue
        names.append(name)
    lite = sorted((n for n in names if "flash-lite" in n), key=_model_rank, reverse=True)
    flash = sorted((n for n in names if "flash" in n and "lite" not in n), key=_model_rank, reverse=True)
    return {"fast": (lite or flash or [None])[0], "smart": (flash or lite or [None])[0]}


class LLM:
    def __init__(
        self,
        db: Database,
        api_key: str | None,
        models: dict[str, str],
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        max_retries: int = 3,
        timeout: float = 30.0,
    ):
        self.db = db
        self.api_key = api_key
        self.models = dict(models)
        self.max_retries = max_retries
        self._client = httpx.AsyncClient(base_url=API_BASE, transport=transport, timeout=timeout)
        self.calls: list[dict[str, Any]] = []  # nhật ký request (dùng cho test kiểm tra prompt)

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    async def close(self) -> None:
        await self._client.aclose()

    async def _post(
        self, path: str, body: dict[str, Any] | None = None, method: str = "POST"
    ) -> dict[str, Any]:
        if not self.api_key:
            raise LLMUnavailable("chưa có GEMINI_API_KEY")
        headers = {"x-goog-api-key": self.api_key}
        delay = 1.0
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = await self._client.request(method, path, json=body, headers=headers)
            except httpx.TransportError as exc:
                if attempt == self.max_retries:
                    raise LLMError(f"mạng: {exc}") from exc
            else:
                if resp.status_code < 400:
                    return resp.json()
                if resp.status_code not in RETRY_STATUS or attempt == self.max_retries:
                    raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}")
                retry_after = resp.headers.get("retry-after")
                if retry_after and retry_after.isdigit():
                    delay = min(float(retry_after), 10.0)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 10.0)
        raise LLMError("hết lượt thử")

    async def list_models(self) -> list[dict[str, Any]]:
        data = await self._post("/models?pageSize=1000", method="GET")
        return list(data.get("models", []))

    async def select_models(self) -> dict[str, str | None]:
        """Gọi models.list; model cấu hình không còn tồn tại thì thay bằng lựa chọn tự động."""
        listed = await self.list_models()
        available = {str(m.get("name", "")).removeprefix("models/") for m in listed}
        chosen = choose_models(listed)
        for tier in ("fast", "smart"):
            if self.models.get(tier) not in available and chosen[tier]:
                log.warning(
                    "model %s=%s không có trong models.list → dùng %s",
                    tier,
                    self.models.get(tier),
                    chosen[tier],
                )
                self.models[tier] = chosen[tier]  # type: ignore[assignment]
        return chosen

    async def generate(
        self,
        *,
        module_id: str,
        purpose: str,
        system: str,
        contents: list[dict[str, Any]],
        schema: type[T] | None = None,
        tier: str = "fast",
        task_id: str | None = None,
        temperature: float = 0.2,
    ) -> LLMResult:
        """contents: [{"role": "user"|"model", "text": "..."}]. Có schema → trả về instance pydantic."""
        model = self.models.get(tier) or self.models.get("fast")
        if not model:
            raise LLMUnavailable("chưa chọn model")
        gen: dict[str, Any] = {"temperature": temperature}
        if schema is not None:
            gen["responseMimeType"] = "application/json"
            gen["responseSchema"] = to_gemini_schema(schema.model_json_schema())
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": c["role"], "parts": [{"text": c["text"]}]} for c in contents],
            "generationConfig": gen,
        }
        self.calls.append({"module_id": module_id, "purpose": purpose, "model": model, "body": body})
        started = time.perf_counter()
        data = await self._post(f"/models/{model}:generateContent", body)
        latency = int((time.perf_counter() - started) * 1000)
        usage = data.get("usageMetadata") or {}
        in_tok, out_tok = int(usage.get("promptTokenCount") or 0), int(usage.get("candidatesTokenCount") or 0)
        await self.db.execute(
            "INSERT INTO llm_usage (module_id, task_id, model, purpose, input_tokens, output_tokens, latency_ms,"
            " created_at) VALUES (:m, :task, :model, :p, :i, :o, :l, :t)",
            {
                "m": module_id,
                "task": task_id,
                "model": model,
                "p": purpose,
                "i": in_tok,
                "o": out_tok,
                "l": latency,
                "t": utcnow(),
            },
        )
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"phản hồi không có nội dung: {json.dumps(data)[:300]}") from exc
        result: Any = text
        if schema is not None:
            try:
                result = schema.model_validate_json(text)
            except Exception as exc:
                raise LLMError(f"JSON không đúng schema: {text[:200]}") from exc
        return LLMResult(result, model, in_tok, out_tok, latency)

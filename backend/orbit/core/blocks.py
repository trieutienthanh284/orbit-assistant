"""Block (card) schema — spec mục 4.5. Module chỉ trả về block JSON; UI tự render."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

BlockType = Literal[
    "text",
    "notice",
    "event_list",
    "event_draft",
    "conflict_warning",
    "slot_options",
    "event_created",
    "showtime_list",
    "room_table",
    "approval_request",
    "source_status",
    "profile_confirm",
    "task_summary",
    "bot_chips",
]

# Các type mang dữ liệu lấy từ nguồn ngoài → bắt buộc meta.sources không rỗng.
EXTERNAL_DATA_TYPES: frozenset[str] = frozenset({"showtime_list", "room_table"})


class SourceRef(BaseModel):
    name: str
    url: str | None = None
    fetched_at: str  # ISO 8601


class Action(BaseModel):
    id: str
    label: str
    payload: dict[str, Any] = Field(default_factory=dict)
    style: Literal["primary", "secondary", "danger", "link"] = "secondary"


class BlockMeta(BaseModel):
    sources: list[SourceRef] = Field(default_factory=list)
    collapsible: bool = False
    state: str | None = None  # vd: confirmed / cancelled / expired


class Block(BaseModel):
    id: str = Field(default_factory=lambda: f"blk_{uuid.uuid4().hex[:12]}")
    type: BlockType
    owner_module: str
    data: dict[str, Any] = Field(default_factory=dict)
    actions: list[Action] = Field(default_factory=list)
    meta: BlockMeta = Field(default_factory=BlockMeta)

    @model_validator(mode="after")
    def _require_sources(self) -> Block:
        if self.type in EXTERNAL_DATA_TYPES and not self.meta.sources:
            raise ValueError(f"Block '{self.type}' có dữ liệu ngoài nên bắt buộc meta.sources")
        return self


def text_block(owner: str, markdown: str) -> Block:
    return Block(type="text", owner_module=owner, data={"markdown": markdown})


def notice_block(owner: str, message: str, level: str = "info", title: str | None = None) -> Block:
    data: dict[str, Any] = {"level": level, "message": message}
    if title:
        data["title"] = title
    return Block(type="notice", owner_module=owner, data=data)

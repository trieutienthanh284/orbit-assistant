"""Pydantic: capability của Saturn (export JSON Schema qua bus) + tham số trích xuất bằng Gemini."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Category = Literal[
    "class",
    "self_study",
    "project_meeting",
    "project_report",
    "sport",
    "personal",
    "movie",
    "stay",
    "vehicle",
    "travel",
    "other",
]


# ---- capability ----
class ListEventsIn(BaseModel):
    start: str = Field(description="ISO 8601")
    end: str = Field(description="ISO 8601")
    include_holidays: bool = True


class ListEventsOut(BaseModel):
    events: list[dict] = Field(default_factory=list)


class FreeWindowsIn(BaseModel):
    start: str
    end: str
    min_minutes: int = 30
    allowed_window: str | None = Field(default=None, description='"HH:MM-HH:MM", mặc định theo hồ sơ')


class FreeWindowsOut(BaseModel):
    windows: list[dict] = Field(default_factory=list)


class CreateDraftIn(BaseModel):
    room_id: str
    category: Category = "other"
    title: str
    start: str
    end: str
    location: str | None = None
    lat: float | None = None  # tọa độ địa điểm (nếu module gọi đã biết) → khỏi geocode lại
    lon: float | None = None
    source_link: str | None = None
    description: str | None = None
    task_id: str | None = None
    requester: str | None = None


class CreateDraftOut(BaseModel):
    draft_id: str
    message_id: int | None = None


# ---- trích xuất (structured output) ----
class EventExtract(BaseModel):
    title_raw: str = Field(description="Tên việc, không gồm ngày giờ/địa điểm, giữ nguyên dấu tiếng Việt")
    category: Category = Field(description="Nhóm sự kiện")
    date: str | None = Field(default=None, description="YYYY-MM-DD theo giờ Việt Nam")
    start: str | None = Field(default=None, description="HH:MM 24h")
    end: str | None = Field(default=None, description="HH:MM 24h")
    duration_min: int | None = None
    location: str | None = None
    description: str | None = None
    recurrence: str | None = Field(default=None, description="RRULE nếu lặp lại, vd FREQ=WEEKLY;COUNT=10")


class PlanExtract(BaseModel):
    activity: str = Field(description="Hoạt động, vd 'bảo dưỡng xe'")
    duration_min: int = Field(description="Thời lượng hoạt động (phút)")
    location: str | None = Field(default=None, description="Địa điểm thực hiện")
    date_from: str | None = Field(default=None, description="YYYY-MM-DD")
    date_to: str | None = Field(default=None, description="YYYY-MM-DD")

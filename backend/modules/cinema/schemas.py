from __future__ import annotations

from pydantic import BaseModel, Field


class CinemaExtract(BaseModel):
    """Gemini trích tham số tra suất chiếu (F7). Không có thì để null."""

    movie: str | None = Field(None, description="Tên phim người dùng muốn xem")
    date: str | None = Field(None, description="Ngày xem, YYYY-MM-DD")
    time_from: str | None = Field(None, description="Giờ sớm nhất, HH:MM")
    time_to: str | None = Field(None, description="Giờ muộn nhất, HH:MM")
    location_text: str | None = Field(None, description="Nơi người dùng đang ở hoặc muốn xem gần đó")
    near_me: bool = Field(False, description="Câu có ý 'quanh tôi', 'gần đây', 'gần nhà'")

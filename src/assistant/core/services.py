"""Service container — nơi các dịch vụ dùng chung (LLM, Calendar, Sheets, nguồn dữ liệu...)
được đăng ký một lần và module lấy ra dùng.

Module phụ thuộc vào *tên dịch vụ + interface*, không phụ thuộc lẫn nhau.
Tên dịch vụ chuẩn được liệt kê trong ``ServiceNames`` để tránh gõ sai.
"""

from __future__ import annotations

from typing import Any, TypeVar, cast

T = TypeVar("T")


class ServiceNames:
    LLM = "llm"
    # Các phiên sau sẽ thêm: CALENDAR = "calendar", SHEETS = "sheets", SOURCES = "sources", ...


class ServiceNotFoundError(LookupError):
    pass


class ServiceContainer:
    def __init__(self) -> None:
        self._services: dict[str, Any] = {}

    def register(self, name: str, service: Any, *, replace: bool = False) -> None:
        if name in self._services and not replace:
            raise ValueError(f"Dịch vụ {name!r} đã được đăng ký")
        self._services[name] = service

    def get(self, name: str, expected: type[T] | None = None) -> T:
        try:
            service = self._services[name]
        except KeyError:
            raise ServiceNotFoundError(
                f"Chưa có dịch vụ {name!r}. Kiểm tra cấu hình/khóa API hoặc bootstrap."
            ) from None
        if expected is not None and not isinstance(service, expected):
            raise TypeError(f"Dịch vụ {name!r} không phải {expected.__name__}")
        return cast(T, service)

    def get_optional(self, name: str) -> Any | None:
        return self._services.get(name)

    def __contains__(self, name: object) -> bool:
        return name in self._services

    def names(self) -> list[str]:
        return sorted(self._services)

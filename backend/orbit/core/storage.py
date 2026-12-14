"""SQLite (SQLAlchemy 2 async + aiosqlite) và bộ chạy migration theo module."""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

log = logging.getLogger(__name__)

_MIGRATION_RE = re.compile(r"^(\d{3})_[\w\-]+\.sql$")


def utcnow() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class Database:
    def __init__(self, path: Path | str):
        self.path = str(path)
        self.engine: AsyncEngine = create_async_engine(f"sqlite+aiosqlite:///{self.path}")

        @event.listens_for(self.engine.sync_engine, "connect")
        def _pragmas(dbapi_conn: Any, _record: Any) -> None:
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.close()

    async def close(self) -> None:
        await self.engine.dispose()

    async def execute(self, sql: str, params: Mapping[str, Any] | None = None) -> int | None:
        """Chạy lệnh ghi; trả về lastrowid (nếu có)."""
        async with self.engine.begin() as conn:
            result = await conn.execute(text(sql), dict(params or {}))
            return result.lastrowid

    async def execute_many(self, sql: str, rows: list[Mapping[str, Any]]) -> None:
        if not rows:
            return
        async with self.engine.begin() as conn:
            await conn.execute(text(sql), [dict(r) for r in rows])

    async def fetch_all(self, sql: str, params: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
        async with self.engine.connect() as conn:
            result = await conn.execute(text(sql), dict(params or {}))
            return [dict(r._mapping) for r in result]

    async def fetch_one(self, sql: str, params: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
        rows = await self.fetch_all(sql, params)
        return rows[0] if rows else None

    async def vacuum(self) -> None:
        async with self.engine.connect() as conn:
            await conn.execution_options(isolation_level="AUTOCOMMIT")
            await conn.exec_driver_sql("VACUUM")

    async def ensure_migrations_table(self) -> None:
        await self.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " module_id TEXT NOT NULL, version TEXT NOT NULL, applied_at TEXT NOT NULL,"
            " PRIMARY KEY (module_id, version))"
        )

    async def migrate(self, module_id: str, directory: Path) -> list[str]:
        """Áp các file NNN_*.sql chưa chạy của một module (hoặc 'core'). Trả về version đã áp."""
        await self.ensure_migrations_table()
        if not directory.is_dir():
            return []
        done = {
            r["version"]
            for r in await self.fetch_all(
                "SELECT version FROM schema_migrations WHERE module_id = :m", {"m": module_id}
            )
        }
        applied: list[str] = []
        for file in sorted(directory.iterdir()):
            m = _MIGRATION_RE.match(file.name)
            if not m or m.group(1) in done:
                continue
            script = file.read_text(encoding="utf-8-sig")
            statements = [s.strip() for s in _strip_comments(script).split(";") if s.strip()]
            async with self.engine.begin() as conn:
                for stmt in statements:
                    await conn.exec_driver_sql(stmt)
                await conn.execute(
                    text(
                        "INSERT INTO schema_migrations (module_id, version, applied_at) VALUES (:m, :v, :t)"
                    ),
                    {"m": module_id, "v": m.group(1), "t": utcnow()},
                )
            applied.append(m.group(1))
            log.info("migration %s/%s applied", module_id, file.name)
        return applied


def _strip_comments(script: str) -> str:
    return "\n".join(line for line in script.splitlines() if not line.lstrip().startswith("--"))

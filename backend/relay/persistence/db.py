import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from relay.config import Settings


class ClockGuard:
    """Fail closed across a wall-clock step, even if the DB shares this host."""

    def __init__(self) -> None:
        self.offset = time.time() - time.monotonic()

    def check(self, database_epoch: float | None = None) -> None:
        now = time.time()
        if abs(now - time.monotonic() - self.offset) > 2 or (
            database_epoch is not None and abs(now - database_epoch) > 2
        ):
            raise RuntimeError("Clock discontinuity")


class Database:
    def __init__(self, settings: Settings):
        self.timeout = settings.db_timeout_seconds
        self.clock = ClockGuard() if settings.relay_env == "production" else None
        self.dispatch_permit: Path | None = (
            Path("/run/control/allow-writes") if self.clock else None
        )
        self.engine = create_async_engine(
            settings.database_url.get_secret_value(),
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            pool_timeout=self.timeout,
            hide_parameters=True,
            connect_args={"connect_timeout": self.timeout, "options": "-c timezone=UTC"},
        )
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        async with self.sessions.begin() as session:
            if self.clock:
                self.clock.check(
                    float(
                        await session.scalar(
                            text("SELECT extract(epoch FROM clock_timestamp())")
                        )
                    )
                )
            yield session
            if self.clock:
                await session.flush()
                self.clock.check()

    async def ready(self) -> bool:
        try:
            async with asyncio.timeout(self.timeout), self.engine.connect() as conn:
                if self.clock:
                    self.clock.check(
                        float(
                            await conn.scalar(
                                text("SELECT extract(epoch FROM clock_timestamp())")
                            )
                        )
                    )
                return bool(
                    await conn.scalar(
                        text(
                            "SELECT version_num = '0005' AND to_regclass('public.web_access') IS NOT NULL "
                            "FROM alembic_version"
                        )
                    )
                )
        except Exception:
            logging.getLogger("relay").warning("database_unavailable")
            return False

    async def close(self) -> None:
        await self.engine.dispose()

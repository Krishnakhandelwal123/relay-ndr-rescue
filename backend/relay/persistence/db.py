import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from relay.config import Settings


class Database:
    def __init__(self, settings: Settings):
        self.timeout = settings.db_timeout_seconds
        self.engine = create_async_engine(
            settings.database_url.get_secret_value(),
            pool_pre_ping=True,
            pool_timeout=self.timeout,
            hide_parameters=True,
            connect_args={"connect_timeout": self.timeout, "options": "-c timezone=UTC"},
        )
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        async with self.sessions.begin() as session:
            yield session

    async def ready(self) -> bool:
        try:
            async with asyncio.timeout(self.timeout), self.engine.connect() as conn:
                return bool(
                    await conn.scalar(
                        text(
                            "SELECT version_num = '0003' AND to_regclass('public.tms_operation') IS NOT NULL "
                            "FROM alembic_version"
                        )
                    )
                )
        except Exception:
            logging.getLogger("relay").warning("database_unavailable")
            return False

    async def close(self) -> None:
        await self.engine.dispose()

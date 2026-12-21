"""One global rolling budget per sandbox key, shared by all callers."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha256
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import DateTime, ForeignKey, Index, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from relay.persistence.db import Database
from relay.persistence.models import Base, Tenant


class Budget(Base):
    __tablename__ = "tms_budget"
    fingerprint: Mapped[bytes] = mapped_column(unique=True)
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id"), unique=True)
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None]
    failures: Mapped[int] = mapped_column(default=0)
    calls: Mapped[int] = mapped_column(default=0)


class Permit(Base):
    __tablename__ = "tms_permit"
    budget_id: Mapped[UUID] = mapped_column(ForeignKey("tms_budget.id"))
    granted: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    polling: Mapped[bool]
    __table_args__ = (Index("ix_permits", "budget_id", "granted"),)


@dataclass(frozen=True)
class Health:
    used: int
    polling: int
    cooldown_seconds: float
    last_success: datetime | None
    last_error: str | None
    failures: int
    calls: int


def retry_delay(value: str | None, now: datetime) -> float:
    try:
        if value and value.isascii() and value.isdigit():
            return float(min(int(value), 10**10))
        if value:
            return max(0, (parsedate_to_datetime(value) - now).total_seconds())
    except (TypeError, ValueError, OverflowError):
        pass
    return 60


class Limiter:
    def __init__(self, db: Database, tenant_id: UUID, key: SecretStr):
        self.db = db
        self.tenant_id = tenant_id
        self.fingerprint = sha256(key.get_secret_value().encode()).digest()

    async def _lock(self, s: AsyncSession) -> tuple[Budget, datetime]:
        if not await s.scalar(select(Tenant.active).where(Tenant.id == self.tenant_id)):
            raise PermissionError("Inactive TMS tenant")
        await s.execute(
            insert(Budget)
            .values(tenant_id=self.tenant_id, fingerprint=self.fingerprint)
            .on_conflict_do_nothing()
        )
        row = await s.scalar(
            select(Budget)
            .where(Budget.fingerprint == self.fingerprint, Budget.tenant_id == self.tenant_id)
            .with_for_update()
        )
        if row is None:
            raise PermissionError("TMS tenant binding mismatch")
        return row, (await s.execute(select(func.clock_timestamp()))).scalar_one()

    async def record(self, error: str | None, retry_after: str | None = None) -> None:
        async with self.db.transaction() as s:
            row, now = await self._lock(s)
            row.last_error = error
            if error is None:
                row.last_success = now
            else:
                row.failures += 1
            if error == "throttled":
                row.blocked_until = max(
                    row.blocked_until or now,
                    now + timedelta(seconds=retry_delay(retry_after, now)),
                )

    async def health(self) -> Health:
        async with self.db.transaction() as s:
            row, now = await self._lock(s)
            active = (
                await s.scalars(
                    select(Permit.polling).where(
                        Permit.budget_id == row.id, Permit.granted > now - timedelta(minutes=1)
                    )
                )
            ).all()
            return Health(
                len(active),
                sum(active),
                max(0, ((row.blocked_until or now) - now).total_seconds()),
                row.last_success,
                row.last_error,
                row.failures,
                row.calls,
            )

    async def reserve(self, polling: bool) -> float:
        """Atomically consume one permit, or return the delay before checking again."""
        async with self.db.transaction() as s:
            row, now = await self._lock(s)
            await s.execute(
                delete(Permit).where(
                    Permit.budget_id == row.id, Permit.granted <= now - timedelta(minutes=1)
                )
            )
            grants = (
                await s.scalars(
                    select(Permit).where(Permit.budget_id == row.id).order_by(Permit.granted)
                )
            ).all()
            polls = [p for p in grants if p.polling]
            until = row.blocked_until or now
            if len(grants) >= 30:
                until = max(until, grants[0].granted + timedelta(minutes=1))
            if polling and len(polls) >= 10:
                until = max(until, polls[0].granted + timedelta(minutes=1))
            if until > now:
                return (until - now).total_seconds()
            row.calls += 1
            s.add(Permit(budget_id=row.id, granted=now, polling=polling))
            return 0

    async def acquire(self, polling: bool = False) -> None:
        while True:
            wait = await self.reserve(polling)
            if wait <= 0:
                return
            await asyncio.sleep(wait)

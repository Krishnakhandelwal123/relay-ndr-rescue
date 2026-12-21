from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from relay.persistence.models import Base, Scoped


class Scan(Scoped, Base):
    __tablename__ = "tms_scan"
    page: Mapped[int] = mapped_column(default=1)
    generation: Mapped[int] = mapped_column(default=0)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    feed: Mapped[str]
    __table_args__ = (UniqueConstraint("tenant_id", "feed"),)


class Operation(Scoped, Base):
    __tablename__ = "tms_operation"
    shipment_id: Mapped[UUID]
    ndr_id: Mapped[UUID]
    authorization_id: Mapped[UUID]
    correlation_id: Mapped[UUID] = mapped_column(default=uuid4)
    kind: Mapped[str]
    payload_enc: Mapped[bytes]
    idempotency_key: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    state: Mapped[str] = mapped_column(default="pending")
    attempts: Mapped[int] = mapped_column(default=0)
    checks: Mapped[int] = mapped_column(default=0)
    generation: Mapped[int] = mapped_column(default=0)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    baseline: Mapped[bytes | None]
    evidence: Mapped[bytes | None]
    last_error: Mapped[str | None]
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("tenant_id", "authorization_id"),
        UniqueConstraint("tenant_id", "shipment_id", "id"),
        ForeignKeyConstraint(
            ["tenant_id", "shipment_id", "ndr_id"],
            ["ndr.tenant_id", "ndr.shipment_id", "ndr.id"],
        ),
        CheckConstraint(
            "state in ('pending','executing','verification_required','verified','rejected','manual_review')",
            name="operation_state",
        ),
        Index(
            "uq_active_operation",
            "tenant_id",
            "shipment_id",
            unique=True,
            postgresql_where=text(
                "kind <> 'opt-out' AND state IN ('pending','executing','verification_required','manual_review')"
            ),
        ),
        Index("ix_recovery", "tenant_id", "state", "lease_until"),
    )


class Event(Scoped, Base):
    __tablename__ = "transport_event"
    shipment_id: Mapped[UUID]
    operation_id: Mapped[UUID | None]
    ndr_id: Mapped[UUID]
    event: Mapped[str]
    detail: Mapped[str | None]
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "shipment_id", "ndr_id"],
            ["ndr.tenant_id", "ndr.shipment_id", "ndr.id"],
        ),
        ForeignKeyConstraint(
            ["tenant_id", "shipment_id", "operation_id"],
            ["tms_operation.tenant_id", "tms_operation.shipment_id", "tms_operation.id"],
        ),
        Index("ix_timeline", "tenant_id", "shipment_id", "created_at"),
    )

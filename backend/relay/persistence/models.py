"""Initial tenant-scoped intake schema. Tags and encrypted envelopes are opaque."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Tenant(Base):
    __tablename__ = "tenant"
    slug: Mapped[str] = mapped_column(unique=True)
    kind: Mapped[str]
    active: Mapped[bool] = mapped_column(default=True)
    __table_args__ = (CheckConstraint("kind IN ('pilot','eval','test')", name="tenant_kind"),)


class Scoped:
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenant.id"))


class Brand(Scoped, Base):
    __tablename__ = "brand"
    external_name: Mapped[str]
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "external_name"),
    )


class Customer(Scoped, Base):
    __tablename__ = "customer"
    contact_tag: Mapped[bytes]
    suppressed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "contact_tag"),
    )


class Shipment(Scoped, Base):
    __tablename__ = "shipment"
    brand_id: Mapped[UUID]
    customer_id: Mapped[UUID]
    awb_tag: Mapped[bytes]
    awb_value_enc: Mapped[bytes]
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "awb_tag"),
        ForeignKeyConstraint(["tenant_id", "brand_id"], ["brand.tenant_id", "brand.id"]),
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"], ["customer.tenant_id", "customer.id"]
        ),
    )


class Ndr(Scoped, Base):
    __tablename__ = "ndr"
    shipment_id: Mapped[UUID]
    external_id_tag: Mapped[bytes]
    source_id_enc: Mapped[bytes | None]
    preferred_language: Mapped[str | None]
    reason: Mapped[str]
    attempt_no: Mapped[int]
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str]
    __table_args__ = (
        UniqueConstraint("tenant_id", "id"),
        UniqueConstraint("tenant_id", "external_id_tag"),
        UniqueConstraint("tenant_id", "shipment_id", "id"),
        ForeignKeyConstraint(
            ["tenant_id", "shipment_id"], ["shipment.tenant_id", "shipment.id"]
        ),
        CheckConstraint("attempt_no > 0", name="positive_attempt"),
    )

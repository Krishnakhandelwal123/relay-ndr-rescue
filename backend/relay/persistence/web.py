from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from relay.persistence.models import Base, Scoped


class Operator(Scoped, Base):
    __tablename__ = "desk_operator"
    username: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    credential: Mapped[bytes]
    lead: Mapped[bool]
    brands: Mapped[list[str]] = mapped_column(JSONB)
    active: Mapped[bool] = mapped_column(default=True)
    failures: Mapped[int] = mapped_column(default=0)
    blocked: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Access(Scoped, Base):
    __tablename__ = "web_access"
    digest: Mapped[bytes] = mapped_column(unique=True)
    kind: Mapped[str]
    operator_id: Mapped[UUID | None] = mapped_column(ForeignKey("desk_operator.id"))
    chat_id: Mapped[UUID | None] = mapped_column(ForeignKey("chat.id"))
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class BrandPolicy(Scoped, Base):
    __tablename__ = "brand_policy"
    brand_id: Mapped[UUID] = mapped_column(ForeignKey("brand.id"), unique=True)
    revision: Mapped[int]
    rules: Mapped[dict[str, object]] = mapped_column(JSONB)


class Receipt(Base):
    __tablename__ = "chat_receipt"
    chat_id: Mapped[UUID] = mapped_column(ForeignKey("chat.id"))
    token: Mapped[UUID]
    __table_args__ = (UniqueConstraint("chat_id", "token"),)

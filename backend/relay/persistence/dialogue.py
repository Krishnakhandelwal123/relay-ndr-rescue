"""A conversation is the serialization boundary for proposals, turns and timers."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKeyConstraint, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from relay.persistence.models import Base, Scoped


class EvalSecret(Scoped, Base):
    __tablename__ = "eval_secret"
    credential: Mapped[bytes]
    __table_args__ = (UniqueConstraint("tenant_id"),)


class Chat(Scoped, Base):
    __tablename__ = "chat"
    customer_id: Mapped[UUID]
    shipment_id: Mapped[UUID]
    ndr_id: Mapped[UUID]
    handle_tag: Mapped[bytes] = mapped_column(unique=True)
    handle_enc: Mapped[bytes]
    memory: Mapped[bytes]
    state: Mapped[str]
    language: Mapped[str]
    outcome: Mapped[str | None]
    owner: Mapped[str] = mapped_column(default="bot")
    operator: Mapped[UUID | None]
    epoch: Mapped[int] = mapped_column(default=0)
    version: Mapped[int] = mapped_column(default=0)
    revision: Mapped[int] = mapped_column(default=0)
    active: Mapped[UUID | None]
    pending: Mapped[UUID | None]
    turn: Mapped[UUID | None]
    lease: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reminder: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reminded: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (
        UniqueConstraint("tenant_id", "ndr_id"),
        UniqueConstraint("tenant_id", "id"),
        ForeignKeyConstraint(
            ["tenant_id", "customer_id"], ["customer.tenant_id", "customer.id"]
        ),
        ForeignKeyConstraint(
            ["tenant_id", "shipment_id", "ndr_id"],
            ["ndr.tenant_id", "ndr.shipment_id", "ndr.id"],
        ),
        Index("ix_due_chat", "tenant_id", "reminder", "lease"),
    )


def chat_fk() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["tenant_id", "chat_id"], ["chat.tenant_id", "chat.id"])


class Message(Scoped, Base):
    __tablename__ = "chat_message"
    chat_id: Mapped[UUID]
    sequence: Mapped[int]
    role: Mapped[str]
    content: Mapped[bytes]
    template: Mapped[str | None]
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    model_ms: Mapped[int] = mapped_column(default=0)
    provider_status: Mapped[str | None]
    __table_args__ = (chat_fk(), UniqueConstraint("chat_id", "sequence"))


class Proposal(Scoped, Base):
    __tablename__ = "chat_proposal"
    chat_id: Mapped[UUID]
    revision: Mapped[int]
    epoch: Mapped[int]
    kind: Mapped[str]
    payload: Mapped[bytes]
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_by: Mapped[UUID | None] = mapped_column(unique=True)
    invalidated: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (chat_fk(), UniqueConstraint("chat_id", "revision"))

"""Isolated, flag-gated synchronous sandbox entry points and recovery."""

import asyncio
import hashlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert

from relay.application.agent import Agent, tag
from relay.application.ledger import Ledger
from relay.config import Settings
from relay.integrations.tms import TMS, Fault
from relay.intelligence.provider import provider
from relay.persistence.db import Database
from relay.persistence.dialogue import Chat, EvalSecret
from relay.persistence.models import Tenant
from relay.persistence.transport import Operation
from relay.security.vault import Vault

router = APIRouter(prefix="/api/eval/conversations")


class Body(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, hide_input_in_errors=True, str_strip_whitespace=True
    )


class Begin(Body):
    awb: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    tms_api_key: SecretStr = Field(min_length=1, max_length=512)


class Text(Body):
    text: str = Field(min_length=1, max_length=2000)


class Replies(BaseModel):
    messages: list[Text]


class Started(Replies):
    conversation_id: str


def secret(config: Settings) -> bytes:
    if not config.tms_vault_hex:
        raise Fault("unavailable")
    value = bytes.fromhex(config.tms_vault_hex.get_secret_value())
    if len(value) != 32:
        raise Fault("unavailable")
    return value


async def provision(db: Database, config: Settings, key: SecretStr) -> UUID:
    root = secret(config)
    raw = key.get_secret_value()
    if not raw.isascii() or not raw.isprintable() or " " in raw:
        raise Fault("validation")
    slug = "eval-" + hashlib.sha256(raw.encode()).hexdigest()
    async with db.transaction() as s:
        await s.execute(insert(Tenant).values(kind="eval", slug=slug).on_conflict_do_nothing())
        tid = await s.scalar(
            select(Tenant.id)
            .where(Tenant.slug == slug, Tenant.kind == "eval", Tenant.active)
            .with_for_update()
        )
        if not tid:
            raise Fault("missing")
        await s.execute(
            insert(EvalSecret)
            .values(tenant_id=tid, credential=Vault(tid, root).seal("sandbox", raw.encode()))
            .on_conflict_do_nothing()
        )
        return tid


@asynccontextmanager
async def session(db: Database, config: Settings, tid: UUID) -> AsyncIterator[Agent]:
    vault = Vault(tid, secret(config))
    async with db.transaction() as s:
        data = await s.scalar(
            select(EvalSecret.credential)
            .join(Tenant)
            .where(EvalSecret.tenant_id == tid, Tenant.active, Tenant.kind == "eval")
        )
        if not data:
            raise Fault("missing")
    key = SecretStr(vault.open("sandbox", data).decode())
    async with TMS(db, tid, key) as client:
        yield Agent(Ledger(client, vault), provider(config), config.brand_rules)


@asynccontextmanager
async def boundary() -> AsyncIterator[None]:
    try:
        async with asyncio.timeout(110):
            yield
    except Fault as error:
        status = {
            "missing": 404,
            "validation": 422,
            "authentication": 403,
            "conflict": 409,
            "closed": 409,
            "deadline": 504,
        }.get(error.code, 503)
        raise HTTPException(status) from None
    except TimeoutError:
        raise HTTPException(504) from None
    except Exception:
        raise HTTPException(503) from None


@router.post("")
async def begin(body: Begin, request: Request) -> Started:
    db = request.app.state.database
    config = request.app.state.config
    async with boundary():
        tid = await provision(db, config, body.tms_api_key)
        async with session(db, config, tid) as agent:
            handle, replies = await agent.start(body.awb)
            return Started(conversation_id=handle, messages=[Text(text=t) for t in replies])
    raise HTTPException(503)


@router.post("/{id}/messages")
async def respond(id: str, body: Text, request: Request) -> Replies:
    db = request.app.state.database
    async with boundary():
        async with db.transaction() as s:
            row = (
                await s.execute(
                    select(Chat.tenant_id, Chat.id).where(Chat.handle_tag == tag(id))
                )
            ).one_or_none()
        if not row:
            raise Fault("missing")
        async with session(db, request.app.state.config, row[0]) as agent:
            replies = await agent.receive(row[1], body.text)
            return Replies(messages=[Text(text=t) for t in replies])
    raise HTTPException(503)


async def sweep(db: Database, config: Settings) -> None:
    now = datetime.now(UTC)
    async with db.transaction() as s:
        due = (
            await s.execute(
                select(Chat.tenant_id, Chat.id)
                .join(EvalSecret, EvalSecret.tenant_id == Chat.tenant_id)
                .where(
                    or_(
                        Chat.reminder <= now,
                        Chat.lease <= now,
                        (Chat.lease.is_(None) & Chat.pending.is_not(None)),
                    )
                )
                .order_by(Chat.reminder.asc().nulls_last())
                .limit(100)
            )
        ).all()
        # STOP may replace the chat's pending pointer during an in-flight booking.
        # Recover that displaced operation independently, without sending any reply.
        displaced = (
            await s.execute(
                select(Operation.tenant_id, Operation.id)
                .join(EvalSecret, EvalSecret.tenant_id == Operation.tenant_id)
                .where(
                    Operation.state.in_(("pending", "executing", "verification_required")),
                    or_(Operation.lease_until.is_(None), Operation.lease_until <= now),
                    ~select(Chat.id).where(Chat.pending == Operation.id).exists(),
                )
                .limit(20)
            )
        ).all()
    for tid, oid in displaced:
        try:
            async with session(db, config, tid) as agent:
                await agent.ledger.execute(oid)
        except Exception:
            logging.error("tms_cycle_failed")
    for tid, cid in due:
        try:
            async with session(db, config, tid) as agent:
                await agent.resume_due(cid)
        except Exception:
            logging.error("tms_cycle_failed")


async def scheduler(db: Database, config: Settings) -> None:
    while True:
        try:
            await sweep(db, config)
        except Exception:
            logging.error("tms_cycle_failed")
        await asyncio.sleep(10)

"""Local, scoped projections. Projection polling never consumes a TMS permit."""

import secrets
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from relay.api.access import Json, User, access, database, now, tenant
from relay.api.access import router as router
from relay.application.agent import Agent, record, tag
from relay.application.dialogue import Rules
from relay.application.ledger import Ledger, matches
from relay.integrations.tms import TMS, Fault, Snapshot
from relay.intelligence.provider import provider
from relay.persistence.dialogue import Chat, Message, Proposal
from relay.persistence.models import Brand, Customer, Ndr, Shipment
from relay.persistence.quota import Budget, Permit
from relay.persistence.transport import Event, Operation, Scan
from relay.persistence.web import Access, BrandPolicy, Operator
from relay.policy.transport import IST, Reattempt, decode
from relay.security.vault import Vault


def vault(request: Request) -> Vault:
    key = request.app.state.config.tms_vault_hex
    if not key:
        raise HTTPException(503)
    return Vault(tenant(request), bytes.fromhex(key.get_secret_value()))


@asynccontextmanager
async def service(request: Request) -> AsyncIterator[Agent]:
    config = request.app.state.config
    if not config.tms_api_key:
        raise HTTPException(503)
    factory = getattr(request.app.state, "pilot_client", TMS)
    try:
        async with factory(database(request), tenant(request), config.tms_api_key) as client:
            yield Agent(Ledger(client, vault(request)), provider(config), config.brand_rules)
    except Fault as err:
        raise HTTPException(
            409 if err.code in ("conflict", "closed", "missing") else 503
        ) from None


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brand: str = ""
    reason: str = ""
    language: str = ""
    start: date | None = None
    end: date | None = Field(default=None, lt=date.max)
    search: str = Field(default="", max_length=128)
    status: str = ""
    owner: str = ""
    age: int = Field(default=0, ge=0, le=5256000)
    write: str = ""
    outcome: str = ""
    page: int = Field(1, ge=1, le=100000)
    view: Literal["all", "chat", "review", "escalations", "uncertain", "late"] = "all"


def scope(u: Operator) -> Any:
    return (Brand.tenant_id == u.tenant_id) & (
        Brand.external_name.in_(u.brands) if u.brands else Brand.id.is_not(None)
    )


def source(
    u: Operator, q: Filters, v: Vault
) -> Select[Ndr, Shipment, Brand, Chat, Customer, Operation, str]:
    latest = (
        select(Operation.id)
        .where(Operation.ndr_id == Ndr.id)
        .order_by(Operation.created_at.desc())
        .limit(1)
        .correlate(Ndr)
        .scalar_subquery()
    )
    language = func.coalesce(Chat.language, Ndr.preferred_language, "unknown")
    status = func.coalesce(Chat.state, Ndr.status)
    stmt = (
        select(Ndr, Shipment, Brand, Chat, Customer, Operation, Operator.name)
        .select_from(Ndr)
        .join(Shipment, Shipment.id == Ndr.shipment_id)
        .join(Brand, Brand.id == Shipment.brand_id)
        .join(Customer, Customer.id == Shipment.customer_id)
        .outerjoin(Chat, Chat.ndr_id == Ndr.id)
        .outerjoin(Operator, Operator.id == Chat.operator)
        .outerjoin(
            Operation,
            Operation.ndr_id == Ndr.id
            if q.view in ("review", "uncertain")
            else Operation.id == latest,
        )
        .where(scope(u), Ndr.tenant_id == u.tenant_id)
    )
    if q.start:
        stmt = stmt.where(Ndr.attempted_at >= datetime.combine(q.start, time.min, IST))
    if q.end:
        stmt = stmt.where(
            Ndr.attempted_at < datetime.combine(q.end, time.min, IST) + timedelta(days=1)
        )
    for k, col in [
        (q.brand, Brand.external_name),
        (q.reason, Ndr.reason),
        (q.language, language),
        (q.status, status),
        (q.write, Operation.state),
        (q.outcome, Chat.outcome),
    ]:
        if k:
            stmt = stmt.where(col == k)
    if q.search:
        stmt = stmt.where(Shipment.awb_tag == v.tag("awb", q.search.strip()))
    if q.owner == "mine":
        stmt = stmt.where(Chat.operator == u.id)
    if q.owner == "free":
        stmt = stmt.where(Chat.operator.is_(None))
    if q.age:
        stmt = stmt.where(Ndr.attempted_at <= now() - timedelta(minutes=q.age))
    if q.view == "chat":
        stmt = stmt.where(Chat.id.is_not(None))
    if q.view == "review":
        stmt = stmt.where(Operation.id.is_not(None))
    if q.view == "uncertain":
        stmt = stmt.where(Operation.state.in_(UNCERTAIN))
    if q.view == "escalations":
        stmt = stmt.where(Chat.owner == "desk", Customer.suppressed_at.is_(None))
    if q.view == "late":
        stmt = stmt.where(
            Chat.id.is_(None),
            Ndr.status == "open",
            Customer.suppressed_at.is_(None),
            Ndr.attempted_at < now() - timedelta(minutes=30),
        )
    return stmt


UNCERTAIN = ("manual_review", "verification_required", "executing")


def operation(op: Operation | None) -> Json | None:
    if not op:
        return None
    return dict(
        id=op.id,
        kind=op.kind,
        state=op.state,
        attempts=op.attempts,
        checks=op.checks,
        issued=op.created_at,
        dispatch=op.dispatched_at,
        finished=op.finished_at,
        error=op.last_error,
    )


def project(
    v: Vault,
    u: Operator,
    n: Ndr,
    a: Shipment,
    b: Brand,
    c: Chat | None,
    customer: Customer,
    op: Operation | None,
    name: str | None,
) -> Json:
    ref = v.open(f"awb:{a.id}", a.awb_value_enc).decode()
    return dict(
        id=n.id,
        ref="•••• " + ref[-4:] if len(ref) > 4 else "••••",
        brand=b.external_name,
        reason=n.reason,
        language=c.language if c else n.preferred_language or "unknown",
        attempt=n.attempt_no,
        at=n.attempted_at,
        status=c.state if c else n.status,
        owner=c.owner if c else None,
        assigned=name,
        mine=bool(c and c.operator == u.id),
        stopped=bool(customer.suppressed_at),
        outcome=c.outcome if c else None,
        op=operation(op),
        active=bool(c),
    )


@router.get("/ops/session")
async def profile(request: Request, u: User) -> Json:
    async with database(request).transaction() as s:
        brands = (
            await s.scalars(
                select(Brand.external_name).where(scope(u)).order_by(Brand.external_name)
            )
        ).all()
        budget = await s.scalar(select(Budget).where(Budget.tenant_id == u.tenant_id))
        scan = await s.scalar(
            select(Scan.completed).where(Scan.tenant_id == u.tenant_id, Scan.feed == "open")
        )
        permits = await s.scalar(
            select(func.count())
            .select_from(Permit)
            .join(Budget)
            .where(
                Budget.tenant_id == u.tenant_id, Permit.granted > now() - timedelta(seconds=60)
            )
        )
        health = "Unknown"
        if budget:
            if budget.blocked_until and budget.blocked_until > now():
                health = "Throttled"
            elif budget.last_error:
                health = "Degraded"
            elif budget.last_success and budget.last_success > now() - timedelta(minutes=10):
                health = "Healthy"
        return dict(
            scope=u.id,
            name=u.name,
            lead=u.lead,
            brands=brands,
            health=health,
            permits=permits,
            last=budget.last_success if budget else None,
            scan=scan,
            mode="Synthetic" if request.app.state.config.relay_env == "test" else "Sandbox",
        )


@router.post("/ops/cases")
async def cases(request: Request, u: User, q: Filters) -> Json:
    v = vault(request)
    stmt = source(u, q, v)
    async with database(request).transaction() as s:
        count = await s.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = await s.execute(
            stmt.order_by(
                Operation.state.in_(UNCERTAIN).desc().nullslast()
                if q.view in ("review", "uncertain")
                else (Chat.owner == "desk").desc().nullslast(),
                Ndr.attempted_at.desc(),
                Ndr.id,
                Operation.id,
            )
            .limit(15)
            .offset((q.page - 1) * 15)
        )
        return dict(total=count, items=[project(v, u, *row) for row in rows])


@router.post("/ops/overview")
async def overview(request: Request, u: User, q: Filters) -> Json:
    # Cohort contains identifiers and times only. Keep customer details out of analytics.
    cohort = (
        source(u, q, vault(request))
        .with_only_columns(
            Ndr.id.label("nid"),
            Ndr.shipment_id.label("sid"),
            Ndr.attempted_at.label("at"),
            Ndr.reason,
            Chat.id.label("cid"),
            Chat.owner,
            Customer.id.label("customer"),
            Customer.suppressed_at,
            Ndr.status,
            Chat.state,
        )
        .subquery()
    )
    async with database(request).transaction() as s:
        rows = (await s.execute(select(cohort))).all()
        dialogue = (
            await s.execute(
                select(cohort.c.sid, cohort.c.customer, Message.role, Message.template)
                .select_from(cohort)
                .join(Message, Message.chat_id == cohort.c.cid)
                .where((Message.role == "customer") | (Message.template == "opening"))
                .distinct()
            )
        ).all()
        actions = (
            await s.execute(
                select(cohort.c.sid, Operation.state, Operation.kind, Operation.finished_at)
                .select_from(cohort)
                .join(Operation, Operation.ndr_id == cohort.c.nid)
            )
        ).all()
    contacted = {r.sid for r in dialogue if r.template == "opening"}
    answered = {r.sid for r in dialogue if r.role == "customer"} & contacted
    anchor: dict[UUID, datetime] = {}
    daily: Counter[str] = Counter()
    for row in rows:
        anchor[row.sid] = min(anchor.get(row.sid, row.at), row.at)
        daily[row.at.astimezone(IST).date().isoformat()] += 1
    resolved: dict[UUID, float] = {}
    for a in actions:
        if (
            a.state == "verified"
            and a.kind != "opt-out"
            and a.finished_at
            and a.finished_at >= anchor[a.sid]
        ):
            resolved[a.sid] = min(
                resolved.get(a.sid, float("inf")),
                (a.finished_at - anchor[a.sid]).total_seconds(),
            )

    def percentile(f: float) -> float | None:
        times = sorted(resolved.values())
        if not times:
            return None
        index = (len(times) - 1) * f
        i = int(index)
        return round(times[i] + (times[min(i + 1, len(times) - 1)] - times[i]) * (index - i), 1)

    return dict(
        events=len(rows),
        shipments=len(anchor),
        contacted=len({r.customer for r in dialogue if r.template == "opening"}),
        opened=len(contacted),
        answered=len(answered),
        resolved=sum(r.state == "resolved" for r in rows),
        verified=sum(
            a.state == "verified" and a.kind in ("address", "reattempt", "payment-mode")
            for a in actions
        ),
        escalations=sum(r.owner == "desk" and not r.suppressed_at for r in rows),
        uncertain=sum(a.state in UNCERTAIN for a in actions),
        late=sum(
            r.cid is None
            and r.status == "open"
            and not r.suppressed_at
            and r.at < now() - timedelta(minutes=30)
            for r in rows
        ),
        median=percentile(0.5),
        p90=percentile(0.9),
        measured=len(resolved),
        reasons=Counter(r.reason for r in rows),
        daily=[dict(day=k, count=v) for k, v in sorted(daily.items())],
        updated=now(),
    )


async def case(s: AsyncSession, u: Operator, nid: UUID, v: Vault) -> tuple[Json, Chat | None]:
    row = (await s.execute(source(u, Filters(), v).where(Ndr.id == nid))).one_or_none()
    if not row:
        raise HTTPException(404)
    return project(v, u, *row), row[3]


async def transcript(s: AsyncSession, c: Chat, v: Vault, staff: bool) -> list[Json]:
    import re

    messages = []
    for m in await s.scalars(
        select(Message)
        .where(Message.chat_id == c.id, Message.tenant_id == c.tenant_id)
        .order_by(Message.sequence)
    ):
        value = v.open(f"message:{m.id}", m.content).decode()
        if staff and m.role == "customer":
            # Only known delivery phrases are safe to show verbatim on desk surfaces.
            if not re.fullmatch(
                r"(?:yes|no|correct|please|tomorrow|morning|afternoon|evening|instead|today|day after tomorrow|human|stop|return it|pay online|confirm|delivery|kal|shaam|subah|haan|nahi|parso|कल|सुबह|शाम|हाँ|नहीं|நாளை|காலை|மாலை|ஆம்|சரி|[ ,.!?।]|\d{4}-\d\d-\d\d)+",
                value,
                re.I,
            ):
                value = "Customer details hidden"
        if staff and m.template == "address":
            value = "Address summary sent · details protected"
        messages.append(
            dict(
                sequence=m.sequence,
                role=m.role,
                text=value,
                at=m.created_at,
                template=m.template,
            )
        )
    return messages


def context(c: Chat) -> Json:
    return dict(
        version=c.version,
        epoch=c.epoch,
        proposal=c.active,
        revision=c.revision,
        pending=bool(c.pending or c.turn),
        reminded=c.reminded,
    )


@router.get("/ops/cases/{nid}")
async def detail(request: Request, u: User, nid: UUID) -> Json:
    async with service(request) as agent, agent.db.transaction() as s:
        data, c = await case(s, u, nid, agent.vault)
        data["history"] = [
            operation(op)
            for op in await s.scalars(
                select(Operation)
                .where(Operation.ndr_id == nid)
                .order_by(Operation.created_at.desc())
            )
        ]
        data["events"] = [
            dict(event=e.event, at=e.created_at)
            for e in await s.scalars(
                select(Event)
                .where(Event.tenant_id == u.tenant_id, Event.ndr_id == nid)
                .order_by(Event.created_at, Event.id)
            )
        ]
        if c:
            m = agent.memory(c)
            p = await s.scalar(
                select(Proposal)
                .where(Proposal.chat_id == c.id)
                .order_by(Proposal.revision.desc())
                .limit(1)
            )
            if p:
                change = decode(p.kind, agent.vault.open(f"proposal:{p.id}", p.payload))
                data["change"] = dict(
                    kind=p.kind,
                    summary=f"{change.date} · {change.slot}"
                    if isinstance(change, Reattempt)
                    else None,
                    status="Confirmed"
                    if p.confirmed_by
                    else "Superseded"
                    if p.invalidated
                    else "Expired"
                    if p.expires <= now()
                    else "Awaiting confirmation",
                )
            data.update(
                context(c),
                messages=await transcript(s, c, agent.vault, True),
                templates={k: m.render(k) for k in ("human", "clarify", "redirect")},
            )
        return data


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["open", "invite", "take", "resume", "release", "reply"]
    version: int
    epoch: int
    template: Literal["human", "clarify", "redirect"] | None = None


@router.post("/ops/cases/{nid}")
async def command(request: Request, u: User, nid: UUID, body: Command) -> Json:
    async with service(request) as agent:
        async with agent.db.transaction() as s:
            _, c = await case(s, u, nid, agent.vault)
        if body.action == "open":
            await agent.open_ingested(nid)
            return {"ok": True}
        if not c:
            raise HTTPException(409)
        expected = body.version, body.epoch
        if body.action == "invite":
            if not u.lead:
                raise HTTPException(403)
            async with agent.locked(c.id) as (s, c, customer):
                agent.check(c, customer, expected)
                token = secrets.token_urlsafe(32)
                await s.execute(
                    delete(Access).where(Access.chat_id == c.id, Access.kind == "invite")
                )
                s.add(
                    Access(
                        kind="invite",
                        chat_id=c.id,
                        tenant_id=u.tenant_id,
                        digest=tag(token),
                        expires=now() + timedelta(minutes=30),
                    )
                )
                record(s, c, "invitation_created")
            return {"token": token}
        if body.action == "take":
            await agent.takeover(c.id, u.id, expected)
        elif body.action == "reply":
            if not body.template:
                raise HTTPException(422)
            await agent.operator_send(c.id, u.id, body.template, expected)
        else:
            await agent.release(c.id, u.id, expected, body.action == "resume")
        return {"ok": True}


@router.post("/ops/operations/{oid}/verify")
async def verify(request: Request, u: User, oid: UUID) -> Json:
    async with service(request) as agent:
        async with agent.db.transaction() as s:
            op = await s.get(Operation, oid)
            if not op or op.tenant_id != u.tenant_id:
                raise HTTPException(404)
            await case(s, u, op.ndr_id, agent.vault)
            shipment = await s.get(Shipment, op.shipment_id)
            assert shipment
            if not op.baseline:
                return {"result": "No dispatch baseline available"}
            awb = agent.vault.open(f"awb:{shipment.id}", shipment.awb_value_enc).decode()
            before = Snapshot.model_validate_json(
                agent.vault.open(f"before:{oid}", op.baseline)
            )
            change = decode(op.kind, agent.vault.open(f"body:{oid}", op.payload_enc))
        snapshot = await agent.client.shipment(awb)
        return {
            "result": "Current evidence matches the requested change"
            if matches(before, snapshot, change)
            else "Inconclusive evidence. Keep this case on hold."
        }


async def customer_id(request: Request) -> UUID:
    token = await access(request, "chat")
    if not token.chat_id or request.headers.get("x-chat-scope") != str(token.id):
        raise HTTPException(401)
    return token.chat_id


@router.get("/chat/thread")
async def thread(request: Request) -> Json:
    cid = await customer_id(request)
    async with service(request) as agent, agent.db.transaction() as s:
        c = await s.get(Chat, cid)
        if not c or c.tenant_id != agent.t:
            raise HTTPException(403)
        customer = await s.get(Customer, c.customer_id)
        assert customer
        name = await s.scalar(
            select(Brand.external_name)
            .join(Shipment, Shipment.brand_id == Brand.id)
            .where(Shipment.id == c.shipment_id)
        )
        m = agent.memory(c)
        today = now().astimezone(IST).date()
        dates = [today + timedelta(days=i) for i in range(4)]
        return dict(
            context(c),
            brand=name,
            owner=c.owner,
            status=c.state,
            language=c.language,
            languages=m.rules.languages,
            reason=m.reason,
            actions=m.rules.actions,
            missing=m.missing,
            stopped=bool(customer.suppressed_at),
            messages=await transcript(s, c, agent.vault, False),
            dates=[d for d in dates if d.weekday() != 6],
            slots=[m.render(k) for k in ("morning", "afternoon", "evening")],
        )


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=2000)
    token: UUID
    version: int
    epoch: int
    proposal: UUID | None


@router.post("/chat/messages")
async def message(request: Request, body: Turn) -> Json:
    cid = await customer_id(request)
    async with service(request) as agent:
        await agent.receive(
            cid, body.text, web=(body.token, body.version, body.epoch, body.proposal)
        )
    return {"ok": True}


@router.get("/ops/brands")
async def brands(request: Request, u: User) -> Json:
    async with database(request).transaction() as s:
        rows = await s.execute(
            select(Brand, BrandPolicy)
            .outerjoin(BrandPolicy, BrandPolicy.brand_id == Brand.id)
            .where(scope(u))
            .order_by(Brand.external_name)
        )
        return {
            "items": [
                dict(
                    id=b.id,
                    name=b.external_name,
                    revision=p.revision if p else 0,
                    rules=p.rules
                    if p
                    else Rules.model_validate(
                        request.app.state.config.brand_rules.get(b.external_name, {})
                    ).model_dump(),
                )
                for b, p in rows
            ]
        }


class Update(BaseModel):
    rules: Rules
    revision: int


@router.post("/ops/brands/{bid}")
async def settings(request: Request, u: User, bid: UUID, body: Update) -> Json:
    if not u.lead:
        raise HTTPException(403)
    async with database(request).transaction() as s:
        brand = await s.scalar(select(Brand).where(scope(u), Brand.id == bid).with_for_update())
        if not brand:
            raise HTTPException(404)
        p = await s.scalar(
            select(BrandPolicy).where(
                BrandPolicy.brand_id == bid, BrandPolicy.tenant_id == u.tenant_id
            )
        )
        if (p.revision if p else 0) != body.revision:
            raise HTTPException(409)
        if not p:
            p = BrandPolicy(brand_id=bid, tenant_id=u.tenant_id)
            s.add(p)
        p.rules = body.rules.model_dump(mode="json")
        p.revision = body.revision + 1
    return {"ok": True}


@router.get("/ops/report")
async def report(u: User) -> Json:
    import json
    from pathlib import Path

    if not u.lead:
        raise HTTPException(403)
    return {
        "report": json.loads(
            (Path(__file__).parent / "fallback.json").read_text(encoding="utf8")
        )
    }

"""Transactional inbox, fenced proposal consumption and in-app delivery."""

import asyncio
import hashlib
import secrets
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from relay.application.dialogue import Action, Memory, Rules, decide
from relay.application.ingestion import Intake
from relay.application.ledger import Ledger
from relay.integrations.tms import Fault
from relay.intelligence.extract import clean, detect, guard
from relay.intelligence.phrases import say
from relay.intelligence.provider import Local, Provider
from relay.persistence.dialogue import Chat, Message, Proposal
from relay.persistence.models import Brand, Customer, Ndr, Shipment, Tenant
from relay.persistence.transport import Event, Operation
from relay.persistence.web import BrandPolicy, Receipt
from relay.policy.transport import ROUTES, AuthorizedAction, OptOut, Reattempt, decode
from relay.security.vault import Vault


def tag(handle: str) -> bytes:
    return hashlib.sha256(handle.encode()).digest()


def record(s: AsyncSession, c: Chat, event: str) -> None:
    s.add(Event(tenant_id=c.tenant_id, shipment_id=c.shipment_id, ndr_id=c.ndr_id, event=event))


def state(s: AsyncSession, c: Chat, name: str) -> None:
    c.state = name
    record(s, c, "chat_" + name)


class Agent:
    def __init__(
        self,
        ledger: Ledger,
        model: Provider | None = None,
        brands: dict[str, dict[str, object]] | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self.ledger = ledger
        self.client = ledger.tms
        self.vault: Vault = ledger.vault
        self.t = ledger.tenant
        self.db = ledger.db
        self.model = model or Local()
        self.brands = brands or {}
        self.now = clock

    def memory(self, c: Chat) -> Memory:
        return Memory.model_validate_json(self.vault.open(f"context:{c.id}", c.memory))

    def save(self, c: Chat, m: Memory) -> None:
        c.memory = self.vault.seal(f"context:{c.id}", m.model_dump_json().encode())
        c.language = m.language

    def log(
        self, s: AsyncSession, c: Chat, role: str, body: str, template: str | None = None
    ) -> Message:
        c.version += 1
        mid = uuid4()
        msg = Message(
            id=mid,
            created_at=self.now(),
            tenant_id=self.t,
            chat_id=c.id,
            role=role,
            sequence=c.version,
            content=self.vault.seal(f"message:{mid}", body.encode()),
            template=template,
        )
        s.add(msg)
        record(s, c, "message_" + role)
        return msg

    @asynccontextmanager
    async def locked(self, cid: UUID) -> AsyncIterator[tuple[AsyncSession, Chat, Customer]]:
        async with self.db.transaction() as s:
            tenant = await s.get(Tenant, self.t, with_for_update=True)
            customer_id = await s.scalar(
                select(Chat.customer_id).where(Chat.id == cid, Chat.tenant_id == self.t)
            )
            if not customer_id or not tenant or not tenant.active:
                raise Fault("missing")
            customer = await s.get(Customer, customer_id, with_for_update=True)
            chat = await s.get(Chat, cid, with_for_update=True)
            assert chat and customer
            yield s, chat, customer

    async def start(self, awb: str) -> tuple[str, list[str]]:
        rows = await self.client.lookup(awb)
        opened = [r for r in rows if r.status == "open"]
        if len(opened) != 1:
            raise Fault("conflict")
        report = opened[0]
        snapshot = await self.client.shipment(awb)
        if snapshot.brand != report.brand or snapshot.status != "NDR" or snapshot.next_attempt:
            raise Fault("conflict")
        rules = Rules.model_validate(self.brands.get(report.brand, {}))
        async with self.db.transaction() as s:
            await Intake(self.client, self.vault).store(s, [report], "open")
            n = await s.scalar(
                select(Ndr).where(
                    Ndr.tenant_id == self.t,
                    Ndr.external_id_tag == self.vault.tag("ndr", report.ndr_id),
                )
            )
            if not n or n.status != "open":
                raise Fault("closed")
            shipment = await s.get(Shipment, n.shipment_id)
            assert shipment
            customer = await s.get(Customer, shipment.customer_id, with_for_update=True)
            assert customer
            if snapshot.opted_out:
                customer.suppressed_at = customer.suppressed_at or self.now()
            return await self.opening(s, n, shipment, customer, rules)

    async def open_ingested(self, nid: UUID) -> UUID:
        """Create one local inbox entry. This does not contact the customer."""
        async with self.db.transaction() as s:
            tenant = await s.get(Tenant, self.t, with_for_update=True)
            n = await s.get(Ndr, nid, with_for_update=True)
            if (
                not tenant
                or not tenant.active
                or not n
                or n.tenant_id != self.t
                or n.status != "open"
            ):
                raise Fault("closed")
            shipment = await s.get(Shipment, n.shipment_id)
            assert shipment
            customer = await s.get(Customer, shipment.customer_id, with_for_update=True)
            brand = await s.get(Brand, shipment.brand_id)
            assert customer and brand
            policy = await s.scalar(
                select(BrandPolicy).where(
                    BrandPolicy.tenant_id == self.t, BrandPolicy.brand_id == brand.id
                )
            )
            rules = Rules.model_validate(
                policy.rules if policy else self.brands.get(brand.external_name, {})
            )
            await self.opening(s, n, shipment, customer, rules)
            cid = await s.scalar(
                select(Chat.id).where(Chat.tenant_id == self.t, Chat.ndr_id == n.id)
            )
            assert cid
            return cid

    async def opening(
        self, s: AsyncSession, n: Ndr, shipment: Shipment, customer: Customer, rules: Rules
    ) -> tuple[str, list[str]]:
        existing = await s.scalar(
            select(Chat).where(Chat.tenant_id == self.t, Chat.ndr_id == n.id)
        )
        if existing:
            handle = self.vault.open(f"handle:{existing.id}", existing.handle_enc).decode()
            first = await s.scalar(
                select(Message).where(
                    Message.chat_id == existing.id,
                    Message.sequence == 1,
                    Message.role == "bot",
                )
            )
            if customer.suppressed_at or existing.owner != "bot" or not first:
                return handle, []
            return handle, [self.vault.open(f"message:{first.id}", first.content).decode()]
        handle = secrets.token_urlsafe(32)
        cid = uuid4()
        lang = (
            n.preferred_language
            if n.preferred_language in rules.languages
            else rules.languages[0]
        )
        m = Memory(
            language=lang,
            reason=n.reason,
            rules=rules,
            address_mode=n.reason == "ADDRESS_ISSUE",
        )
        c = Chat(
            id=cid,
            tenant_id=self.t,
            customer_id=customer.id,
            ndr_id=n.id,
            shipment_id=shipment.id,
            handle_tag=tag(handle),
            handle_enc=self.vault.seal(f"handle:{cid}", handle.encode()),
            state="initiated",
        )
        self.save(c, m)
        s.add(c)
        await s.flush()
        record(s, c, "chat_initiated")
        if customer.suppressed_at:
            state(s, c, "opted_out")
            return handle, []
        if n.reason not in REASONS or (
            n.preferred_language and n.preferred_language not in rules.languages
        ):
            self.escalate(s, c)
            return handle, []
        opening = m.render(n.reason)
        if rules.tone == "warm":
            opening = m.render("thanks") + opening
        if not n.preferred_language:
            opening += " " + " / ".join(CHOICES[x] for x in rules.languages)
        self.log(s, c, "bot", opening, "opening")
        state(s, c, "waiting")
        c.reminder = self.now() + timedelta(minutes=rules.remind_minutes)
        return handle, [opening]

    async def invalidate(self, s: AsyncSession, c: Chat) -> None:
        if c.active:
            p = await s.get(Proposal, c.active)
            assert p
            p.invalidated = True
            c.active = None
            record(s, c, "proposal_replaced")

    def escalate(self, s: AsyncSession, c: Chat) -> None:
        c.reminder = None
        c.epoch += 1
        c.owner = "desk"
        c.turn = c.lease = None
        state(s, c, "escalated")

    def check(self, c: Chat, customer: Customer, expected: tuple[int, int] | None) -> None:
        if expected and (
            expected != (c.version, c.epoch)
            or customer.suppressed_at
            or c.state in ("closed", "resolved", "opted_out")
        ):
            raise Fault("conflict")

    async def release(
        self, cid: UUID, operator: UUID, expected: tuple[int, int], resume: bool
    ) -> None:
        async with self.locked(cid) as (s, c, customer):
            self.check(c, customer, expected)
            if c.operator != operator or c.owner != "human":
                raise Fault("conflict")
            if resume and (
                c.pending
                or await s.scalar(
                    select(Operation.id).where(
                        Operation.shipment_id == c.shipment_id,
                        Operation.state.in_(
                            ("manual_review", "executing", "pending", "verification_required")
                        ),
                    )
                )
            ):
                raise Fault("conflict")
            await self.invalidate(s, c)
            c.operator = None
            self.escalate(s, c)
            if resume:
                m = self.memory(c)
                self.save(
                    c,
                    Memory(
                        language=m.language,
                        reason=m.reason,
                        rules=m.rules,
                        address_mode=m.reason == "ADDRESS_ISSUE",
                    ),
                )
                c.owner = "bot"
                c.outcome = None
                state(s, c, "collecting")
            record(s, c, "ai_resumed" if resume else "released")

    async def takeover(
        self, cid: UUID, operator: UUID, expected: tuple[int, int] | None = None
    ) -> None:
        async with self.locked(cid) as (s, c, customer):
            self.check(c, customer, expected)
            if c.operator and c.operator != operator:
                raise Fault("conflict")
            await self.invalidate(s, c)
            self.escalate(s, c)
            c.operator = operator
            c.owner = "human"
            if customer.suppressed_at:
                state(s, c, "opted_out")
            record(s, c, "takeover")

    async def operator_send(
        self,
        cid: UUID,
        operator: UUID,
        template: Literal["human", "clarify", "redirect"],
        expected: tuple[int, int] | None = None,
    ) -> list[str]:
        async with self.locked(cid) as (s, c, customer):
            self.check(c, customer, expected)
            if (
                c.owner != "human"
                or c.operator != operator
                or template not in ("human", "clarify", "redirect")
            ):
                raise Fault("conflict")
            if customer.suppressed_at:
                return []
            body = self.memory(c).render(template)
            self.log(s, c, "operator", body, template)
            return [body]

    async def resume_due(self, cid: UUID) -> None:
        async with self.locked(cid) as (_, c, _customer):
            now = self.now()
            if c.lease and c.lease > now:
                return
            turn, pending = c.turn, c.pending
            if turn or pending:
                c.lease = now + timedelta(seconds=110)
        if turn:
            await self.process(cid, turn)
        elif pending:
            await self.finish(cid, pending)
        else:
            await self.remind(cid)

    async def remind(self, cid: UUID) -> None:
        async with self.locked(cid) as (s, c, customer):
            if not c.reminder or c.reminder > self.now():
                return
            c.reminder = None
            if c.owner != "bot" or customer.suppressed_at or c.state != "waiting":
                return
            if c.reminded:
                c.outcome = "no_reply"
                self.escalate(s, c)
                return
            m = self.memory(c)
            self.log(s, c, "bot", m.render("reminder"), "reminder")
            c.reminded = True
            c.reminder = self.now() + timedelta(minutes=m.rules.escalate_minutes)

    async def stop(self, cid: UUID, text: str) -> list[str]:
        async with self.locked(cid) as (s, c, customer):
            self.log(s, c, "customer", text)
            if customer.suppressed_at:
                return []
            m = self.memory(c)
            ack = say(detect(clean(text), m.language), "opt_out")
            siblings = await s.scalars(
                select(Chat)
                .where(Chat.tenant_id == self.t, Chat.customer_id == customer.id)
                .order_by(Chat.id)
                .with_for_update()
            )
            for other in siblings:
                await self.invalidate(s, other)
                other.epoch += 1
                other.reminder = other.turn = other.lease = None
                other.outcome = "opt_out"
                state(s, other, "opted_out")
            oid = await self.ledger.submit_in(
                s,
                AuthorizedAction(
                    tenant_id=self.t,
                    ndr_id=c.ndr_id,
                    authorization_id=uuid4(),
                    confirmed=True,
                    expires_at=self.now() + timedelta(minutes=15),
                    change=OptOut(),
                ),
            )
            c.pending = oid
            c.lease = self.now() + timedelta(seconds=110)
            self.log(s, c, "bot", ack, "opt_out")
        await self.finish(cid, oid)
        return [ack]

    async def receive(
        self, cid: UUID, text: str, *, web: tuple[UUID, int, int, UUID | None] | None = None
    ) -> list[str]:
        if guard(clean(text)) == "opt_out":
            return await self.stop(cid, text)
        async with self.locked(cid) as (s, c, customer):
            if web:
                token, version, epoch, proposal = web
                accepted = await s.scalar(
                    insert(Receipt)
                    .values(chat_id=cid, token=token)
                    .on_conflict_do_nothing()
                    .returning(Receipt.id)
                )
                if not accepted:
                    return []
                self.check(c, customer, (version, epoch))
                if proposal != c.active or c.pending:
                    raise Fault("conflict")
            c.reminder = None
            if (
                customer.suppressed_at
                or c.owner != "bot"
                or c.state in ("closed", "resolved", "opted_out")
            ):
                self.log(s, c, "customer", text)
                return []
            if c.turn:
                raise Fault("conflict")
            msg = self.log(s, c, "customer", text)
            if web and text in CHOICES.values():
                m = self.memory(c)
                for language in m.rules.languages:
                    if CHOICES[language] == text:
                        await self.invalidate(s, c)
                        m.language = language
                        m.unclear = 0
                        m.proposal = None
                        self.save(c, m)
                        state(s, c, "collecting")
                        reply = m.render(m.reason)
                        self.log(s, c, "bot", reply, "language")
                        return [reply]
            pending = c.pending
            if not pending:
                c.turn = msg.id
                c.lease = self.now() + timedelta(seconds=90)
        if pending:
            return await self.finish(cid, pending)
        return await self.process(cid, msg.id)

    async def process(self, cid: UUID, mid: UUID) -> list[str]:
        async with self.locked(cid) as (s, c, customer):
            if c.turn != mid or c.owner != "bot" or customer.suppressed_at:
                return []
            msg = await s.get(Message, mid)
            shipment = await s.get(Shipment, c.shipment_id)
            assert msg and shipment
            awb = self.vault.open(f"awb:{shipment.id}", shipment.awb_value_enc).decode()
            text = self.vault.open(f"message:{mid}", msg.content).decode()
            m = self.memory(c)
            previous = c.active
            received = msg.created_at
        plan = await decide(m, text, received, self.client, awb, self.model)
        if plan.consent and m.proposal == "address" and m.address_source is not None:
            try:
                unchanged = (await self.client.shipment(awb)).address == m.address_source
            except Fault:
                unchanged = False
            if not unchanged:
                plan.consent = False
                plan.key = "human"
                plan.reply = m.render("human")
        async with self.locked(cid) as (s, c, customer):
            if (
                c.turn != mid
                or c.owner != "bot"
                or customer.suppressed_at
                or previous != c.active
            ):
                return []
            c.turn = c.lease = None
            msg = await s.get(Message, mid)
            assert msg
            msg.input_tokens = plan.usage.input_tokens
            msg.output_tokens = plan.usage.output_tokens
            msg.model_ms = plan.usage.ms
            msg.provider_status = plan.usage.status
            m.proposal = None
            c.outcome = None
            if plan.consent and c.active:
                p = await s.get(Proposal, c.active)
                assert p
                if (
                    p.chat_id == c.id
                    and p.tenant_id == self.t
                    and p.epoch == c.epoch
                    and not p.invalidated
                    and not p.confirmed_by
                    and p.expires > self.now()
                    and p.revision == c.revision
                    and p.kind in m.rules.actions
                ):
                    change = decode(p.kind, self.vault.open(f"proposal:{p.id}", p.payload))
                    try:
                        action = AuthorizedAction(
                            tenant_id=self.t,
                            ndr_id=c.ndr_id,
                            authorization_id=p.id,
                            confirmed=True,
                            expires_at=p.expires,
                            change=change,
                        )
                        oid = await self.ledger.submit_in(s, action)
                    except (Fault, ValueError):
                        plan.key = "human"
                        plan.reply = m.render("human")
                    else:
                        p.confirmed_by = mid
                        state(s, c, "confirmed")
                        c.active = None
                        c.pending = oid
                        c.lease = self.now() + timedelta(seconds=110)
                        state(s, c, "write_pending")
                else:
                    plan.key = "clarify"
                    plan.reply = m.render("clarify")
            if not c.pending:
                await self.invalidate(s, c)
                if plan.change:
                    kind = cast(Action, ROUTES[type(plan.change)])
                    pid = uuid4()
                    c.revision += 1
                    c.active = pid
                    m.proposal = kind
                    s.add(
                        Proposal(
                            id=pid,
                            tenant_id=self.t,
                            chat_id=c.id,
                            revision=c.revision,
                            epoch=c.epoch,
                            kind=kind,
                            expires=self.now() + timedelta(minutes=15),
                            payload=self.vault.seal(
                                f"proposal:{pid}", plan.change.model_dump_json().encode()
                            ),
                        )
                    )
                    state(s, c, "awaiting_confirmation")
                elif plan.key == "human":
                    self.escalate(s, c)
                elif plan.key == "close_politely":
                    state(s, c, "closed")
                    c.outcome = plan.key
                else:
                    if plan.key in ("redirect", "no_promise"):
                        c.outcome = plan.key
                    state(s, c, "collecting")
                self.save(c, m)
                self.log(s, c, "bot", plan.reply, plan.key)
                return [plan.reply]
            self.save(c, m)
            pending = c.pending
        return await self.finish(cid, pending)

    async def finish(self, cid: UUID, oid: UUID) -> list[str]:
        async with self.locked(cid) as (s, c, customer):
            if c.pending != oid:
                return []
            if c.owner == "bot" and not customer.suppressed_at:
                state(s, c, "reconciling")
        result = await self.ledger.execute(oid)
        if result == "not_claimed":
            for _ in range(100):
                async with self.db.transaction() as s:
                    op = await s.get(Operation, oid)
                    if op and op.state not in ("pending", "executing", "verification_required"):
                        break
                await asyncio.sleep(0.1)
        async with self.locked(cid) as (s, c, customer):
            if c.pending != oid:
                return []
            op = await s.get(Operation, oid)
            assert op and op.tenant_id == self.t and op.ndr_id == c.ndr_id
            if op.state not in ("verified", "rejected", "manual_review"):
                if customer.suppressed_at:
                    return []
                raise Fault("deadline")
            c.pending = None
            c.lease = None
            record(s, c, "chat_action_" + op.state)
            if customer.suppressed_at or c.owner != "bot":
                return []
            m = self.memory(c)
            if op.state == "verified":
                state(s, c, "resolved")
                c.outcome = {"address": "address_update", "payment-mode": "prepaid"}.get(
                    op.kind, op.kind
                )
                change = decode(op.kind, self.vault.open(f"body:{oid}", op.payload_enc))
                key = "done_" + op.kind
                body = (
                    m.render(key, change.date.isoformat(), m.render(change.slot))
                    if isinstance(change, Reattempt)
                    else m.render(key)
                )
            else:
                self.escalate(s, c)
                key = "human"
                body = m.render(key)
            self.log(s, c, "bot", body, key)
            return [body]


REASONS = {
    "ADDRESS_ISSUE",
    "FUTURE_DELIVERY_REQUESTED",
    "COD_NOT_READY",
    "CUSTOMER_NOT_REACHABLE",
    "CUSTOMER_REFUSED",
}
CHOICES = {"en": "English", "hinglish": "Hinglish", "hi": "हिंदी", "ta": "தமிழ்"}

"""Transactional handoff between policy and a single, recoverable TMS dispatch."""

import asyncio
import random
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from relay.integrations.tms import TMS, Fault, Snapshot
from relay.persistence.dialogue import Chat, Proposal
from relay.persistence.models import Brand, Customer, Ndr, Shipment, Tenant
from relay.persistence.transport import Event, Operation
from relay.policy.transport import (
    Address,
    AuthorizedAction,
    Change,
    OptOut,
    Prepaid,
    Reattempt,
    Return,
    decode,
    validate_time,
)
from relay.security.vault import Vault

ACTIVE = ("pending", "executing", "verification_required")


def baseline(snapshot: Snapshot) -> bytes:
    return sha256(snapshot.model_dump_json().encode()).digest()


def matches(before: Snapshot, after: Snapshot, change: Change) -> bool:
    """Require exactly one new matching event and independently matching current state."""
    if (
        after.awb != before.awb
        or after.brand != before.brand
        or after.timeline[:-1] != before.timeline
        or not after.timeline
    ):
        return False
    event = after.timeline[-1]
    if not isinstance(change, Reattempt) and before.next_attempt != after.next_attempt:
        return False
    if not isinstance(change, (Reattempt, Return)) and before.status != after.status:
        return False
    if not isinstance(change, OptOut) and before.opted_out != after.opted_out:
        return False
    if not isinstance(change, Address) and before.address != after.address:
        return False
    if not isinstance(change, Prepaid) and before.payment_mode != after.payment_mode:
        return False
    if isinstance(change, Reattempt):
        slot = after.next_attempt
        return (
            event.event == "REATTEMPT_SCHEDULED"
            and after.status == event.event
            and slot is not None
            and slot.date == change.date
            and slot.slot == change.slot
            and change.note in event.detail
            and change.date.isoformat() in event.detail
            and change.slot in event.detail
        )
    if isinstance(change, Return):
        return (
            event.event == "RTO_CONFIRMED"
            and after.status == event.event
            and change.reason in event.detail
        )
    if isinstance(change, Address):
        return event.event == "ADDRESS_UPDATED" and all(
            after.address.get(k) == v for k, v in change.model_dump().items()
        )
    if isinstance(change, Prepaid):
        # The live event enum is undocumented. Require independent payment-mode
        # evidence, otherwise leave the operation for review.
        return (
            after.payment_mode.lower() == "prepaid"
            and before.payment_mode.lower() == "cod"
            and "PAYMENT" in event.event.upper()
            and "PREPAID" in (event.event + " " + event.detail).upper()
        )
    return event.event == "CUSTOMER_OPTED_OUT" and after.opted_out


def emit(s: AsyncSession, op: Operation, event: str, detail: str | None = None) -> None:
    s.add(
        Event(
            tenant_id=op.tenant_id,
            shipment_id=op.shipment_id,
            ndr_id=op.ndr_id,
            operation_id=op.id,
            event=event,
            detail=detail,
        )
    )


class Ledger:
    def __init__(
        self,
        tms: TMS,
        vault: Vault,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        if vault.tenant != tms.tenant:
            raise PermissionError("wrong scope")
        self.tenant = tms.tenant
        self.db = tms.limit.db
        self.tms = tms
        self.vault = vault
        self.now = clock

    async def submit(self, action: AuthorizedAction) -> UUID:
        """The internal authorization ID is the stable dedupe scope, not the message text."""
        t = self.tenant
        if action.tenant_id != t or not action.confirmed:
            raise PermissionError("not authorized")
        # Validate the tenant/key binding independently of remote availability.
        if not isinstance(action.change, OptOut):
            await self.tms.limit.health()
        async with self.db.transaction() as s:
            return await self.submit_in(s, action)

    async def submit_in(self, s: AsyncSession, action: AuthorizedAction) -> UUID:
        """Commit authorization and its originating turn in one transaction."""
        t = self.tenant
        if action.tenant_id != t or not action.confirmed:
            raise PermissionError("not authorized")
        body = action.change.model_dump_json().encode()
        tenant = await s.get(Tenant, t, with_for_update=True)
        if not tenant or not tenant.active:
            raise PermissionError("inactive tenant")
        existing = await s.scalar(
            select(Operation).where(
                Operation.tenant_id == t,
                Operation.authorization_id == action.authorization_id,
            )
        )
        if existing:
            if (
                existing.ndr_id != action.ndr_id
                or existing.kind != action.kind
                or self.vault.open(f"body:{existing.id}", existing.payload_enc) != body
            ):
                raise Fault("conflict")
            return existing.id
        n = await s.scalar(select(Ndr).where(Ndr.tenant_id == t, Ndr.id == action.ndr_id))
        if n is None:
            raise Fault("missing")
        shipment = await s.get(Shipment, n.shipment_id)
        assert shipment
        customer = await s.get(Customer, shipment.customer_id, with_for_update=True)
        assert customer
        scope = select(Operation).where(
            Operation.tenant_id == t, Operation.shipment_id == shipment.id
        )
        if isinstance(action.change, OptOut):
            customer.suppressed_at = customer.suppressed_at or self.now()
            previous = await s.scalar(scope.where(Operation.kind == "opt-out"))
            if previous:
                return previous.id
        else:
            validate_time(action.change, self.now(), action.expires_at)
            if n.status != "open" or customer.suppressed_at:
                raise Fault("closed")
            if await s.scalar(
                scope.where(
                    Operation.kind != "opt-out",
                    Operation.state.in_((*ACTIVE, "manual_review")),
                )
            ):
                raise Fault("conflict")
        oid = uuid4()
        op = Operation(
            tenant_id=t,
            id=oid,
            shipment_id=shipment.id,
            ndr_id=n.id,
            kind=action.kind,
            authorization_id=action.authorization_id,
            expires_at=action.expires_at,
            payload_enc=self.vault.seal(f"body:{oid}", body),
        )
        s.add(op)
        await s.flush()
        emit(s, op, "created")
        return oid

    async def suppressed(self, shipment_id: UUID) -> bool:
        async with self.db.transaction() as s:
            value = await s.scalar(
                select(Customer.id)
                .join(Shipment, Shipment.customer_id == Customer.id)
                .where(
                    Shipment.tenant_id == self.tenant,
                    Shipment.id == shipment_id,
                    Customer.suppressed_at.is_(None),
                )
            )
            return value is None

    async def claim(self, oid: UUID) -> Operation | None:
        async with self.db.transaction() as s:
            op = await s.scalar(
                select(Operation)
                .where(
                    Operation.tenant_id == self.tenant,
                    Operation.id == oid,
                    Operation.state.in_(ACTIVE),
                    or_(
                        Operation.lease_until.is_(None),
                        Operation.lease_until <= func.clock_timestamp(),
                    ),
                )
                .with_for_update(skip_locked=True)
            )
            if op is None:
                return None
            op.generation += 1
            op.lease_until = (
                await s.execute(select(func.clock_timestamp()))
            ).scalar_one() + timedelta(seconds=100)
            return op

    async def _owned(self, s: AsyncSession, claim: Operation) -> Operation:
        row = await s.get(Operation, claim.id, with_for_update=True)
        now = (await s.execute(select(func.clock_timestamp()))).scalar_one()
        if (
            not row
            or row.tenant_id != self.tenant
            or row.generation != claim.generation
            or not row.lease_until
            or row.lease_until <= now
        ):
            raise Fault("lease_lost")
        return row

    async def _finish(
        self,
        claim: Operation,
        state: str,
        error: str | None = None,
        evidence: bytes | None = None,
    ) -> str:
        async with self.db.transaction() as s:
            row = await self._owned(s, claim)
            row.state = state
            row.lease_until = None
            row.last_error = error
            row.evidence = evidence
            row.finished_at = self.now()
            emit(s, row, state, error)
        return state

    async def recover(self, limit: int = 10) -> int:
        async with self.db.transaction() as s:
            ids = (
                await s.scalars(
                    select(Operation.id)
                    .where(
                        Operation.tenant_id == self.tenant,
                        Operation.state.in_(ACTIVE),
                        or_(
                            Operation.lease_until.is_(None),
                            Operation.lease_until <= func.clock_timestamp(),
                        ),
                    )
                    .order_by((Operation.kind == "opt-out").desc(), Operation.created_at)
                    .limit(limit)
                )
            ).all()
        for oid in ids:
            await self.execute(oid)
        return len(ids)

    async def execute(self, oid: UUID) -> str:
        claim = await self.claim(oid)
        if not claim:
            return "not_claimed"
        try:
            async with asyncio.timeout(85):
                return await self._run(claim)
        except TimeoutError:
            # A committed dispatch marker outlives this caller. Recovery reads before acting.
            async with self.db.transaction() as s:
                row = await self._owned(s, claim)
                if row.state == "executing":
                    row.state = "verification_required"
                row.lease_until = None
                emit(s, row, "deadline")
                return row.state

    async def _run(self, claim: Operation) -> str:
        async with self.db.transaction() as s:
            shipment = await s.get(Shipment, claim.shipment_id)
            ndr = await s.get(Ndr, claim.ndr_id)
            assert shipment and ndr
            brand = await s.get(Brand, shipment.brand_id)
            contact = await s.get(Customer, shipment.customer_id)
            assert brand and contact
        awb = self.vault.open(f"awb:{shipment.id}", shipment.awb_value_enc).decode()
        body = self.vault.open(f"body:{claim.id}", claim.payload_enc)
        change = decode(claim.kind, body)
        before: Snapshot | None = None

        async def notice(event: str) -> None:
            async with self.db.transaction() as s:
                if event == "dispatch":
                    customer = await s.get(Customer, shipment.customer_id, with_for_update=True)
                    current = await s.get(Ndr, ndr.id, with_for_update=True)
                    tenant = await s.get(Tenant, self.tenant)
                    if not tenant or not tenant.active or not current or not customer:
                        raise Fault("closed")
                    if not isinstance(change, OptOut) and (
                        customer.suppressed_at or current.status != "open"
                    ):
                        raise Fault("closed")
                    if not isinstance(change, OptOut):
                        proposal = await s.get(Proposal, claim.authorization_id)
                        if proposal:
                            chat = await s.get(Chat, proposal.chat_id, with_for_update=True)
                            if (
                                not chat
                                or chat.tenant_id != self.tenant
                                or chat.owner != "bot"
                                or chat.epoch != proposal.epoch
                                or proposal.invalidated
                                or not proposal.confirmed_by
                                or chat.pending != claim.id
                                or chat.ndr_id != claim.ndr_id
                            ):
                                raise Fault("closed")
                    validate_time(change, self.now(), claim.expires_at)
                row = await self._owned(s, claim)
                if event == "dispatch":
                    permit = self.db.dispatch_permit
                    if permit is not None and not permit.is_file():
                        raise Fault("paused")
                    assert before
                    row.baseline = self.vault.seal(
                        f"before:{claim.id}", before.model_dump_json().encode()
                    )
                    row.attempts += 1
                    row.dispatched_at = self.now()
                    row.state = "executing"
                emit(s, row, event)

        if claim.baseline:
            before = Snapshot.model_validate_json(
                self.vault.open(f"before:{claim.id}", claim.baseline)
            )
        if claim.state == "pending":
            for attempt in range(claim.attempts, 3):
                try:
                    validate_time(change, self.now(), claim.expires_at)
                    if not isinstance(change, OptOut):
                        reports = await self.tms.lookup(awb, notice)
                        opened = [r for r in reports if r.status == "open"]
                        if (
                            len(opened) != 1
                            or self.vault.tag("ndr", opened[0].ndr_id) != ndr.external_id_tag
                            or self.vault.tag("awb", opened[0].awb) != shipment.awb_tag
                            or opened[0].attempt_no != ndr.attempt_no
                            or opened[0].attempted_at != ndr.attempted_at
                            or opened[0].reason_code != ndr.reason
                            or opened[0].brand != brand.external_name
                            or self.vault.tag("phone", opened[0].customer.phone)
                            != contact.contact_tag
                        ):
                            raise Fault("conflict")
                    if isinstance(change, Address) and not await self.tms.serviceable(
                        change.pincode, notice
                    ):
                        raise Fault("unserviceable")
                    current = await self.tms.shipment(awb, notice)
                    if current.brand != brand.external_name:
                        raise Fault("conflict")
                    if before and baseline(before) != baseline(current):
                        raise Fault("conflict")
                    before = current
                    if isinstance(change, OptOut):
                        if current.opted_out:
                            return await self._finish(
                                claim, "verified", evidence=baseline(current)
                            )
                    elif (
                        current.status != "NDR"
                        or current.opted_out
                        or current.next_attempt is not None
                    ):
                        raise Fault("closed")
                    elif isinstance(change, Prepaid) and current.payment_mode.lower() != "cod":
                        raise Fault("conflict")
                    elif isinstance(change, Address) and all(
                        current.address.get(k) == v for k, v in change.model_dump().items()
                    ):
                        raise Fault("conflict")
                except (Fault, ValueError) as e:
                    reason = e.code if isinstance(e, Fault) else "invalid_date_or_consent"
                    state = (
                        "rejected"
                        if reason in ("closed", "unserviceable", "invalid_date_or_consent")
                        else "manual_review"
                    )
                    return await self._finish(claim, state, reason)
                try:
                    await self.tms._dispatch(
                        awb,
                        claim.kind,
                        body,
                        claim.idempotency_key,
                        claim.correlation_id,
                        notice,
                    )
                except ValueError:
                    return await self._finish(claim, "rejected", "expired_or_invalid")
                except Fault as e:
                    if e.code in ("validation", "closed"):
                        return await self._finish(claim, "rejected", e.code)
                    if e.code in ("authentication", "missing", "conflict", "paused"):
                        return await self._finish(claim, "manual_review", e.code)
                    if e.code in ("connect", "throttled") and attempt < 2:
                        async with self.db.transaction() as s:
                            row = await self._owned(s, claim)
                            row.state = "pending"
                            row.last_error = e.code
                            emit(s, row, "retry", e.code)
                        await self.tms.sleep((2**attempt) * random.uniform(1, 1.25))
                        continue
                    async with self.db.transaction() as s:
                        row = await self._owned(s, claim)
                        row.last_error = e.code
                        emit(s, row, "uncertain", e.code)
                break
        if before is None:
            return await self._finish(claim, "manual_review", "missing_baseline")
        async with self.db.transaction() as s:
            row = await self._owned(s, claim)
            row.state = "verification_required"
            if claim.state == "executing":
                emit(s, row, "uncertain", "expired_claim")
        # Never replay an ambiguously committed mutation on a stale or missing read.
        for i in range(claim.checks, 3):
            if i:
                await self.tms.sleep(5 if i == 1 else 20)
            async with self.db.transaction() as s:
                row = await self._owned(s, claim)
                row.checks += 1
                emit(s, row, "reconciliation")
            try:
                snapshot = await self.tms.shipment(awb, notice)
            except Fault as e:
                if e.code in ("authentication", "validation", "conflict", "missing"):
                    return await self._finish(claim, "manual_review", e.code)
                continue
            if matches(before, snapshot, change):
                return await self._finish(claim, "verified", evidence=baseline(snapshot))
            if baseline(snapshot) != baseline(before):
                return await self._finish(
                    claim, "manual_review", "conflicting_evidence", baseline(snapshot)
                )
        return await self._finish(claim, "manual_review", "inconclusive")

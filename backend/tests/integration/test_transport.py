"""Synthetic transport effects on disposable PostgreSQL, never the hosted TMS."""

import asyncio
import json
import os
from datetime import UTC, date, datetime, timedelta
from multiprocessing import get_context
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import func, select, update
from sqlalchemy.exc import DBAPIError

from relay.application.ingestion import Intake
from relay.application.ledger import Ledger
from relay.config import load_settings
from relay.integrations.tms import TMS, Fault
from relay.persistence.db import Database
from relay.persistence.models import Brand, Ndr, Shipment, Tenant
from relay.persistence.quota import Limiter, Permit
from relay.persistence.transport import Event, Operation, Scan
from relay.policy.transport import Address, AuthorizedAction, OptOut, Prepaid, Reattempt, Return
from relay.security.vault import Vault

pytestmark = pytest.mark.skipif(
    os.getenv("RELAY_ENV") != "test", reason="Requires migrated _test PostgreSQL"
)
NOW = datetime(2026, 12, 21, 5, tzinfo=UTC)
ACTION = Reattempt(date=date(2026, 12, 22), slot="morning", note="fixture")
ADDRESS = Address(
    line1="12 Synthetic street", landmark="Canary", city="Delhi", pincode="123456"
)


def report(i):
    return dict(
        awb=f"PARCEL{i}",
        ndr_id=f"NDR{i}",
        brand="Fixture",
        reason_code="ADDRESS_ISSUE",
        attempt_no=1,
        attempted_at=NOW.isoformat(),
        customer={"phone": f"private-{i}", "preferred_language": None},
    )


class Remote:
    def __init__(self, total=1):
        self.total = total
        self.calls = []
        self.writes = []
        self.effects = 0
        self.scenario = "success"
        self.fail_page = 0
        self.replies = []
        self.served = True
        self.closed = False
        self.state = dict(
            awb="PARCEL0",
            brand="Fixture",
            status="NDR",
            address={},
            payment_mode="COD",
            opted_out=False,
            next_attempt=None,
            timeline=[],
        )

    def __call__(self, request):
        self.calls.append(request)
        if self.replies:
            result = self.replies.pop(0)
            if isinstance(result, Exception):
                raise result
            return httpx.Response(
                result, json={"detail": "private-canary"}, headers={"Retry-After": "0"}
            )
        if request.url.path == "/v1/ndr":
            if "awb" in request.url.params:
                return httpx.Response(
                    200,
                    json=dict(
                        page=1,
                        total=1,
                        data=[report(0) | dict(status="closed" if self.closed else "open")],
                        per_page=50,
                        next_page=None,
                    ),
                )
            p = int(request.url.params["page"])
            if p == self.fail_page:
                return httpx.Response(503)
            return httpx.Response(
                200,
                json=dict(
                    data=[report(i) for i in range((p - 1) * 50, min(p * 50, self.total))],
                    total=self.total,
                    page=p,
                    per_page=50,
                    next_page=p + 1 if p * 50 < self.total else None,
                ),
            )
        if "/pincodes/" in request.url.path:
            return httpx.Response(
                200, json=dict(pincode="123456", valid=True, serviceable=self.served)
            )
        if request.method == "GET":
            if self.scenario == "delayed" and self.effects:
                self.scenario = "success"
                return httpx.Response(
                    200, json=self.state | dict(status="NDR", timeline=[], next_attempt=None)
                )
            return httpx.Response(200, json=self.state)
        self.writes.append((request.headers["idempotency-key"], request.content))
        if self.scenario == "connect" and len(self.writes) == 1:
            raise httpx.ConnectTimeout("fixture")
        if self.scenario == "before":
            raise httpx.ReadTimeout("fixture")
        if self.scenario == "generic":
            return httpx.Response(200, json={"ok": True})
        if self.scenario == "reject":
            return httpx.Response(422)
        if self.scenario == "throttle" and len(self.writes) == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        payload = json.loads(request.content)
        kind = request.url.path.split("/")[-1]
        event = {
            "reattempt": "REATTEMPT_SCHEDULED",
            "rto": "RTO_CONFIRMED",
            "address": "ADDRESS_UPDATED",
            "opt-out": "CUSTOMER_OPTED_OUT",
            "payment-mode": "PAYMENT_MODE_CHANGED",
        }[kind]
        if kind == "reattempt":
            self.state.update(
                status=event,
                next_attempt=dict(
                    date=payload["date"],
                    slot="evening" if self.scenario == "conflict" else payload["slot"],
                ),
            )
        if kind == "rto":
            self.state.update(status=event)
        if kind == "address":
            self.state.update(address=payload)
        if kind == "opt-out":
            self.state.update(opted_out=True)
        if kind == "payment-mode":
            self.state.update(payment_mode="PREPAID")
        self.state["timeline"].append(
            dict(at=NOW.isoformat(), event=event, detail=" ".join(payload.values()))
        )
        self.effects += 1
        if self.scenario == "after":
            raise httpx.ReadTimeout("lost after commit")
        if self.scenario == "crash":
            raise asyncio.CancelledError
        if self.scenario == "server":
            return httpx.Response(500)
        return httpx.Response(200, json=self.state)


async def pause(_):
    await asyncio.sleep(0)


async def setup(db, remote):
    t = uuid4()
    async with db.transaction() as s:
        s.add(Tenant(id=t, slug=t.hex, kind="test"))
    client = TMS(
        db, t, SecretStr("secret-" + t.hex), transport=httpx.MockTransport(remote), sleep=pause
    )
    vault = Vault(t, os.urandom(32))
    return client, Intake(client, vault), Ledger(client, vault, clock=lambda: NOW)


async def exercise(callback, total=1):
    db = Database(load_settings())
    remote = Remote(total)
    try:
        client, intake, ledger = await setup(db, remote)
        async with client:
            await callback(db, remote, client, intake, ledger)
    finally:
        await db.close()


async def action(db, intake, change=ACTION):
    async with db.transaction() as s:
        n = (await s.scalars(select(Ndr).where(Ndr.tenant_id == intake.tenant))).one()
        return AuthorizedAction(
            tenant_id=intake.tenant,
            ndr_id=n.id,
            authorization_id=uuid4(),
            confirmed=True,
            expires_at=NOW + timedelta(minutes=15),
            change=change,
        )


def test_pages_restart_and_isolation():
    async def pages(db, remote, client, intake, ledger):
        remote.fail_page = 3
        with pytest.raises(Fault, match="server"):
            await intake.poll()
        async with db.transaction() as s:
            assert await s.scalar(select(Scan.page).where(Scan.tenant_id == client.tenant)) == 3
        remote.fail_page = 0

        # Age only this fixture's permits to simulate elapsed windows without real sleeps.
        async def tick():
            async with db.transaction() as s:
                from relay.persistence.quota import Budget

                await s.execute(
                    update(Permit)
                    .where(
                        Permit.budget_id
                        == select(Budget.id)
                        .where(Budget.tenant_id == client.tenant)
                        .scalar_subquery()
                    )
                    .values(granted=func.now() - timedelta(seconds=61))
                )

        for _ in range(4):
            await tick()
            await intake.poll(max_pages=10)
        async with db.transaction() as s:
            assert (
                await s.scalar(
                    select(func.count()).select_from(Ndr).where(Ndr.tenant_id == client.tenant)
                )
                == 2000
            )
            assert (
                await s.scalar(
                    select(func.count())
                    .select_from(Shipment)
                    .where(Shipment.tenant_id == client.tenant)
                )
                == 2000
            )
            assert (
                await s.scalar(
                    select(func.count())
                    .select_from(Brand)
                    .where(Brand.tenant_id == client.tenant)
                )
                == 1
            )
            assert await s.scalar(select(Scan.page).where(Scan.tenant_id == client.tenant)) == 1
        assert all("shipments" not in str(r.url) for r in remote.calls)
        await tick()
        remote.total = 1
        assert await intake.poll() == 1
        async with db.transaction() as s:
            from relay.integrations.tms import Report

            extra = Report.model_validate_json(json.dumps(report(0) | dict(ndr_id="different")))
            await intake.store(s, [extra], "open")
            assert (
                await s.scalar(
                    select(func.count()).select_from(Ndr).where(Ndr.tenant_id == client.tenant)
                )
                == 2001
            )
            assert (
                await s.scalar(
                    select(func.count())
                    .select_from(Shipment)
                    .where(Shipment.tenant_id == client.tenant)
                )
                == 2000
            )
        other, second, _ = await setup(db, remote)
        async with other:
            await second.poll()
            different = await action(db, second)
            with pytest.raises(PermissionError):
                await ledger.submit(different)
            async with db.transaction() as s:
                n = await s.get(Ndr, different.ndr_id)
                assert n.preferred_language is None
                assert second.vault.open(f"ndr:{n.id}", n.source_id_enc) == b"NDR0"
                await second.store(
                    s, [Report.model_validate_json(json.dumps(report(0)))], "closed"
                )
            await second.poll()
            async with db.transaction() as s:
                assert (await s.get(Ndr, different.ndr_id)).status == "closed"

    asyncio.run(exercise(pages, 2000))


def test_missing_permit_blocks_dispatch(tmp_path):
    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        oid = await ledger.submit(await action(db, intake))
        db.dispatch_permit = tmp_path / "absent"
        assert await ledger.execute(oid) == "manual_review"
        assert not remote.writes
        async with db.transaction() as s:
            op = await s.get(Operation, oid)
            assert op.last_error == "paused" and op.attempts == 0

    asyncio.run(exercise(case))


def test_rollback_and_crash_before_dispatch():
    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        auth = await action(db, intake)
        with pytest.raises(RuntimeError):
            async with db.transaction() as s:
                await ledger.submit_in(s, auth)
                raise RuntimeError("rollback")
        assert await ledger.recover() == 0 and not remote.effects
        oid = await ledger.submit(auth)
        assert await ledger.claim(oid)
        assert await ledger.recover() == 0 and not remote.writes
        async with db.transaction() as s:
            op = await s.get(Operation, oid)
            op.lease_until = func.now() - timedelta(minutes=1)
        await Ledger(client, intake.vault, clock=lambda: NOW).recover()
        assert len(remote.writes) == remote.effects == 1

    asyncio.run(exercise(case))


def test_poll_claim():
    async def case(db, remote, client, intake, ledger):
        start = asyncio.Event()
        release = asyncio.Event()
        original = client.page

        async def block(*args):
            start.set()
            await release.wait()
            return await original(*args)

        client.page = block
        task = asyncio.create_task(intake.poll())
        await start.wait()
        assert await intake.poll() == 0
        release.set()
        assert await task == 1

    asyncio.run(exercise(case))


@pytest.mark.parametrize(
    "scenario,state,count",
    [
        ("delayed", "verified", 1),
        ("after", "verified", 1),
        ("before", "manual_review", 0),
        ("server", "verified", 1),
        ("conflict", "manual_review", 1),
        ("generic", "manual_review", 0),
        ("reject", "rejected", 0),
        ("throttle", "verified", 1),
        ("connect", "verified", 1),
        ("crash", "verified", 1),
    ],
)
def test_recovery(scenario, state, count, tmp_path):
    async def case(db, remote, client, intake, ledger):
        remote.scenario = scenario
        await intake.poll()
        auth = await action(db, intake)
        oid, duplicate = await asyncio.gather(ledger.submit(auth), ledger.submit(auth))
        assert oid == duplicate and not remote.writes
        with pytest.raises(Fault):
            await ledger.submit(auth.model_copy(update={"change": ADDRESS}))
        restarted = Ledger(client, intake.vault, clock=lambda: NOW)
        if scenario == "crash":
            with pytest.raises(asyncio.CancelledError):
                await ledger.execute(oid)
            async with db.transaction() as s:
                op = await s.get(Operation, oid)
                assert op.state == "executing" and remote.effects == 1
                db.dispatch_permit = tmp_path / "absent"
                op.lease_until = func.now() - timedelta(minutes=1)
        await asyncio.gather(restarted.recover(), ledger.execute(oid))
        assert await ledger.execute(oid) == "not_claimed"
        assert remote.effects == count
        assert len(remote.writes) == (2 if scenario in ("throttle", "connect") else 1)
        assert len(set(remote.writes)) == 1
        async with db.transaction() as s:
            op = await s.get(Operation, oid)
            assert op.state == state and op.attempts == len(remote.writes)
            assert str(op.idempotency_key) == remote.writes[0][0]
            assert op.payload_enc != remote.writes[0][1]
            events = list(await s.scalars(select(Event.event).where(Event.operation_id == oid)))
            assert events.count(state) == 1
            if scenario == "after":
                assert "uncertain" in events and "reconciliation" in events
            if scenario == "throttle":
                assert "rate_limited" in events and "retry" in events
            with pytest.raises(DBAPIError):
                async with s.begin_nested():
                    await s.execute(
                        update(Operation)
                        .where(Operation.id == oid)
                        .values(payload_enc=b"changed")
                    )

    asyncio.run(exercise(case))


@pytest.mark.parametrize(
    "change", [ACTION, ADDRESS, OptOut(), Prepaid(mode="prepaid"), Return(reason="confirmed")]
)
def test_actions(change):
    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        auth = await action(db, intake, change)
        oid = await ledger.submit(auth)
        if isinstance(change, OptOut):
            async with db.transaction() as s:
                sid = (await s.get(Operation, oid)).shipment_id
            assert await ledger.suppressed(sid)
            with pytest.raises(Fault):
                await ledger.submit(await action(db, intake))
        assert await ledger.execute(oid) == "verified"
        assert remote.effects == 1
        if isinstance(change, Address):
            second = await ledger.submit(
                await action(db, intake, change.model_copy(update={"landmark": "new"}))
            )
            assert second != oid
            remote.served = False
            assert await ledger.execute(second) == "rejected"
            assert remote.effects == 1

    asyncio.run(exercise(case))


def test_stale_and_closed():
    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        remote.closed = True
        oid = await ledger.submit(await action(db, intake))
        assert await ledger.execute(oid) == "manual_review" and not remote.writes

    asyncio.run(exercise(case))


def test_errors_and_quota(capsys):
    async def case(db, remote, client, intake, ledger):
        remote.replies = [500, 503, httpx.ReadTimeout("private-canary")]
        await client.shipment("PARCEL0")
        assert len(remote.calls) == 4
        for code, label in [(401, "authentication"), (409, "conflict"), (422, "validation")]:
            remote.replies = [code]
            with pytest.raises(Fault, match=label):
                await client.shipment("PARCEL0")
        assert len(remote.calls) == 7
        assert not await client.serviceable("12345")
        assert "secret-" not in repr(await client.limit.health())
        assert "private-canary" not in capsys.readouterr().err
        assert len({r.headers["x-request-id"] for r in remote.calls[:4]}) == 1
        assert all(r.headers["authorization"].startswith("Bearer ") for r in remote.calls)
        await client.limit.record("throttled", "12")
        client.deadline = 0.05
        with pytest.raises(Fault, match="deadline"):
            await client.shipment("PARCEL0")
        assert len(remote.calls) == 7

    asyncio.run(exercise(case))


def reserve_process(t, key):
    async def reserve():
        db = Database(load_settings())
        try:
            limiter = Limiter(db, t, SecretStr(key))
            return sum([await limiter.reserve(False) == 0 for _ in range(15)])
        finally:
            await db.close()

    return asyncio.run(reserve())


def test_process_budget():
    async def case(db, remote, client, intake, ledger):
        key = "secret-" + client.tenant.hex
        accepted = await asyncio.gather(*(client.limit.reserve(True) for _ in range(14)))
        assert accepted.count(0) == 10
        with get_context("spawn").Pool(2) as pool:
            assert sum(pool.starmap(reserve_process, [(client.tenant, key)] * 2)) == 20
        assert (await client.limit.health()).used == 30
        assert await client.limit.reserve(False) > 0

    asyncio.run(exercise(case))

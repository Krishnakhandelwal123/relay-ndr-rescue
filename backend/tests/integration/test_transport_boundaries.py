"""Isolated fixture assertions share only the synthetic provider, never live credentials."""

import asyncio
import os
from datetime import timedelta

import pytest
from pydantic import SecretStr
from sqlalchemy import select

from relay.application.transport_health import transport_health
from relay.integrations.tms import TMS, Fault
from relay.persistence.models import Ndr, Shipment
from relay.persistence.transport import Event, Operation
from relay.policy.transport import OptOut

from .test_transport import ADDRESS, NOW, action, exercise, setup

pytestmark = pytest.mark.skipif(
    os.getenv("RELAY_ENV") != "test", reason="Requires migrated _test PostgreSQL"
)


def test_inactive_key_and_private_projection():
    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        await intake.poll()
        async with db.transaction() as s:
            assert await s.scalar(
                select(Event.id).where(
                    Event.tenant_id == client.tenant, Event.event == "duplicate_detected"
                )
            )
            n = await s.scalar(select(Ndr).where(Ndr.tenant_id == client.tenant))
            a = await s.get(Shipment, n.shipment_id)
            assert b"PARCEL" not in a.awb_value_enc and b"NDR0" not in n.source_id_enc
        other, _, _ = await setup(db, remote)
        async with (
            other,
            TMS(db, other.tenant, SecretStr("secret-" + client.tenant.hex)) as wrong,
        ):
            with pytest.raises(PermissionError):
                await wrong.limit.reserve(False)
        assert "Synthetic" not in repr(ADDRESS)
        assert "private-" not in repr(await client.page(1))
        health = await transport_health(client)
        assert health.next_page == 1 and health.last_complete_open_scan
        assert "secret-" not in repr(health)

    asyncio.run(exercise(case))


def test_expired_authorization_and_stale_claim():
    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        oid = await ledger.submit(await action(db, intake))
        first = await ledger.claim(oid)
        assert await ledger.claim(oid) is None
        async with db.transaction() as s:
            row = await s.get(Operation, oid)
            row.lease_until = NOW - timedelta(days=3650)
        current = await ledger.claim(oid)
        assert current.generation > first.generation
        with pytest.raises(Fault, match="lease_lost"):
            await ledger._finish(first, "rejected")
        ledger.now = lambda: NOW + timedelta(minutes=16)
        assert await ledger._run(current) == "rejected"
        assert remote.writes == []

    asyncio.run(exercise(case))


def test_suppression_fences_pending_actions_and_survives_rejection():
    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        pending = await ledger.submit(await action(db, intake))
        stop = await ledger.submit(await action(db, intake, OptOut()))
        assert await ledger.submit(await action(db, intake, OptOut())) == stop
        assert await ledger.execute(pending) == "rejected"
        remote.scenario = "reject"
        assert await ledger.execute(stop) == "rejected"
        async with db.transaction() as s:
            row = await s.get(Operation, stop)
            assert await ledger.suppressed(row.shipment_id)
        assert len(remote.writes) == 1 and remote.effects == 0

    asyncio.run(exercise(case))


def test_shared_cooldown_and_cancellation():
    async def case(db, remote, client, intake, ledger):
        await client.limit.record("throttled", "15")
        async with TMS(db, client.tenant, SecretStr("secret-" + client.tenant.hex)) as other:
            assert await other.limit.reserve(False) > 0
            task = asyncio.create_task(other.limit.acquire())
            await asyncio.sleep(0)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert (await other.limit.health()).used == 0

    asyncio.run(exercise(case))


def test_cannot_switch_vault_or_process_conflicting_intent():
    from cryptography.exceptions import InvalidTag

    from relay.application.ingestion import Intake
    from relay.security.vault import Vault

    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        other = Intake(client, Vault(client.tenant, os.urandom(32)))
        with pytest.raises(InvalidTag):
            await other.poll()
        await ledger.submit(await action(db, intake))
        with pytest.raises(Fault, match="conflict"):
            await ledger.submit(await action(db, intake, ADDRESS))
        assert not remote.writes

    asyncio.run(exercise(case))


def test_same_contact_new_shipment_remains_suppressed():
    import json

    from relay.integrations.tms import Report

    from .test_transport import report

    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        await ledger.submit(await action(db, intake, OptOut()))
        async with db.transaction() as s:
            item = report(0) | {"awb": "OTHER", "ndr_id": "FRESH"}
            await intake.store(s, [Report.model_validate_json(json.dumps(item))], "open")
            sid = await s.scalar(
                select(Shipment.id).where(
                    Shipment.tenant_id == client.tenant,
                    Shipment.awb_tag == intake.vault.tag("awb", "OTHER"),
                )
            )
        assert await ledger.suppressed(sid)

    asyncio.run(exercise(case))


def test_reassigned_shipment_blocks_prior_consent():
    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        oid = await ledger.submit(await action(db, intake))
        original = client.lookup

        async def reassigned(*args):
            rows = await original(*args)
            rows[0].customer.phone = "changed-contact"
            return rows

        client.lookup = reassigned
        assert await ledger.execute(oid) == "manual_review"
        assert not remote.writes

    asyncio.run(exercise(case))


def test_correct_address_with_competing_booking_needs_review():
    async def case(db, remote, client, intake, ledger):
        await intake.poll()
        oid = await ledger.submit(await action(db, intake, ADDRESS))
        original = client.shipment

        async def concurrent_update(*args):
            if remote.effects:
                remote.state["next_attempt"] = {"date": "2026-12-22", "slot": "morning"}
            return await original(*args)

        client.shipment = concurrent_update
        assert await ledger.execute(oid) == "manual_review"
        assert len(remote.writes) == remote.effects == 1

    asyncio.run(exercise(case))

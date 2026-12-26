import asyncio
import os
from datetime import timedelta
from functools import partial
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select

from relay.api import evaluation
from relay.application.agent import Agent
from relay.config import load_settings
from relay.integrations.tms import TMS, Fault
from relay.main import create_app
from relay.persistence.db import Database
from relay.persistence.dialogue import Chat, Message, Proposal
from relay.persistence.transport import Operation

from .fixtures import Clock, ShipmentFixture, opened
from .test_transport import pause

pytestmark = pytest.mark.skipif(
    os.getenv("RELAY_ENV") != "test", reason="Disposable PostgreSQL required"
)


def scenario(fn, reason="CUSTOMER_NOT_REACHABLE", lang=None, **kwargs):
    async def run():
        db = Database(load_settings())
        remote = ShipmentFixture(reason, lang)
        clock = Clock()
        try:
            agent, cid, opening = await opened(db, remote, clock, **kwargs)
            async with agent.client:
                await fn(agent, cid, remote, clock, opening)
        finally:
            await db.close()

    asyncio.run(run())


def test_correction_concurrency_and_restart():
    async def run(a, c, r, clock, opening):
        assert "हिंदी" in opening[0] and "தமிழ்" in opening[0]
        assert "Morning" in (await a.receive(c, "tomorrow"))[0]
        assert "सुबह" in (await a.receive(c, "सुबह"))[0]
        restarted = Agent(a.ledger, clock=clock)
        assert "மாலை" in (await restarted.receive(c, "நாளை மாலை"))[0]
        async with a.db.transaction() as s:
            ps = list(
                await s.scalars(
                    select(Proposal).where(Proposal.chat_id == c).order_by(Proposal.revision)
                )
            )
            assert len(ps) == 2 and ps[0].invalidated and not ps[1].invalidated
        r.scenario = "after"
        results = await asyncio.gather(
            *(restarted.receive(c, "ஆம்") for _ in range(3)), return_exceptions=True
        )
        assert any(isinstance(item, list) and item for item in results)
        assert all(
            isinstance(item, list) or isinstance(item, Fault) and item.code == "conflict"
            for item in results
        )
        assert await a.receive(c, "ஆம்") == []
        assert r.effects == len(r.writes) == 1 and r.state["next_attempt"]["slot"] == "evening"

    scenario(run)


def test_expiry_and_negative_slot():
    async def run(a, c, r, clock, opening):
        await a.receive(c, "kal subah")
        clock.now += timedelta(minutes=16)
        await a.receive(c, "haan")
        assert not r.writes
        await a.receive(c, "tomorrow afternoon")
        await a.receive(c, "no")
        await a.receive(c, "yes")
        assert not r.writes

    scenario(run, "FUTURE_DELIVERY_REQUESTED")


def test_address_and_bad_pin():
    async def run(a, c, r, clock, opening):
        assert (
            "six-digit"
            in (await a.receive(c, "12 Test Rd, near Museum, city Pune, PIN 12345"))[0]
        )
        assert not r.writes
        r.served = False
        assert "six-digit" in (await a.receive(c, "234567"))[0]
        r.served = True
        assert "Pune" in (await a.receive(c, "345678"))[0]
        await a.receive(c, "yes")
        assert r.state["address"] == dict(
            line1="12 Test Rd", landmark="Museum", city="Pune", pincode="345678"
        )
        assert r.state["next_attempt"] is None and r.effects == 1

    scenario(run, "ADDRESS_ISSUE")


def test_landmark():
    async def run(a, c, r, clock, opening):
        expected = r.state["address"] | {"landmark": "Museum"}
        assert "Example Lane" in (await a.receive(c, "landmark Museum"))[0]
        await a.receive(c, "confirmed")
        assert r.state["address"] == expected

    scenario(run, "ADDRESS_ISSUE")


@pytest.mark.parametrize(
    "first,second", [("I never ordered this", "not my order"), ("return it", "yes")]
)
def test_rto(first, second):
    async def run(a, c, r, clock, opening):
        await a.receive(c, first)
        assert not r.writes
        await a.receive(c, second)
        assert r.state["status"] == "RTO_CONFIRMED" and r.effects == 1

    scenario(run, "CUSTOMER_REFUSED")


@pytest.mark.parametrize(
    "first,second",
    [
        ("return it", "send it back"),
        ("tomorrow evening", "only when someone is home"),
        ("please don't deliver tomorrow morning", "yes"),
        ("कल शाम मत आना", "हाँ"),
        ("online pay nahi karna", "haan"),
        ("தாமதமானால் return it", "ஆம்"),
        ("I might return it", "yes"),
        ("don't want to cancel it", "yes"),
        ("stop wasting my time", "yes"),
        ("suggest a good laptop", "yes"),
    ],
)
def test_no_inferred_consent(first, second):
    async def run(a, c, r, clock, opening):
        await a.receive(c, first)
        await a.receive(c, second)
        assert not r.writes and not r.effects

    scenario(run)


def test_stale_draft_after_conflict():
    async def run(a, c, r, clock, opening):
        for text in ["tomorrow morning", "today or tomorrow", "evening", "yes"]:
            await a.receive(c, text)
        assert not r.writes

    scenario(run)


def test_stop_new_ndr_after_restart():
    async def run(a, c, r, clock, opening):
        await a.receive(c, "STOP")
        r.item["ndr_id"] = "NDR-new"
        r.state["opted_out"] = False
        restarted = Agent(a.ledger, clock=clock)
        _, messages = await restarted.start("PARCEL0")
        clock.now += timedelta(hours=2)
        await restarted.remind(c)
        assert not messages and not await restarted.receive(c, "please retry")
        assert r.effects == 1

    scenario(run)


def test_prepaid():
    async def run(a, c, r, clock, opening):
        assert "link" in (await a.receive(c, "can I pay online?"))[0]
        assert not r.writes
        assert "OTP" in (await a.receive(c, "yes"))[0]
        assert r.state["payment_mode"] == "PREPAID" and r.effects == 1

    scenario(run, "COD_NOT_READY")


@pytest.mark.parametrize("before", [True, False])
def test_takeover_stop(before):
    async def run(a, c, r, clock, opening):
        operator = uuid4()
        await a.receive(c, "tomorrow morning")
        if before:
            await a.takeover(c, operator)
        assert len(await a.receive(c, "STOP")) == 1
        if not before:
            await a.takeover(c, operator)
        assert await a.operator_send(c, operator, "human") == []
        assert await a.receive(c, "STOP") == await a.receive(c, "yes") == []
        assert r.effects == 1 and r.state["opted_out"]
        async with a.db.transaction() as s:
            chat = await s.get(Chat, c)
            assert not chat.active and not chat.reminder

    scenario(run)


def test_stop_unavailable():
    async def run(a, c, r, clock, opening):
        r.replies = [503] * 4
        assert await a.receive(c, "STOP")
        assert await a.receive(c, "tomorrow morning") == []
        assert not r.effects
        async with a.db.transaction() as s:
            chat = await s.get(Chat, c)
            assert await a.ledger.suppressed(chat.shipment_id)
            op = await s.scalar(select(Operation).where(Operation.tenant_id == a.t))
            assert op.state == "manual_review"

    scenario(run)


@pytest.mark.parametrize("stop", [True, False])
def test_interrupt_after_commit(stop):
    async def run(a, c, r, clock, opening):
        await a.receive(c, "tomorrow evening")
        dispatch = a.client._dispatch
        committed = asyncio.Event()
        resume = asyncio.Event()

        async def stall(*args):
            receipt = await dispatch(*args)
            if args[1] == "reattempt":
                committed.set()
                await resume.wait()
                raise Fault("timeout")
            return receipt

        a.client._dispatch = stall
        task = asyncio.create_task(a.receive(c, "yes"))
        await asyncio.wait_for(committed.wait(), 15)
        if stop:
            assert await a.receive(c, "STOP")
        else:
            await a.takeover(c, uuid4())
        resume.set()
        assert await task == []
        assert r.effects == (2 if stop else 1)
        async with a.db.transaction() as s:
            op = await s.scalar(
                select(Operation).where(
                    Operation.tenant_id == a.t, Operation.kind == "reattempt"
                )
            )
            assert op.state == ("manual_review" if stop else "verified")

    scenario(run)


def test_takeover_before_dispatch():
    async def run(a, c, r, clock, opening):
        await a.receive(c, "tomorrow morning")
        execute = a.ledger.execute

        async def interrupt(oid):
            await a.takeover(c, uuid4())
            return await execute(oid)

        a.ledger.execute = interrupt
        assert await a.receive(c, "yes") == []
        assert not r.writes

    scenario(run)


def test_timer():
    async def run(a, c, r, clock, opening):
        clock.now += timedelta(minutes=31)
        await asyncio.gather(a.remind(c), a.remind(c))
        clock.now += timedelta(minutes=61)
        await a.remind(c)
        await a.remind(c)
        async with a.db.transaction() as s:
            chat = await s.get(Chat, c)
            assert chat.owner == "desk" and chat.outcome == "no_reply"
            assert (
                len(
                    list(
                        await s.scalars(
                            select(Message).where(
                                Message.chat_id == c, Message.template == "reminder"
                            )
                        )
                    )
                )
                == 1
            )
        assert not r.writes

    scenario(run)


def test_brand():
    async def run(a, c, r, clock, opening):
        assert opening[0].startswith("Namaste")
        await a.receive(c, "kal shaam")
        assert await a.receive(c, "haan") == []
        assert not r.writes

    scenario(
        run, brands={"Fixture": dict(tone="warm", languages=["hinglish"], actions=["address"])}
    )


def test_recover_abandoned_turn():
    async def run(a, c, r, clock, opening):
        async with a.locked(c) as (s, chat, _customer):
            msg = a.log(s, chat, "customer", "tomorrow morning")
            chat.turn = msg.id
            chat.reminder = None
            chat.lease = clock.now + timedelta(seconds=10)
        clock.now += timedelta(seconds=11)
        restarted = Agent(a.ledger, clock=clock)
        await restarted.resume_due(c)
        await restarted.resume_due(c)
        async with a.db.transaction() as s:
            chat = await s.get(Chat, c)
            assert chat.revision == 1 and chat.active and not chat.turn
        assert not r.writes

    scenario(run)


def test_changed_address_blocks_stale_landmark_overwrite():
    async def run(a, c, r, clock, opening):
        await a.receive(c, "landmark Museum")
        r.state["address"]["line1"] = "Another address"
        reply = await a.receive(c, "yes")
        assert "support" in reply[0] and not r.writes

    scenario(run, "ADDRESS_ISSUE")


def test_brand_language_and_reply_cancels_reminder():
    async def run(a, c, r, clock, opening):
        await a.receive(c, "नमस्ते")
        clock.now += timedelta(hours=2)
        await a.remind(c)
        async with a.db.transaction() as s:
            chat = await s.get(Chat, c)
            assert not chat.reminded and chat.owner == "desk" and not r.writes

    scenario(run, brands={"Fixture": {"languages": ["en"], "remind_minutes": 5}})


def test_api_waits_for_unknown_effect():
    async def run(a, c, r, clock, opening):
        await a.receive(c, "tomorrow afternoon")
        r.scenario = "before"
        reply = await a.receive(c, "yes")
        assert "support" in reply[0] and "rescheduled" not in reply[0]
        assert len(r.writes) == 1 and not r.effects
        assert await a.receive(c, "yes") == []

    scenario(run)


def test_exact_api(monkeypatch, capsys):
    monkeypatch.setenv("ENABLE_EVAL", "true")
    monkeypatch.setenv("TMS_VAULT_HEX", os.urandom(32).hex())
    monkeypatch.setenv("AI_PROVIDER", "local")
    path = "/api/eval/conversations"
    fixtures = {"canary-" + uuid4().hex: ShipmentFixture() for _ in range(2)}
    keys = list(fixtures)

    def client(db, tid, key):
        return TMS(
            db,
            tid,
            key,
            transport=httpx.MockTransport(fixtures[key.get_secret_value()]),
            sleep=pause,
        )

    monkeypatch.setattr(evaluation, "TMS", client)
    # Keep "tomorrow" on the fixture calendar across API recreation. On a real
    # Saturday the correct production behavior is to reject Sunday.
    clock = Clock()
    monkeypatch.setattr(evaluation, "Agent", partial(evaluation.Agent, clock=clock))
    monkeypatch.setattr(evaluation, "Ledger", partial(evaluation.Ledger, clock=clock))

    async def exercise():
        app = create_app()
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as api,
        ):

            async def start(key):
                res = await api.post(path, json={"awb": "PARCEL0", "tms_api_key": key})
                assert res.status_code == 200
                data = res.json()
                assert set(data) == {"conversation_id", "messages"} and set(
                    data["messages"][0]
                ) == {"text"}
                return data["conversation_id"]

            first = await start(keys[0])
            assert first == await start(keys[0])
            second = await start(keys[1])
            assert first != second
            assert (
                await api.post(path, json={"awb": "a", "tms_api_key": "x", "extra": 123})
            ).status_code == 422
            assert (
                await api.post(path + "/unknown/messages", json={"text": "hello"})
            ).status_code == 404
            url = path + "/" + first + "/messages"
            res = await api.post(url, json={"text": "tomorrow evening"})
            assert res.status_code == 200 and "evening" in res.json()["messages"][0]["text"]
            assert not fixtures[keys[0]].effects
        app = create_app()
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as api,
        ):
            fixtures[keys[0]].scenario = "after"
            res = await api.post(url, json={"text": "yes"})
            assert res.status_code == 200 and set(res.json()) == {"messages"}
            assert set(res.json()["messages"][0]) == {"text"} and "rescheduled" in res.text
            assert fixtures[keys[0]].effects == 1 and not fixtures[keys[1]].effects
            assert (await api.post(url, json={"text": "yes"})).json() == {"messages": []}
            assert (
                await api.post(path + "/" + second + "/messages", json={"text": "STOP"})
            ).status_code == 200
            assert fixtures[keys[1]].state["opted_out"]
            await evaluation.sweep(app.state.database, app.state.config)
        logs = capsys.readouterr().err
        assert all(value not in logs for value in [*keys, first, second, "PARCEL0"])

    asyncio.run(exercise())

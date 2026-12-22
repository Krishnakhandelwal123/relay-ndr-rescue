"""Synthetic pilot server for local browsers. Imported only by test entrypoints."""

import asyncio
import json
import os
from datetime import timedelta
from uuid import uuid4

import httpx
import uvicorn
from pydantic import SecretStr
from sqlalchemy import select

from relay.api.access import now, password_hash
from relay.application.agent import Agent
from relay.application.ingestion import Intake
from relay.application.ledger import Ledger
from relay.config import load_settings
from relay.integrations.tms import TMS, Report
from relay.main import create_app
from relay.persistence.db import Database
from relay.persistence.models import Ndr, Tenant
from relay.persistence.web import Operator
from relay.policy.transport import IST
from relay.security.vault import Vault

from .fixtures import ShipmentFixture
from .test_transport import pause


async def demo(password, small=False):
    config = load_settings()
    if config.relay_env != "test":
        raise RuntimeError("Disposable test database required")
    tid = uuid4()
    secret = os.urandom(32)
    config = config.model_copy(
        update=dict(
            tms_tenant_id=tid,
            tms_api_key=SecretStr(uuid4().hex),
            tms_vault_hex=SecretStr(secret.hex()),
            ai_provider="local",
        )
    )
    db = Database(config)
    fixtures = {}
    reasons = [
        "CUSTOMER_NOT_REACHABLE",
        "ADDRESS_ISSUE",
        "FUTURE_DELIVERY_REQUESTED",
        "CUSTOMER_REFUSED",
        "COD_NOT_READY",
    ]
    langs = ["en", "hinglish", "hi", "ta", None]
    today = now()
    for i in range(20 if small else 112):
        awb = f"DEMO{8000 + i}"
        reason = reasons[[0, 0, 2, 0, 1, 4, 3, 0, 0, 0][i % 10] if i < 10 else (i * 7 % 13) % 5]
        f = ShipmentFixture(
            reason,
            langs[i % 5],
            brand=["Atlas Goods", "Luma Living", "Northstar", "Terra Supply"][i % 4],
        )
        f.item.update(
            awb=awb,
            ndr_id="ndr" + awb,
            attempted_at=(
                today - timedelta(minutes=i * 3 + 2 if i < 12 else 100 + (i * i * 71) % 9350)
            ).isoformat(),
        )
        f.item["customer"]["phone"] = "synthetic-" + str(i)
        f.state.update(awb=awb)
        fixtures[awb] = f

    def remote(request):
        parts = request.url.path.split("/")
        if "pincodes" in parts:
            return httpx.Response(
                200, json=dict(pincode=parts[-1], valid=True, serviceable=parts[-1] != "000000")
            )
        awb = request.url.params.get("awb") or parts[3]
        return fixtures[awb](request)

    def client(db, tid, key):
        return TMS(db, tid, key, transport=httpx.MockTransport(remote), sleep=pause)

    vault = Vault(tid, secret)
    async with db.transaction() as s:
        s.add(Tenant(id=tid, kind="test", slug=tid.hex))
        await s.flush()
        for login, name, lead, brands in [
            ("lead", "Maya Rao", True, []),
            ("desk", "Ari Shah", False, ["Atlas Goods"]),
        ]:
            s.add(
                Operator(
                    tenant_id=tid,
                    username=login + tid.hex if small else login,
                    name=name,
                    lead=lead,
                    brands=brands,
                    credential=password_hash(password),
                )
            )
    async with client(db, tid, config.tms_api_key) as tms:
        async with db.transaction() as s:
            await Intake(tms, vault).store(
                s,
                [Report.model_validate_json(json.dumps(f.item)) for f in fixtures.values()],
                "open",
            )
        agent = Agent(Ledger(tms, vault))
        async with db.transaction() as s:
            ids = list(
                await s.scalars(
                    select(Ndr.id).where(Ndr.tenant_id == tid).order_by(Ndr.attempted_at.desc())
                )
            )
        for i, nid in enumerate(ids[: 8 if small else 38]):
            cid = await agent.open_ingested(nid)
            if small:
                continue
            if i in (7, 12, 17):
                await agent.receive(cid, "human")
            if i in (8, 11):
                async with agent.locked(cid) as (_, chat, _c):
                    chat.reminder = now() - timedelta(seconds=1)
                await agent.remind(cid)
            if i in (9, 10, 13, 14):
                if i == 9:
                    fixtures["DEMO8009"].scenario = "before"
                await agent.receive(
                    cid,
                    "today morning"
                    if today.astimezone(IST).weekday() != 6
                    else "tomorrow evening",
                )
                await agent.receive(cid, "yes")
            if i in (15, 16, 19, 21):
                await agent.receive(cid, "tomorrow morning")
    await db.close()
    app = create_app(config)
    app.state.pilot_client = client
    return app, ids, fixtures


async def run():
    app, _, _ = await demo(os.environ["PILOT_PASS"])
    await uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=8001 if os.getenv("RELAY_QA") == "1" else 8000,
            access_log=False,
        )
    ).serve()


if __name__ == "__main__":
    asyncio.run(run())

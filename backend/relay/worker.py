"""Opt-in sandbox ingestion and recovery, independent of readiness checks."""

import asyncio
import logging
import os
import sys
import tempfile
import time
from pathlib import Path

from sqlalchemy import or_, select

from relay.application.agent import Agent
from relay.application.ingestion import Intake
from relay.application.ledger import Ledger
from relay.config import Settings, load_settings
from relay.integrations.tms import TMS
from relay.intelligence.provider import provider
from relay.persistence.db import Database
from relay.persistence.dialogue import Chat
from relay.persistence.models import Ndr, Tenant
from relay.security.logging import configure_logging
from relay.security.vault import Vault

heartbeat = Path(
    os.getenv("RELAY_HEARTBEAT", str(Path(tempfile.gettempdir()) / "relay-worker.heartbeat"))
)


async def transport(db: Database, settings: Settings) -> None:
    tenant = settings.tms_tenant_id
    assert tenant and settings.tms_api_key and settings.tms_vault_hex
    vault = Vault(tenant, bytes.fromhex(settings.tms_vault_hex.get_secret_value()))
    async with db.transaction() as s:
        row = await s.get(Tenant, tenant)
        if not row or not row.active or row.kind not in ("test", "eval"):
            raise RuntimeError("An active disposable tenant is required")
    async with TMS(db, tenant, settings.tms_api_key) as client:
        await client.limit.health()
        intake = Intake(client, vault)
        ledger = Ledger(client, vault)
        agent = Agent(ledger, provider(settings), settings.brand_rules)

        async def cycle(poll: bool) -> None:
            while True:
                try:
                    if poll:
                        await intake.poll()
                        await intake.poll("closed", max_pages=1)
                    else:
                        await ledger.recover()
                        if settings.web_openings and row.kind == "test":
                            async with db.transaction() as s:
                                openings = (
                                    await s.scalars(
                                        select(Ndr.id)
                                        .outerjoin(Chat, Chat.ndr_id == Ndr.id)
                                        .where(
                                            Ndr.tenant_id == tenant,
                                            Ndr.status == "open",
                                            Chat.id.is_(None),
                                        )
                                        .order_by(Ndr.attempted_at)
                                        .limit(25)
                                    )
                                ).all()
                            for nid in openings:
                                await agent.open_ingested(nid)
                        async with db.transaction() as s:
                            ids = (
                                await s.scalars(
                                    select(Chat.id)
                                    .where(
                                        Chat.tenant_id == tenant,
                                        or_(
                                            Chat.lease <= agent.now(),
                                            Chat.reminder <= agent.now(),
                                            (Chat.lease.is_(None) & Chat.pending.is_not(None)),
                                        ),
                                    )
                                    .limit(100)
                                )
                            ).all()
                        for cid in ids:
                            await agent.resume_due(cid)
                except Exception:
                    logging.error("tms_cycle_failed")
                    await asyncio.sleep(30)
                else:
                    await asyncio.sleep(30 if poll else 3)

        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(cycle(True))
            tasks.create_task(cycle(False))


async def heartbeat_loop(db: Database) -> None:
    while True:
        if await db.ready():
            await asyncio.to_thread(heartbeat.touch)
            logging.info("worker_ready")
        else:
            logging.warning("worker_waiting")
        await asyncio.sleep(15)


async def run() -> None:
    configure_logging()
    settings = load_settings()
    db = Database(settings)
    try:
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(heartbeat_loop(db))
            if settings.enable_eval:
                from relay.api.evaluation import scheduler

                tasks.create_task(scheduler(db, settings))
            if settings.tms_worker_enabled:
                tasks.create_task(transport(db, settings))
    finally:
        await db.close()


if __name__ == "__main__":
    if "--health" in sys.argv:
        sys.exit(
            0
            if heartbeat.is_file() and 0 <= time.time() - heartbeat.stat().st_mtime < 45
            else 1
        )
    asyncio.run(run())

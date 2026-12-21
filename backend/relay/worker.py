"""Opt-in sandbox ingestion and recovery, independent of readiness checks."""

import asyncio
import logging
import os
import sys
import tempfile
import time
from pathlib import Path

from relay.application.ingestion import Intake
from relay.application.ledger import Ledger
from relay.config import Settings, load_settings
from relay.integrations.tms import TMS
from relay.persistence.db import Database
from relay.persistence.models import Tenant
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

        async def cycle(poll: bool) -> None:
            while True:
                try:
                    if poll:
                        await intake.poll()
                        await intake.poll("closed", max_pages=1)
                    else:
                        await ledger.recover()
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
            if settings.tms_worker_enabled:
                tasks.create_task(transport(db, settings))
    finally:
        await db.close()


if __name__ == "__main__":
    if "--health" in sys.argv:
        sys.exit(
            0 if heartbeat.is_file() and time.time() - heartbeat.stat().st_mtime < 45 else 1
        )
    asyncio.run(run())

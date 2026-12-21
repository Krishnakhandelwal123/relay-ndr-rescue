"""Idle worker. Only database readiness and a process-local heartbeat."""

import asyncio
import logging
import os
import sys
import tempfile
import time
from pathlib import Path

from relay.config import load_settings
from relay.persistence.db import Database
from relay.security.logging import configure_logging

heartbeat = Path(
    os.getenv("RELAY_HEARTBEAT", str(Path(tempfile.gettempdir()) / "relay-worker.heartbeat"))
)


async def run() -> None:
    configure_logging()
    db = Database(load_settings())
    try:
        while True:
            if await db.ready():
                await asyncio.to_thread(heartbeat.touch)
                logging.info("worker_ready")
            else:
                logging.warning("worker_waiting")
            await asyncio.sleep(15)
    finally:
        await db.close()


if __name__ == "__main__":
    if "--health" in sys.argv:
        sys.exit(
            0 if heartbeat.is_file() and time.time() - heartbeat.stat().st_mtime < 45 else 1
        )
    asyncio.run(run())

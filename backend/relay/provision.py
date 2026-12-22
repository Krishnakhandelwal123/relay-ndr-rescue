"""Local administrative command for a preconfigured pilot only."""

import argparse
import asyncio
from getpass import getpass

from relay.api.access import password_hash
from relay.config import load_settings
from relay.persistence.db import Database
from relay.persistence.models import Tenant
from relay.persistence.web import Operator


async def provision() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("username")
    parser.add_argument("name")
    parser.add_argument("--brand", action="append", default=[])
    parser.add_argument("--lead", action="store_true")
    args = parser.parse_args()
    config = load_settings()
    tid = config.tms_tenant_id
    if not tid or not config.tms_api_key or not config.tms_vault_hex:
        raise ValueError("Configure the dedicated test tenant first")
    password = getpass("Pilot passphrase (16 or more characters) ")
    if not 16 <= len(password) <= 256:
        raise ValueError("Invalid length")
    db = Database(config)
    try:
        async with db.transaction() as s:
            tenant = await s.get(Tenant, tid)
            if not tenant:
                s.add(Tenant(id=tid, slug="pilot-" + tid.hex, kind="test"))
                await s.flush()
            elif tenant.kind != "test" or not tenant.active:
                raise PermissionError("Active test tenant required")
            s.add(
                Operator(
                    username=args.username.strip().lower(),
                    name=args.name,
                    credential=password_hash(password),
                    tenant_id=tid,
                    brands=args.brand,
                    lead=args.lead,
                )
            )
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(provision())

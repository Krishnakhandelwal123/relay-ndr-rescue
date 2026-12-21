import asyncio
import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from relay.config import load_settings
from relay.persistence.db import Database
from relay.persistence.models import Brand, Customer, Shipment, Tenant


@pytest.mark.skipif(
    os.getenv("RELAY_ENV") != "test", reason="Requires dedicated migrated _test PostgreSQL"
)
def test_postgres():
    asyncio.run(check_database())


async def check_database():
    db = Database(load_settings())
    try:
        assert await db.ready()
        async with db.transaction() as session:
            assert await session.scalar(text("SHOW timezone")) == "UTC"
            a, b = [Tenant(slug=uuid4().hex, kind="test") for _ in range(2)]
            session.add_all([a, b])
            await session.flush()
            brand = Brand(tenant_id=a.id, external_name="fixture")
            customer = Customer(tenant_id=b.id, contact_tag=b"synthetic")
            session.add_all([brand, customer, Brand(tenant_id=b.id, external_name="fixture")])
            await session.flush()
            assert a.created_at.tzinfo is not None
            for invalid in (
                Brand(tenant_id=a.id, external_name="fixture"),
                Shipment(
                    tenant_id=b.id,
                    brand_id=brand.id,
                    customer_id=customer.id,
                    awb_tag=b"test",
                    awb_value_enc=b"test",
                ),
            ):
                with pytest.raises(IntegrityError):
                    async with session.begin_nested():
                        session.add(invalid)
                        await session.flush()
            tenant_id = a.id
            await session.rollback()
        async with db.transaction() as session:
            assert await session.get(Tenant, tenant_id) is None
    finally:
        await db.close()

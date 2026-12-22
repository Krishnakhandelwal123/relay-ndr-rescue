import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from relay.config import load_settings
from relay.persistence import dialogue, quota, transport, web  # noqa: F401
from relay.persistence.db import Database
from relay.persistence.models import Base


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def online() -> None:
    db = Database(load_settings())
    try:
        async with db.engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await db.close()


if context.is_offline_mode():
    context.configure(
        dialect_name="postgresql", target_metadata=Base.metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(online())

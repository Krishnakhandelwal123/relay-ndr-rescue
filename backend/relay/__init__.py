"""Shared Relay API and worker package."""

import asyncio
import sys

# psycopg's async driver needs a selector loop on Windows. Set the policy
# before Alembic, pytest and the worker enter asyncio.run on Python 3.12.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

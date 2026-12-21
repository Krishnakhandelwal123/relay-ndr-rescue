"""Loopback-only native development launcher, including Windows psycopg support."""

import asyncio

import uvicorn

from relay.main import create_app

if __name__ == "__main__":
    config = uvicorn.Config(create_app(), host="127.0.0.1", port=8000, access_log=False)
    asyncio.run(uvicorn.Server(config).serve(), loop_factory=asyncio.SelectorEventLoop)

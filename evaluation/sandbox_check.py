"""Explicitly opt-in, two disposable official tenants. No request bodies in output."""

import asyncio
import os
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from uuid import uuid4

import httpx
from pydantic import SecretStr

from relay.config import load_settings
from relay.integrations.tms import ORIGIN
from relay.main import create_app
from relay.policy.transport import IST

ROOT = "/api/eval/conversations"


@asynccontextmanager
async def api(settings):
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client,
    ):
        yield client


async def main():
    config = load_settings()
    if config.relay_env != "test" or sys.argv[1:] != ["--create-disposable-fixtures"]:
        raise RuntimeError("Disposable test environment and explicit opt-in required")
    config = config.model_copy(
        update=dict(
            enable_eval=True, ai_provider="local", tms_vault_hex=SecretStr(os.urandom(32).hex())
        )
    )
    async with httpx.AsyncClient(base_url=ORIGIN, timeout=12, trust_env=False) as remote:

        async def call(path, key=None, body=None, idem=None):
            h = {"Authorization": "Bearer " + key} if key else {}
            if idem:
                h["Idempotency-Key"] = idem
            for i in range(3 if body is None else 1):
                res = await remote.request(
                    "POST" if body else "GET", "/v1/" + path, json=body, headers=h
                )
                if res.is_success:
                    return res.json()
                if res.status_code < 500:
                    break
                await asyncio.sleep(1 + i)
            print("sandbox status", res.status_code)
            raise RuntimeError()

        async def fresh(key):
            return (
                await call(
                    "sandbox/ndr",
                    key,
                    dict(
                        reason_code="CUSTOMER_NOT_REACHABLE",
                        language="en",
                        customer_name="Synthetic",
                    ),
                )
            )["awb"]

        keys = []
        for _ in range(2):
            keys.append(
                (await call("sandbox/tenants", body={"name": "Relay-QA-" + uuid4().hex[:8]}))[
                    "api_key"
                ]
            )
        awbs = [await fresh(k) for k in keys]

        async def begin(client, key, awb):
            res = await client.post(ROOT, json=dict(tms_api_key=key, awb=awb))
            print("begin", res.status_code)
            assert res.status_code == 200
            data = res.json()
            assert set(data) == {"conversation_id", "messages"} and set(
                data["messages"][0]
            ) == {"text"}
            return ROOT + "/" + data["conversation_id"] + "/messages"

        async def send(client, path, text):
            r = await client.post(path, json={"text": text})
            assert r.status_code == 200 and set(r.json()) == {"messages"}
            assert all(set(m) == {"text"} for m in r.json()["messages"])
            return r.json()["messages"]

        today = datetime.now(IST).date()
        date = (today + timedelta(days=2 if today.weekday() == 5 else 1)).isoformat()
        async with api(config) as c:
            paths = await asyncio.gather(
                *(begin(c, k, a) for k, a in zip(keys, awbs, strict=True))
            )
            assert paths[0] != paths[1]
            for key, awb in [(uuid4().hex, awbs[0]), (keys[1], "UNKNOWN" + uuid4().hex)]:
                r = await c.post(ROOT, json=dict(tms_api_key=key, awb=awb))
                print("negative", r.status_code)
                assert r.status_code in (403, 404, 409, 422)
            await send(c, paths[0], date + " morning")
            await send(c, paths[0], "evening instead")
        async with api(config) as c:
            assert await send(c, paths[0], "yes")
            assert not await send(c, paths[0], "yes")
            for i, k in enumerate(keys):
                state = await call("shipments/" + awbs[i], k)
                assert (
                    sum(x["event"] == "REATTEMPT_SCHEDULED" for x in state["timeline"]) == 1 - i
                )
                if not i:
                    assert state["next_attempt"]["slot"] == "evening"
            print("PASS restarted evaluator, correction, one effect, second tenant untouched")
        awb = await fresh(keys[0])
        idem = uuid4().hex
        for _ in range(2):
            await call(
                "shipments/" + awb + "/reattempt",
                keys[0],
                dict(date=date, slot="morning", note="QA"),
                idem,
            )
        data = await call("shipments/" + awb, keys[0])
        n = sum(x["event"] == "REATTEMPT_SCHEDULED" for x in data["timeline"])
        print("same-key effects", n)
        assert n == 1


if __name__ == "__main__":
    try:
        asyncio.run(asyncio.wait_for(main(), 150))
    except Exception as exc:
        import traceback

        print(type(exc).__name__, traceback.extract_tb(exc.__traceback__)[-1].lineno)
        sys.exit(1)

"""Explicitly opt-in, two disposable official tenants. No request bodies in output."""

import asyncio
import os
import re
import ssl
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
    if settings is None:
        origin = os.environ["RELAY_SMOKE_ORIGIN"]
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?", origin):
            raise ValueError("Expected trusted HTTPS origin")
        context = ssl.create_default_context(cafile=os.getenv("RELAY_SMOKE_CA"))
        async with httpx.AsyncClient(
            base_url=origin, verify=context, timeout=130, trust_env=False
        ) as client:
            for route in ("/", "/health/live", "/health/ready"):
                result = await client.get(route)
                assert (
                    result.status_code == 200 and "strict-transport-security" in result.headers
                )
            yield client
        return
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client,
    ):
        yield client


async def main():
    config = None
    if sys.argv[1:] == ["--create-disposable-fixtures", "--https"]:
        assert os.environ.get("RELAY_SMOKE_ORIGIN")
    else:
        config = local_config()
    await exercise(config)


def local_config():
    config = load_settings()
    if config.relay_env != "test" or sys.argv[1:] != ["--create-disposable-fixtures"]:
        raise RuntimeError("Disposable test environment and explicit opt-in required")
    return config.model_copy(
        update=dict(
            enable_eval=True, ai_provider="local", tms_vault_hex=SecretStr(os.urandom(32).hex())
        )
    )


async def exercise(config):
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

        async def fresh(key, language="en"):
            return (
                await call(
                    "sandbox/ndr",
                    key,
                    dict(
                        reason_code="CUSTOMER_NOT_REACHABLE",
                        language=language,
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

        async def begin(client, key, awb, script=None):
            res = await client.post(ROOT, json=dict(tms_api_key=key, awb=awb))
            print("begin", res.status_code)
            assert res.status_code == 200
            data = res.json()
            assert set(data) == {"conversation_id", "messages"} and set(
                data["messages"][0]
            ) == {"text"}
            if script:
                assert re.search(script, data["messages"][0]["text"])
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
        if config is None and os.getenv("RELAY_SMOKE_CHECKPOINT"):
            from pathlib import Path

            checkpoint = Path(os.environ["RELAY_SMOKE_CHECKPOINT"])
            await asyncio.to_thread(checkpoint.touch, exist_ok=False)
            for _ in range(300):
                if not await asyncio.to_thread(checkpoint.exists):
                    break
                await asyncio.sleep(1)
            else:
                raise TimeoutError()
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
            print("PASS correction, one effect, second tenant untouched")
            for language, script in [("hi", r"[\u0900-\u097f]"), ("ta", r"[\u0b80-\u0bff]")]:
                await begin(c, keys[1], await fresh(keys[1], language), script)
                print("PASS native opening", language)
            for pin in ("110011", "000000"):
                check = await call("pincodes/" + pin, keys[1])
                print("PIN", pin, "serviceable", check["valid"] and check["serviceable"])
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
        asyncio.run(asyncio.wait_for(main(), 480))
    except Exception as exc:
        import traceback

        print(type(exc).__name__, traceback.extract_tb(exc.__traceback__)[-1].lineno)
        sys.exit(1)

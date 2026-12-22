import asyncio
import os
from datetime import timedelta
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select

from relay.api.access import now
from relay.persistence.web import Access

from .web_demo import demo

pytestmark = pytest.mark.skipif(
    os.getenv("RELAY_ENV") != "test", reason="Disposable database only"
)


def test_isolated_browser_lifecycle():
    async def check():
        password = uuid4().hex
        app, ids, remote = await demo(password, True)
        settings = app.state.config
        tid = settings.tms_tenant_id

        def client():
            return httpx.AsyncClient(
                base_url=settings.web_origin + "/api/",
                transport=httpx.ASGITransport(app=app),
                headers={"Origin": settings.web_origin, "X-Relay": "browser"},
            )

        async with (
            app.router.lifespan_context(app),
            client() as lead,
            client() as restricted,
            client() as guest,
        ):

            async def sign_in(browser, login):
                res = await browser.post(
                    "ops/login", json={"username": login + tid.hex, "password": password}
                )
                assert (
                    res.status_code == 200
                    and "HttpOnly" in res.headers["set-cookie"]
                    and "SameSite=strict" in res.headers["set-cookie"]
                )

            first = "ops/cases/" + str(ids[0])
            second = "ops/cases/" + str(ids[1])
            assert (await guest.get(first)).status_code == 401
            assert (await guest.get("chat/thread")).status_code == 401
            assert (
                await guest.post(
                    "ops/login", json={}, headers={"Origin": "https://untrusted.invalid"}
                )
            ).status_code == 403
            lead.cookies.set("relay_ops", "fixed", domain="127.0.0.1", path="/api/ops")
            await sign_in(lead, "lead")
            for bad in ({"age": 10**30}, {"age": -1}, {"end": "9999-12-31"}):
                assert (await lead.post("ops/cases", json=bad)).status_code == 422
            assert (await lead.post("ops/cases", json={"search": "' OR 1=1 --"})).json()[
                "total"
            ] == 0
            assert (
                await lead.post(first, json={"action": "refund", "version": 0, "epoch": 0})
            ).status_code == 422
            assert (
                await lead.post("ops/logout", json={}, headers={"X-Relay": ""})
            ).status_code == 403
            original = lead.cookies.get("relay_ops")
            assert original and original != "fixed"
            await sign_in(lead, "lead")
            assert lead.cookies.get("relay_ops") != original
            guest.cookies.set("relay_ops", original, domain="127.0.0.1", path="/api/ops")
            assert (await guest.get("ops/session")).status_code == 401
            await sign_in(restricted, "desk")
            assert (await restricted.get(second)).status_code == 404
            assert (await restricted.get("ops/report")).status_code == 403
            assert (await restricted.post("ops/cases", json={})).json()["total"] == 5
            assert (await lead.post("ops/cases", json={"page": 2})).json()[
                "items"
            ].__len__() == 5
            assert (await lead.post("ops/overview", json={})).json()["contacted"] == 8
            assert (await lead.post("ops/cases", json={"search": "DEMO8000"})).json()[
                "total"
            ] == 1
            assert "DEMO8000" not in (await lead.get(first)).text
            brands = (await lead.get("ops/brands")).json()["items"]
            brand = brands[0]
            url = "ops/brands/" + brand["id"]
            edit = dict(rules=brand["rules"] | dict(tone="warm"), revision=0)
            assert (await restricted.post(url, json=edit)).status_code == 403
            assert (await lead.post(url, json=edit)).status_code == 200
            assert (await lead.post(url, json=edit)).status_code == 409
            assert (
                await lead.post(url, json=dict(rules={"actions": ["refund"]}, revision=1))
            ).status_code == 422
            path = "ops/cases/" + str(ids[10])
            create = dict(action="open", version=0, epoch=0)
            result = await asyncio.gather(*(lead.post(path, json=create) for _ in range(2)))
            assert all(r.status_code == 200 for r in result)
            assert len((await lead.get(path)).json()["messages"]) == 1

            async def cmd(action, who=lead, **extras):
                data = (await who.get(first)).json()
                return dict(
                    action=action, version=data["version"], epoch=data["epoch"], **extras
                )

            assert (await restricted.post(first, json=await cmd("invite"))).status_code == 403
            invite = (await lead.post(first, json=await cmd("invite"))).json()
            exchange = await guest.post("chat/exchange", json=invite)
            assert exchange.status_code == 200
            guest.headers["X-Chat-Scope"] = "stale-tab"
            assert (await guest.get("chat/thread")).status_code == 401
            guest.headers["X-Chat-Scope"] = exchange.json()["scope"]
            assert (await restricted.post("chat/exchange", json=invite)).status_code == 401
            assert (await guest.get("ops/session")).status_code == 401

            async def turn(text):
                t = (await guest.get("chat/thread")).json()
                return {k: t[k] for k in ("version", "epoch", "proposal")} | dict(
                    text=text, token=str(uuid4())
                )

            thread = (await guest.get("chat/thread")).json()
            draft = await turn(thread["dates"][-1] + " morning")
            assert (await guest.post("chat/messages", json=draft)).status_code == 200
            assert (await guest.post("chat/messages", json=draft)).status_code == 200
            stale = await turn("yes")
            assert (
                await guest.post("chat/messages", json=await turn("evening"))
            ).status_code == 200
            assert (await guest.post("chat/messages", json=stale)).status_code == 409
            take = await cmd("take")
            assert (await lead.post(first, json=take)).status_code == 200
            assert (await restricted.post(first, json=take)).status_code == 409
            assert (
                await restricted.post(first, json=await cmd("reply", template="human"))
            ).status_code == 409
            assert (
                await lead.post(first, json=await cmd("reply", template="human"))
            ).status_code == 200
            assert (await lead.post(first, json=await cmd("resume"))).status_code == 200
            await guest.post("chat/messages", json=await turn("yes"))
            assert not remote["DEMO8000"].effects
            assert (
                await guest.post("chat/messages", json=stale | dict(text="STOP"))
            ).status_code == 200
            assert (await lead.post(first, json=await cmd("take"))).status_code == 409
            assert remote["DEMO8000"].state["opted_out"]
            assert (await lead.post("ops/logout", json={})).status_code == 200
            assert (await lead.get(first)).status_code == 401
            async with app.state.database.transaction() as s:
                for row in await s.scalars(select(Access).where(Access.tenant_id == tid)):
                    row.expires = now() - timedelta(minutes=1)
            assert (await guest.get("chat/thread")).status_code == 401
            assert (await restricted.get(first)).status_code == 401
            for _ in range(5):
                failed = await restricted.post(
                    "ops/login", json={"username": "desk" + tid.hex, "password": "invalid"}
                )
                assert failed.status_code == 401
            blocked = await restricted.post(
                "ops/login", json={"username": "desk" + tid.hex, "password": password}
            )
            assert blocked.status_code == 429

    asyncio.run(check())

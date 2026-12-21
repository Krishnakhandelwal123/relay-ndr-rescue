"""Synthetic channel and clock. No access to pilot gold or hosted endpoints."""

from dataclasses import dataclass
from datetime import datetime

import httpx
from sqlalchemy import select

from relay.application.agent import Agent, tag
from relay.persistence.dialogue import Chat

from .test_transport import NOW, Remote, report, setup


@dataclass
class Clock:
    now: datetime = NOW

    def __call__(self):
        return self.now


class ShipmentFixture(Remote):
    def __init__(
        self,
        reason="CUSTOMER_NOT_REACHABLE",
        language=None,
        city="Fixture City",
        brand="Fixture",
    ):
        super().__init__()
        self.item = report(0) | dict(reason_code=reason, status="open", brand=brand)
        self.item["customer"]["preferred_language"] = language
        self.state.update(
            brand=brand, address=dict(line1="1 Example Lane", city=city, pincode="123456")
        )

    def __call__(self, request):
        if request.url.path == "/v1/ndr" and "awb" in request.url.params:
            self.calls.append(request)
            return httpx.Response(
                200, json=dict(data=[self.item], page=1, total=1, next_page=None, per_page=50)
            )
        if request.url.path.startswith("/v1/pincodes/"):
            self.calls.append(request)
            return httpx.Response(
                200,
                json=dict(
                    pincode=request.url.path.split("/")[-1], valid=True, serviceable=self.served
                ),
            )
        return super().__call__(request)


async def opened(db, fixture, clock, **kwargs):
    client, _, ledger = await setup(db, fixture)
    ledger.now = clock
    agent = Agent(ledger, clock=clock, **kwargs)
    handle, opening = await agent.start("PARCEL0")
    async with db.transaction() as s:
        cid = await s.scalar(select(Chat.id).where(Chat.handle_tag == tag(handle)))
    return agent, cid, opening

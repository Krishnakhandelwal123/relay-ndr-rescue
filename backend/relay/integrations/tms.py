"""Fixed-origin transport. Mutations are single-shot and reserved for the ledger."""

import asyncio
import logging
import random
import re
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Literal, Self
from uuid import UUID, uuid4

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, SecretStr, ValidationError

from relay.persistence.db import Database
from relay.persistence.quota import Limiter
from relay.policy.transport import decode
from relay.security.logging import request_id

ORIGIN = "https://d2fx6o52qv8n2b.cloudfront.net"
type Hook = Callable[[str], Awaitable[None]]
type Feed = Literal["open", "closed"]


class Fault(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class Wire(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True, strict=True)

    def __repr_args__(self) -> list[tuple[str, object]]:
        return []


class Contact(Wire):
    phone: str = Field(min_length=1)
    preferred_language: str | None


class Report(Wire):
    ndr_id: str = Field(min_length=1)
    awb: str = Field(pattern="^[a-zA-Z0-9_-]+$")
    brand: str = Field(min_length=1)
    reason_code: str
    attempt_no: int = Field(gt=0)
    attempted_at: AwareDatetime
    customer: Contact
    status: Feed | None = None


class Page(Wire):
    data: list[Report] = Field(max_length=50)
    page: int = Field(ge=1)
    per_page: int = Field(ge=1, le=50)
    total: int = Field(ge=0)
    next_page: int | None


class Timeline(Wire):
    at: str
    event: str
    detail: str


class NextAttempt(Wire):
    date: date
    slot: str


class Receipt(Wire):
    awb: str
    status: str
    payment_mode: str
    address: dict[str, str]
    next_attempt: NextAttempt | None
    opted_out: bool


class Snapshot(Receipt):
    brand: str
    timeline: list[Timeline]


class Pin(Wire):
    pincode: str
    valid: bool
    serviceable: bool


def classify(status: int) -> str | None:
    if 200 <= status < 300:
        return None
    if status >= 500:
        return "server"
    return {
        401: "authentication",
        403: "authentication",
        404: "missing",
        409: "conflict",
        412: "conflict",
        429: "throttled",
        408: "timeout",
        400: "validation",
        422: "validation",
    }.get(status, "unexpected")


def shipment_path(awb: str) -> str:
    if not re.fullmatch("[A-Za-z0-9_-]+", awb):
        raise Fault("validation")
    return "/v1/shipments/" + awb


class TMS:
    def __init__(
        self,
        db: Database,
        tenant: UUID,
        key: SecretStr,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        deadline: float = 30,
        poll_deadline: float = 80,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        self.tenant = tenant
        self.limit = Limiter(db, tenant, key)
        self.deadline = deadline
        self.poll_deadline = poll_deadline
        self.sleep = sleep
        self._http = httpx.AsyncClient(
            base_url=ORIGIN,
            headers={"Authorization": "Bearer " + key.get_secret_value()},
            limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
            timeout=httpx.Timeout(8, connect=3, pool=2),
            transport=transport,
            trust_env=False,
            follow_redirects=False,
        )
        # HTTPX INFO records include path and query identifiers.
        for name in ("httpx", "httpcore"):
            logging.getLogger(name).setLevel(logging.WARNING)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self._http.aclose()

    async def _call[T: Wire](
        self,
        path: str,
        model: type[T],
        *,
        params: dict[str, str] | None = None,
        poll: bool = False,
        body: bytes | None = None,
        key: UUID | None = None,
        correlation: UUID | None = None,
        hook: Hook | None = None,
    ) -> T:
        trace = str(correlation or uuid4())
        token = request_id.set(trace)
        write = body is not None
        try:
            async with asyncio.timeout(self.poll_deadline if poll else self.deadline):
                for attempt in range(4):
                    await self.limit.acquire(poll)
                    headers = {"X-Request-ID": trace}
                    if write:
                        if not key or not hook:
                            raise Fault("authorization")
                        headers.update(
                            {"Content-Type": "application/json", "Idempotency-Key": str(key)}
                        )
                        await hook("dispatch")
                    status = None
                    retry = None
                    result = None
                    error: str | None
                    try:
                        response = await self._http.request(
                            "POST" if write else "GET",
                            path,
                            params=params,
                            headers=headers,
                            content=body,
                        )
                        status = response.status_code
                        error = classify(status)
                        retry = response.headers.get("Retry-After")
                        if not error:
                            result = model.model_validate_json(response.content)
                    except (httpx.ConnectTimeout, httpx.ConnectError, httpx.PoolTimeout):
                        error = "connect"
                    except httpx.TimeoutException:
                        error = "timeout"
                    except httpx.HTTPError:
                        error = "transport"
                    except ValidationError:
                        error = "schema"
                    await self.limit.record(error, retry)
                    logging.getLogger("relay").info("tms_call", extra={"status_code": status})
                    if result is not None:
                        return result
                    if hook and error == "throttled":
                        await hook("rate_limited")
                    if (
                        write
                        or attempt == 3
                        or error
                        not in ("server", "throttled", "timeout", "connect", "transport")
                    ):
                        raise Fault(error or "schema")
                    if hook:
                        await hook("retry")
                    await self.sleep((2**attempt) * random.uniform(1, 1.25))
        except TimeoutError:
            raise Fault("deadline") from None
        finally:
            request_id.reset(token)
        raise Fault("unavailable")

    async def page(self, page: int, feed: Feed = "open") -> Page:
        data = await self._call(
            "/v1/ndr",
            Page,
            params={"status": feed, "page": str(page), "per_page": "50"},
            poll=True,
        )
        if (
            data.page != page
            or data.next_page not in (None, page + 1)
            or (data.next_page and not data.data)
        ):
            raise Fault("pagination")
        return data

    async def lookup(self, awb: str, hook: Hook | None = None) -> list[Report]:
        p = await self._call("/v1/ndr", Page, params={"awb": awb}, hook=hook)
        if p.next_page is not None or any(row.awb != awb for row in p.data):
            raise Fault("conflict")
        return p.data

    async def shipment(self, awb: str, hook: Hook | None = None) -> Snapshot:
        data = await self._call(shipment_path(awb), Snapshot, hook=hook)
        if data.awb != awb:
            raise Fault("conflict")
        return data

    async def serviceable(self, pin: str, hook: Hook | None = None) -> bool:
        if not re.fullmatch("[0-9]{6}", pin):
            return False
        data = await self._call("/v1/pincodes/" + pin, Pin, hook=hook)
        return data.valid and data.serviceable and data.pincode == pin

    async def _dispatch(
        self, awb: str, kind: str, body: bytes, key: UUID, correlation: UUID, hook: Hook
    ) -> Receipt:
        decode(kind, body)
        result = await self._call(
            shipment_path(awb) + "/" + kind,
            Receipt,
            body=body,
            key=key,
            correlation=correlation,
            hook=hook,
        )
        if result.awb != awb:
            raise Fault("ambiguous")
        return result

"""Trusted internal handoff. Only a policy caller can supply customer authority."""

from datetime import date, datetime, timedelta
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, TypeAdapter

IST = ZoneInfo("Asia/Kolkata")


class Payload(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        hide_input_in_errors=True,
        str_strip_whitespace=True,
        str_min_length=1,
        str_max_length=300,
    )

    def __repr_args__(self) -> list[tuple[str, object]]:
        return []


class Reattempt(Payload):
    date: date
    slot: Literal["morning", "afternoon", "evening"]
    note: str


class Address(Payload):
    line1: str
    landmark: str
    city: str
    pincode: str = Field(pattern=r"^[0-9]{6}$")


class Prepaid(Payload):
    mode: Literal["prepaid"]


class Return(Payload):
    reason: str


class OptOut(Payload):
    pass


type Change = Reattempt | Address | Prepaid | Return | OptOut
ROUTES = {
    Reattempt: "reattempt",
    Address: "address",
    Prepaid: "payment-mode",
    Return: "rto",
    OptOut: "opt-out",
}


class AuthorizedAction(Payload):
    """Never deserialize this from an HTTP request. ID identifies one consumption of consent."""

    tenant_id: UUID
    ndr_id: UUID
    authorization_id: UUID
    expires_at: AwareDatetime
    confirmed: Literal[True]
    change: Change = Field(repr=False)

    @property
    def kind(self) -> str:
        return ROUTES[type(self.change)]


def validate_time(change: Change, now: datetime, expires: datetime) -> None:
    if isinstance(change, OptOut):
        return
    if now >= expires:
        raise ValueError("expired_consent")
    today = now.astimezone(IST).date()
    if isinstance(change, Reattempt) and (
        not today <= change.date <= today + timedelta(days=3) or change.date.weekday() == 6
    ):
        raise ValueError("invalid_date")


def decode(kind: str, body: bytes) -> Change:
    value = TypeAdapter[Change](Change).validate_json(body)
    if ROUTES[type(value)] != kind:
        raise ValueError("invalid_payload")
    return value

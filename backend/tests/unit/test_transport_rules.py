from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from relay.persistence.quota import retry_delay
from relay.policy.transport import IST, Address, Reattempt, validate_time


@pytest.mark.parametrize(
    "days,allowed", [(-1, False), (0, True), (1, False), (2, True), (3, True), (4, False)]
)
def test_calendar(days, allowed):
    now = datetime(2026, 12, 18, 18, 31, tzinfo=UTC)
    change = Reattempt(
        date=now.astimezone(IST).date() + timedelta(days=days), slot="morning", note="approved"
    )
    if allowed:
        validate_time(change, now, now + timedelta(minutes=1))
    else:
        with pytest.raises(ValueError):
            validate_time(change, now, now + timedelta(minutes=1))


def test_pin_and_cooldown():
    with pytest.raises(ValidationError):
        Address(line1="1", city="Test", landmark="Test", pincode="12345")
    now = datetime(2026, 12, 21, tzinfo=UTC)
    assert retry_delay("Mon, 21 Dec 2026 00:01:02 GMT", now) == 62
    assert retry_delay("invalid", now) == 60

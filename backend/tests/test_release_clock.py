import pytest

from relay.persistence.db import ClockGuard


@pytest.mark.parametrize("step", [3600, -3600])
def test_time_step_and_database_skew(monkeypatch, step):
    monkeypatch.setattr("relay.persistence.db.time.time", lambda: 10000)
    guard = ClockGuard()
    guard.check(10000)
    with pytest.raises(RuntimeError):
        guard.check(10000 + step)
    monkeypatch.setattr("relay.persistence.db.time.time", lambda: 10000 + step)
    with pytest.raises(RuntimeError):
        guard.check(10000 + step)
    with pytest.raises(RuntimeError):
        guard.check()

import logging
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from relay.config import load_settings
from relay.main import create_app


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("RELAY_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/relay_test")
    monkeypatch.setenv("ENABLE_EVAL", "false")
    return create_app()


def test_health_and_flag(app):
    with TestClient(app) as client:
        app.state.database.ready = AsyncMock(side_effect=[False, True])
        first = client.get("/health/live")
        assert first.json() == {"status": "ok"}
        assert first.headers["cache-control"] == "no-store"
        missing = client.get("/health/ready")
        assert missing.status_code == 503
        assert missing.json() == {"status": "unavailable"}
        assert client.get("/health/ready").status_code == 200
        assert UUID(first.headers["x-request-id"]) != UUID(missing.headers["x-request-id"])
        for path in ("/api/eval/conversations", "/api/eval/conversations/demo/messages"):
            assert client.post(path).status_code == 404


def test_sanitized(app, capsys):
    @app.get("/boom")
    async def boom():
        raise ValueError("canary-private")

    with TestClient(app) as client:
        logging.warning("canary-private")
        response = client.get(
            "/boom?x=canary-private", headers={"x-request-id": "canary-private"}
        )
        assert response.status_code == 500
        assert (
            "canary-private"
            not in response.text + str(response.headers) + capsys.readouterr().err
        )


@pytest.mark.parametrize("env", ["test", "production", "unknown"])
def test_fail_closed(monkeypatch, env):
    monkeypatch.setenv("RELAY_ENV", env)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/relay")
    with pytest.raises(RuntimeError, match="Invalid Relay"):
        load_settings()

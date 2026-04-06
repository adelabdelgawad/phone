import asyncio
from unittest.mock import AsyncMock, patch

from httpx import AsyncClient

from app.models.asterisk_settings import AsteriskSettings
from app.services.asterisk import AsteriskService


SETTINGS_PAYLOAD = {
    "host": "192.168.1.100",
    "port": 5060,
    "username": "3601",
    "password": "secret123",
}


def _make_settings(**overrides: object) -> AsteriskSettings:
    return AsteriskSettings(**{**SETTINGS_PAYLOAD, **overrides})


async def test_connect_success() -> None:
    settings = _make_settings()
    service = AsteriskService(settings)

    writer = AsyncMock()
    writer.close = lambda: None
    writer.wait_closed = AsyncMock()

    with patch("app.services.asterisk.asyncio.open_connection", return_value=(AsyncMock(), writer)):
        result = await service.test_connection()

    assert result.connected is True


async def test_connect_timeout() -> None:
    settings = _make_settings()
    service = AsteriskService(settings)

    with patch("app.services.asterisk.asyncio.open_connection", side_effect=asyncio.TimeoutError()):
        result = await service.test_connection()

    assert result.connected is False
    assert "timed out" in (result.error or "")


async def test_connect_refused() -> None:
    settings = _make_settings()
    service = AsteriskService(settings)

    with patch("app.services.asterisk.asyncio.open_connection", side_effect=OSError("Connection refused")):
        result = await service.test_connection()

    assert result.connected is False
    assert "Cannot reach" in (result.error or "")


async def test_connect_no_settings(client: AsyncClient) -> None:
    response = await client.post("/connect/test")
    body = response.json()

    assert response.status_code == 200
    assert body["success"] is False
    assert "No Asterisk settings configured" in body["error"]

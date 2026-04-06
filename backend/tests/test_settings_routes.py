from httpx import AsyncClient


async def test_get_settings_returns_none_when_empty(client: AsyncClient) -> None:
    response = await client.get("/settings")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"] is None


async def test_save_and_get_settings(client: AsyncClient) -> None:
    payload = {
        "host": "192.168.1.100",
        "port": 5060,
        "username": "admin",
        "password": "secret123",
    }
    save_response = await client.put("/settings", json=payload)
    assert save_response.status_code == 200

    save_body = save_response.json()
    assert save_body["success"] is True
    assert save_body["data"]["host"] == "192.168.1.100"
    assert save_body["data"]["password"] == "***"

    get_response = await client.get("/settings")
    get_body = get_response.json()
    assert get_body["success"] is True
    assert get_body["data"]["host"] == "192.168.1.100"
    assert get_body["data"]["password"] == "***"


async def test_save_settings_validation_error(client: AsyncClient) -> None:
    payload = {"port": 5060}
    response = await client.put("/settings", json=payload)

    assert response.status_code == 422


async def test_save_settings_invalid_port(client: AsyncClient) -> None:
    payload = {
        "host": "192.168.1.100",
        "port": 99999,
        "username": "admin",
        "password": "secret",
    }
    response = await client.put("/settings", json=payload)

    assert response.status_code == 422

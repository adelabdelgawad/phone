from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient

from app.deps import get_settings_repo
from app.main import app
from app.repositories.in_memory_settings import InMemorySettingsRepository


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    repo = InMemorySettingsRepository()
    app.dependency_overrides[get_settings_repo] = lambda: repo
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()

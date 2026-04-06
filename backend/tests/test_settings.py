import pytest

from app.models.asterisk_settings import AsteriskSettings
from app.repositories.in_memory_settings import InMemorySettingsRepository


@pytest.fixture
def repo() -> InMemorySettingsRepository:
    return InMemorySettingsRepository()


def make_settings(**overrides: object) -> AsteriskSettings:
    defaults = {
        "host": "192.168.1.100",
        "port": 5060,
        "username": "admin",
        "password": "secret123",
    }
    return AsteriskSettings(**{**defaults, **overrides})


async def test_get_returns_none_when_empty(repo: InMemorySettingsRepository) -> None:
    result = await repo.get()
    assert result is None


async def test_save_and_get(repo: InMemorySettingsRepository) -> None:
    settings = make_settings()
    saved = await repo.save(settings)
    retrieved = await repo.get()

    assert saved.host == "192.168.1.100"
    assert retrieved is not None
    assert retrieved.host == "192.168.1.100"
    assert retrieved.username == "admin"


async def test_save_returns_deep_copy(repo: InMemorySettingsRepository) -> None:
    settings = make_settings()
    saved = await repo.save(settings)

    assert saved is not settings


async def test_save_overwrites_previous(repo: InMemorySettingsRepository) -> None:
    await repo.save(make_settings(host="first.local"))
    await repo.save(make_settings(host="second.local"))
    retrieved = await repo.get()

    assert retrieved is not None
    assert retrieved.host == "second.local"


def test_masked_hides_password() -> None:
    settings = make_settings()
    masked = settings.masked()

    assert masked["password"] == "***"
    assert masked["host"] == "192.168.1.100"


def test_repr_hides_password() -> None:
    settings = make_settings()
    repr_str = repr(settings)

    assert "secret123" not in repr_str
    assert "***" in repr_str

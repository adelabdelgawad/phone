from functools import lru_cache

from app.repositories.abstract_settings import AbstractSettingsRepository
from app.repositories.in_memory_settings import InMemorySettingsRepository


@lru_cache(maxsize=1)
def get_settings_repo() -> AbstractSettingsRepository:
    return InMemorySettingsRepository()

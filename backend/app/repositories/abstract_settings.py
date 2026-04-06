from abc import ABC, abstractmethod

from app.models.asterisk_settings import AsteriskSettings


class AbstractSettingsRepository(ABC):
    @abstractmethod
    async def get(self) -> AsteriskSettings | None: ...

    @abstractmethod
    async def save(self, settings: AsteriskSettings) -> AsteriskSettings: ...

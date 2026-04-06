from app.models.asterisk_settings import AsteriskSettings
from app.repositories.abstract_settings import AbstractSettingsRepository


class InMemorySettingsRepository(AbstractSettingsRepository):
    def __init__(self) -> None:
        self._settings: AsteriskSettings | None = None

    async def get(self) -> AsteriskSettings | None:
        return self._settings

    async def save(self, settings: AsteriskSettings) -> AsteriskSettings:
        self._settings = settings.model_copy(deep=True)
        return self._settings

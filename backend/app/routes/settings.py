from fastapi import APIRouter, Depends

from app.deps import get_settings_repo
from app.models.api_response import ApiResponse
from app.models.asterisk_settings import AsteriskSettings
from app.repositories.abstract_settings import AbstractSettingsRepository

router = APIRouter()


@router.get("/settings", response_model=ApiResponse)
async def get_settings(
    repo: AbstractSettingsRepository = Depends(get_settings_repo),
) -> ApiResponse:
    settings = await repo.get()
    data = settings.masked() if settings else None
    return ApiResponse(success=True, data=data)


@router.put("/settings", response_model=ApiResponse)
async def save_settings(
    payload: AsteriskSettings,
    repo: AbstractSettingsRepository = Depends(get_settings_repo),
) -> ApiResponse:
    saved = await repo.save(payload)
    return ApiResponse(success=True, data=saved.masked())

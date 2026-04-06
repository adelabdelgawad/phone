from dataclasses import asdict

from fastapi import APIRouter, Depends

from app.deps import get_settings_repo
from app.models.api_response import ApiResponse
from app.repositories.abstract_settings import AbstractSettingsRepository
from app.services.asterisk import AsteriskService

router = APIRouter()


@router.post("/connect/test", response_model=ApiResponse)
async def test_connection(
    repo: AbstractSettingsRepository = Depends(get_settings_repo),
) -> ApiResponse:
    settings = await repo.get()
    if settings is None:
        return ApiResponse(
            success=False,
            error="No Asterisk settings configured. Save settings first.",
        )

    service = AsteriskService(settings)
    result = await service.test_connection()

    return ApiResponse(success=True, data=asdict(result))

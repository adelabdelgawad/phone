from fastapi import APIRouter

from app.models.api_response import ApiResponse

router = APIRouter()


@router.get("/health", response_model=ApiResponse)
async def health_check() -> ApiResponse:
    return ApiResponse(success=True, data={"status": "ok"})

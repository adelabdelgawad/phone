from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings as app_settings
from app.routes import connect, health
from app.routes import settings as settings_routes


def create_app() -> FastAPI:
    application = FastAPI(title="Softphone Backend", version="0.1.0")

    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    application.include_router(health.router)
    application.include_router(settings_routes.router)
    application.include_router(connect.router)

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"success": False, "data": None, "error": "An internal error occurred."},
        )

    return application


app = create_app()

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mangum import Mangum

from app.adapters.api import chat, health
from app.config import Settings, get_settings

INVALID_REQUEST_MESSAGE = "Yêu cầu không hợp lệ. Bạn kiểm tra lại nội dung gửi lên nhé."


async def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    # Field-level details stay server-side; the user only sees a plain Vietnamese message.
    return JSONResponse(status_code=422, content={"detail": INVALID_REQUEST_MESSAGE})


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Ví Bạn API")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.include_router(health.router)
    app.include_router(chat.router)
    return app


app = create_app()
handler = Mangum(app)

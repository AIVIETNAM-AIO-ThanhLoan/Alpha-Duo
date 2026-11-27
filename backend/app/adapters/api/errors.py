from enum import StrEnum

from fastapi import Request
from fastapi.responses import JSONResponse


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "VALIDATION_ERROR"


VALIDATION_MESSAGE = "Tin nhắn chưa hợp lệ. Bạn gõ từ 1 đến 1000 ký tự rồi gửi lại giúp mình nhé."


def error_response(status_code: int, code: ErrorCode, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code, content={"error": {"code": code, "message": message}}
    )


async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    # Field-level details stay server-side; the user only sees a plain Vietnamese message.
    return error_response(400, ErrorCode.VALIDATION_ERROR, VALIDATION_MESSAGE)

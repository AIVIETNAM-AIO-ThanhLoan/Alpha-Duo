"""Every error leaves as {"error": {"code", "message"}} (docs/api-contract.md section 4).

Messages are Vietnamese and safe to show; technical details only go to the log.
"""

import logging
from enum import StrEnum

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.application.chat import ChatTimeoutError
from app.application.limits import PER_DAY, RateLimitedError
from app.application.llm import LanguageModelError
from app.application.ports import ConversationNotFoundError, ProfileNotFoundError

logger = logging.getLogger(__name__)


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "VALIDATION_ERROR"
    USER_NOT_FOUND = "USER_NOT_FOUND"
    CONVERSATION_NOT_FOUND = "CONVERSATION_NOT_FOUND"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL = "INTERNAL"


_STATUS = {
    ErrorCode.VALIDATION_ERROR: 400,
    ErrorCode.USER_NOT_FOUND: 404,
    ErrorCode.CONVERSATION_NOT_FOUND: 404,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.INTERNAL: 500,
}
RATE_MESSAGES = {
    "minute": "Bạn nhắn hơi nhanh, đợi chút rồi thử lại nhé.",
    "day": f"Hôm nay bạn đã nhắn đủ {PER_DAY} tin rồi, mai mình trò chuyện tiếp nhé.",
}
MESSAGES = {
    ErrorCode.VALIDATION_ERROR: (
        "Tin nhắn chưa hợp lệ. Bạn gõ từ 1 đến 1000 ký tự rồi gửi lại giúp mình nhé."
    ),
    ErrorCode.USER_NOT_FOUND: "Không tìm thấy tài khoản này. Bạn chọn lại tài khoản mẫu nhé.",
    ErrorCode.CONVERSATION_NOT_FOUND: (
        "Cuộc trò chuyện này không còn nữa, mình bắt đầu cuộc mới nhé."
    ),
    ErrorCode.RATE_LIMITED: RATE_MESSAGES["minute"],
    ErrorCode.INTERNAL: "Trợ lý đang gặp trục trặc, bạn thử lại sau ít phút nhé.",
}


def error_response(
    code: ErrorCode, message: str | None = None, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=_STATUS[code],
        content={"error": {"code": code, "message": message or MESSAGES[code]}},
        headers=headers,
    )


async def _rate_limited(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RateLimitedError):
        raise exc
    logger.info("rate_limited window=%s retry_after=%d", exc.window, exc.retry_after)
    return error_response(
        ErrorCode.RATE_LIMITED,
        RATE_MESSAGES[exc.window],
        {"Retry-After": str(exc.retry_after)},
    )


async def _validation(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.VALIDATION_ERROR)


async def _user_not_found(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.USER_NOT_FOUND)


async def _conversation_not_found(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.CONVERSATION_NOT_FOUND)


async def _known_failure(request: Request, exc: Exception) -> JSONResponse:
    logger.warning("request_failed type=%s", type(exc).__name__)
    return error_response(ErrorCode.INTERNAL)


class UnhandledErrorMiddleware(BaseHTTPMiddleware):
    """Turns any unhandled exception into 500 INTERNAL *inside* CORS.

    Starlette's own 500 is produced outside every middleware, so it would carry no
    CORS header: the browser would block it and the app would silently fall back to mock.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        try:
            return await call_next(request)
        except Exception:
            logger.exception("unhandled_error path=%s", request.url.path)
            return error_response(ErrorCode.INTERNAL)


def install_error_handling(app: FastAPI) -> None:
    """Call before adding CORSMiddleware, so CORS stays the outermost layer."""
    app.add_exception_handler(RequestValidationError, _validation)
    app.add_exception_handler(ProfileNotFoundError, _user_not_found)
    app.add_exception_handler(ConversationNotFoundError, _conversation_not_found)
    app.add_exception_handler(RateLimitedError, _rate_limited)
    app.add_exception_handler(ChatTimeoutError, _known_failure)
    app.add_exception_handler(LanguageModelError, _known_failure)
    app.add_middleware(UnhandledErrorMiddleware)

"""Every error leaves as {"error": {"code", "message"}} (docs/api-contract.md section 4).

Messages are Vietnamese and safe to show; technical details only go to the log.
"""

import logging
from enum import StrEnum

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.application.challenges import (
    AmountNeededError,
    CannotRescueError,
    ChallengeActiveError,
    ChallengeNotFoundError,
)
from app.application.chat import ChatTimeoutError
from app.application.limits import PER_DAY, RateLimitedError
from app.application.llm import LanguageModelError
from app.application.ports import (
    ConversationNotFoundError,
    NoRescueLeftError,
    ProfileNotFoundError,
    ReminderNotFoundError,
)
from app.application.reminder_writes import ReminderLimitError
from app.application.sessions import ForbiddenUserError, InvalidSessionError
from app.domain.challenge import InvalidChallengeError
from app.domain.recurring import MAX_ACTIVE, InvalidDueDateError

logger = logging.getLogger(__name__)


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "VALIDATION_ERROR"
    USER_NOT_FOUND = "USER_NOT_FOUND"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    CONVERSATION_NOT_FOUND = "CONVERSATION_NOT_FOUND"
    REMINDER_NOT_FOUND = "REMINDER_NOT_FOUND"
    REMINDER_LIMIT_REACHED = "REMINDER_LIMIT_REACHED"
    CHALLENGE_NOT_FOUND = "CHALLENGE_NOT_FOUND"
    CHALLENGE_ALREADY_ACTIVE = "CHALLENGE_ALREADY_ACTIVE"
    NO_RESCUE_LEFT = "NO_RESCUE_LEFT"
    AMOUNT_NEEDED = "AMOUNT_NEEDED"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL = "INTERNAL"


_STATUS = {
    ErrorCode.VALIDATION_ERROR: 400,
    ErrorCode.USER_NOT_FOUND: 404,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.CONVERSATION_NOT_FOUND: 404,
    ErrorCode.REMINDER_NOT_FOUND: 404,
    ErrorCode.REMINDER_LIMIT_REACHED: 409,
    ErrorCode.CHALLENGE_NOT_FOUND: 404,
    ErrorCode.CHALLENGE_ALREADY_ACTIVE: 409,
    ErrorCode.NO_RESCUE_LEFT: 409,
    ErrorCode.AMOUNT_NEEDED: 400,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.INTERNAL: 500,
}
RATE_MESSAGES = {
    "minute": "Bạn nhắn hơi nhanh, đợi chút rồi thử lại nhé.",
    "day": f"Hôm nay bạn đã nhắn đủ {PER_DAY} tin rồi, mai mình trò chuyện tiếp nhé.",
}
REMINDER_RATE_MESSAGES = {
    "minute": "Bạn thao tác hơi nhanh, đợi chút rồi thử lại nhé.",
    "day": "Hôm nay bạn đã sửa lời nhắc nhiều lần rồi, mai mình làm tiếp nhé.",
}
INVALID_REMINDER = (
    "Lời nhắc chưa hợp lệ. Bạn kiểm tra lại tên (1 đến 60 ký tự), số tiền "
    "(tối đa 1.000.000.000đ) và ngày đến hạn giúp mình nhé."
)
INVALID_CHALLENGE = (
    "Thử thách chưa hợp lệ. Số tiền mỗi ngày từ 1.000đ đến 1.000.000đ, tên khoản "
    "tối đa 40 ký tự, số ngày (nếu có) từ 3 đến 30 bạn nhé."
)
INVALID_DUE_DATE = "Ngày đến hạn phải từ hôm nay và trong vòng 5 năm tới bạn nhé."
MESSAGES = {
    ErrorCode.VALIDATION_ERROR: (
        "Tin nhắn chưa hợp lệ. Bạn gõ từ 1 đến 1000 ký tự rồi gửi lại giúp mình nhé."
    ),
    ErrorCode.USER_NOT_FOUND: "Không tìm thấy tài khoản này. Bạn chọn lại tài khoản mẫu nhé.",
    ErrorCode.UNAUTHORIZED: "Phiên làm việc đã hết hạn, bạn chọn lại tài khoản giúp mình nhé.",
    ErrorCode.FORBIDDEN: "Bạn chỉ xem được tài khoản đang chọn thôi nhé.",
    ErrorCode.CONVERSATION_NOT_FOUND: (
        "Cuộc trò chuyện này không còn nữa, mình bắt đầu cuộc mới nhé."
    ),
    ErrorCode.REMINDER_NOT_FOUND: "Không tìm thấy lời nhắc này, có thể nó đã được xoá rồi.",
    ErrorCode.REMINDER_LIMIT_REACHED: (
        f"Bạn đã có {MAX_ACTIVE} lời nhắc rồi, xoá bớt một khoản rồi thêm lại nhé."
    ),
    ErrorCode.CHALLENGE_NOT_FOUND: "Hiện chưa có thử thách nào đang chạy.",
    ErrorCode.CHALLENGE_ALREADY_ACTIVE: (
        "Bạn đang có một thử thách rồi, xong hoặc dừng thử thách đó rồi bắt đầu cái mới nhé."
    ),
    ErrorCode.NO_RESCUE_LEFT: "Lượt cứu chuỗi đã dùng hết rồi, mình làm lại từ đầu nhé 💪",
    ErrorCode.AMOUNT_NEEDED: (
        "Khoản này chưa có trong chi tiêu gần đây, bạn nhập số tiền mỗi ngày "
        "thường chi giúp mình nhé."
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
    messages = RATE_MESSAGES if exc.scope == "chat" else REMINDER_RATE_MESSAGES
    return error_response(
        ErrorCode.RATE_LIMITED,
        messages[exc.window],
        {"Retry-After": str(exc.retry_after)},
    )


async def _validation(request: Request, exc: Exception) -> JSONResponse:
    path = request.url.path
    if "/reminders" in path:
        return error_response(ErrorCode.VALIDATION_ERROR, INVALID_REMINDER)
    if "/challenge" in path:
        return error_response(ErrorCode.VALIDATION_ERROR, INVALID_CHALLENGE)
    return error_response(ErrorCode.VALIDATION_ERROR)


async def _due_date(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.VALIDATION_ERROR, INVALID_DUE_DATE)


async def _reminder_not_found(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.REMINDER_NOT_FOUND)


async def _reminder_limit(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.REMINDER_LIMIT_REACHED)


async def _user_not_found(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.USER_NOT_FOUND)


async def _conversation_not_found(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.CONVERSATION_NOT_FOUND)


async def _known_failure(request: Request, exc: Exception) -> JSONResponse:
    logger.warning("request_failed type=%s", type(exc).__name__)
    return error_response(ErrorCode.INTERNAL)


async def _challenge_not_found(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.CHALLENGE_NOT_FOUND)


async def _challenge_active(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.CHALLENGE_ALREADY_ACTIVE)


async def _no_rescue(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.NO_RESCUE_LEFT)


async def _amount_needed(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.AMOUNT_NEEDED)


async def _invalid_challenge(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.VALIDATION_ERROR, INVALID_CHALLENGE)


async def _unauthorized(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.UNAUTHORIZED)


async def _forbidden(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.FORBIDDEN)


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
    app.add_exception_handler(InvalidSessionError, _unauthorized)
    app.add_exception_handler(ForbiddenUserError, _forbidden)
    app.add_exception_handler(ConversationNotFoundError, _conversation_not_found)
    app.add_exception_handler(InvalidDueDateError, _due_date)
    app.add_exception_handler(ReminderNotFoundError, _reminder_not_found)
    app.add_exception_handler(ReminderLimitError, _reminder_limit)
    app.add_exception_handler(ChallengeNotFoundError, _challenge_not_found)
    app.add_exception_handler(ChallengeActiveError, _challenge_active)
    app.add_exception_handler(NoRescueLeftError, _no_rescue)
    app.add_exception_handler(CannotRescueError, _no_rescue)
    app.add_exception_handler(InvalidChallengeError, _invalid_challenge)
    app.add_exception_handler(AmountNeededError, _amount_needed)
    app.add_exception_handler(RateLimitedError, _rate_limited)
    app.add_exception_handler(ChatTimeoutError, _known_failure)
    app.add_exception_handler(LanguageModelError, _known_failure)
    app.add_middleware(UnhandledErrorMiddleware)

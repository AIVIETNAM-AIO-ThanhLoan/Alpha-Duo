"""Error bodies, status codes and CORS headers, including on unhandled 500s."""

from collections.abc import Awaitable, Callable

import pytest
from fastapi.testclient import TestClient

from app.adapters.api.errors import MESSAGES, ErrorCode
from app.application.chat import ChatTimeoutError
from app.application.llm import LanguageModelError
from app.application.ports import ConversationNotFoundError, ProfileNotFoundError
from app.config import Settings
from app.main import create_app

ORIGIN = "http://localhost:5173"
ERRORS: dict[str, Exception] = {
    "user": ProfileNotFoundError("x"),
    "conversation": ConversationNotFoundError("x"),
    "timeout": ChatTimeoutError("x"),
    "bedrock": LanguageModelError("x"),
    "bug": RuntimeError("secret detail 9988776655"),
}


def _raiser(exc: Exception) -> Callable[[], Awaitable[None]]:
    async def boom() -> None:
        raise exc

    return boom


@pytest.fixture
def client() -> TestClient:
    app = create_app(Settings(allowed_origins=[ORIGIN]))
    for name, exc in ERRORS.items():
        app.add_api_route(f"/boom/{name}", _raiser(exc))
    return TestClient(app)


@pytest.mark.parametrize(
    ("name", "status", "code"),
    [
        ("user", 404, ErrorCode.USER_NOT_FOUND),
        ("conversation", 404, ErrorCode.CONVERSATION_NOT_FOUND),
        ("timeout", 500, ErrorCode.INTERNAL),
        ("bedrock", 500, ErrorCode.INTERNAL),
        ("bug", 500, ErrorCode.INTERNAL),
    ],
)
def test_contract_error_with_cors_header(
    client: TestClient, name: str, status: int, code: ErrorCode
) -> None:
    response = client.get(f"/boom/{name}", headers={"Origin": ORIGIN})

    assert response.status_code == status
    assert response.json() == {"error": {"code": code, "message": MESSAGES[code]}}
    assert response.headers["access-control-allow-origin"] == ORIGIN


def test_unhandled_error_leaks_no_detail(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    response = client.get("/boom/bug", headers={"Origin": ORIGIN})

    assert "9988776655" not in response.text
    assert "unhandled_error path=/boom/bug" in caplog.text


def test_unknown_route_keeps_plain_404_so_the_frontend_falls_back(client: TestClient) -> None:
    response = client.get("/users/minh/summary")

    assert response.status_code == 404
    assert "error" not in response.json()

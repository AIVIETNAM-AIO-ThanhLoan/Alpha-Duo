from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

REQUEST_ID = "1b4e28ba-2fa1-4d3b-a3f5-ef19b5a7633b"


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings(allowed_origins=["http://localhost:5173"])))


def _body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "userId": "minh",
        "conversationId": None,
        "message": "Còn đủ tiền tới lương không?",
        "requestId": REQUEST_ID,
    }
    return body | overrides


def test_new_conversation_gets_an_id(client: TestClient) -> None:
    response = client.post("/chat", json=_body())

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"reply", "conversationId", "requestId"}
    assert data["reply"]
    assert data["conversationId"].startswith("conv-")
    assert data["requestId"] == REQUEST_ID


def test_existing_conversation_id_is_kept(client: TestClient) -> None:
    response = client.post("/chat", json=_body(conversationId="conv-7f3a9c", serious=True))

    assert response.status_code == 200
    assert response.json()["conversationId"] == "conv-7f3a9c"


@pytest.mark.parametrize(
    "overrides",
    [
        {"message": "   "},
        {"message": "a" * 1001},
        {"requestId": "not-a-uuid"},
        {"userId": ""},
    ],
)
def test_invalid_request_returns_contract_error(
    client: TestClient, overrides: dict[str, Any]
) -> None:
    response = client.post("/chat", json=_body(**overrides))

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"]


def test_missing_field_returns_contract_error(client: TestClient) -> None:
    body = _body()
    del body["requestId"]

    response = client.post("/chat", json=body)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"

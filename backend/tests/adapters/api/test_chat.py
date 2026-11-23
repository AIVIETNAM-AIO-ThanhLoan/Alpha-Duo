from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_chat_returns_reply_matching_frontend_contract() -> None:
    client = TestClient(create_app(Settings(allowed_origins=["http://localhost:5173"])))
    body = {
        "userId": "demo-minh",
        "messages": [
            {"role": "user", "content": "Chào bạn"},
            {"role": "assistant", "content": "Chào Minh!"},
            {"role": "user", "content": "Tháng này tôi tiêu bao nhiêu?"},
        ],
    }

    response = client.post("/chat", json=body)

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"reply"}
    assert isinstance(data["reply"], str) and data["reply"]

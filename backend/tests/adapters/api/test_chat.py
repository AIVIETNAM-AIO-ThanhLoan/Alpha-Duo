"""POST /chat end to end: real ChatService and DynamoDB adapters on moto, fake AI."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from boto3.dynamodb.conditions import Key
from fastapi.testclient import TestClient

from app.application.llm import LlmReply, Text, ToolCall, ToolReturn
from app.application.safety import GuardedChat
from app.config import Settings
from app.domain.models import VN_TZ
from app.main import build_services, create_app
from tests.dynamo import moto_table, put_seed_items
from tests.fakes import FixedClock, ScriptedModel
from tests.seed_data import expectations
from tests.session_client import SessionClient

ORIGIN = "http://localhost:5173"
REQUEST_ID = "1b4e28ba-2fa1-4d3b-a3f5-ef19b5a7633b"
QUESTION = "Còn đủ tiền tới lương không?"


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, ScriptedModel, Any]]:
    model = ScriptedModel(
        [
            LlmReply((ToolCall("c1", "runway", {}),), "tool_use", 900, 20),
            LlmReply((Text("Với **272.499đ** thì tới 29/11 là cạn."),), "end_turn", 1100, 40),
        ]
    )
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=["http://localhost:5173"])
        clock = FixedClock(datetime(2026, 11, 25, 9, 30, tzinfo=VN_TZ))
        services = build_services(settings, table, model, clock, new_id=lambda: "conv-new")
        yield SessionClient(create_app(settings, services)), model, table


def _body(**overrides: Any) -> dict[str, Any]:
    body = {"userId": "minh", "conversationId": None, "message": QUESTION, "requestId": REQUEST_ID}
    return body | overrides


def test_minh_gets_runway_numbers_and_the_turn_is_saved(env: Any) -> None:
    client, model, table = env

    response = client.post("/chat", json=_body())

    assert response.status_code == 200
    assert response.json() == {
        "reply": "Với **272.499đ** thì tới 29/11 là cạn.",
        "conversationId": "conv-new",
        "requestId": REQUEST_ID,
    }
    result = model.calls[1][1][-1].blocks[0]
    assert isinstance(result, ToolReturn) and result.ok
    expected = expectations()["users"]["minh"]
    for key in ("balance", "shortfallAtPayday", "nextPayday"):
        assert result.content[key] == expected[key]
    assert result.content["brokeDate"] == expected["runOutDate"]
    assert result.content["daysUntilBroke"] == 4  # 25/11 -> 29/11, not in the expectations file
    saved = table.query(
        KeyConditionExpression=Key("PK").eq("USER#minh")
        & Key("SK").begins_with("CONV#conv-new#MSG#")
    )["Items"]
    assert [m["role"] for m in saved] == ["user", "assistant"]


@pytest.mark.parametrize(
    ("overrides", "status", "code"),
    [
        ({"userId": "nobody"}, 401, "UNAUTHORIZED"),
        ({"conversationId": "conv-gone"}, 404, "CONVERSATION_NOT_FOUND"),
        ({"message": "   "}, 400, "VALIDATION_ERROR"),
        ({"message": "a" * 1001}, 400, "VALIDATION_ERROR"),
        ({"requestId": "not-a-uuid"}, 400, "VALIDATION_ERROR"),
    ],
)
def test_contract_errors(env: Any, overrides: dict[str, Any], status: int, code: str) -> None:
    client, model, _ = env

    response = client.post("/chat", json=_body(**overrides))

    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert model.calls == []


def test_existing_seed_conversation_continues(env: Any) -> None:
    client, model, _ = env

    response = client.post("/chat", json=_body(conversationId="conv-001", serious=True))

    assert response.status_code == 200 and response.json()["conversationId"] == "conv-001"
    assert len(model.calls[0][1]) > 1  # yesterday's history went to the model
    rules, user_block = model.calls[0][0]
    assert "Chế độ nghiêm túc: true" in user_block
    assert "Chế độ nghiêm túc: true" not in rules  # the rules block never changes per request


def test_default_wiring_builds_from_environment_without_network() -> None:
    app = create_app(Settings(allowed_origins=["http://localhost:5173"]))

    assert isinstance(app.state.chat_service, GuardedChat)


@dataclass
class TickingClock:
    """Moves 1 ms per read, so each turn gets its own message keys."""

    moment: datetime

    def now(self) -> datetime:
        self.moment += timedelta(milliseconds=1)
        return self.moment

    def today(self) -> date:
        return self.moment.date()


def _client_with_reply(
    monkeypatch: pytest.MonkeyPatch, text: str
) -> Iterator[tuple[TestClient, Any]]:
    model = ScriptedModel([LlmReply((Text(text),), "end_turn", 1, 1)])
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=[ORIGIN])
        clock = FixedClock(datetime(2026, 11, 25, 9, 30, tzinfo=VN_TZ))
        services = build_services(settings, table, model, clock, new_id=lambda: "conv-t")
        yield SessionClient(create_app(settings, services)), table


def _saved(table: Any) -> list[dict[str, Any]]:
    key = Key("PK").eq("USER#minh") & Key("SK").begins_with("CONV#conv-t")
    items: list[dict[str, Any]] = table.query(KeyConditionExpression=key)["Items"]
    return items


def test_thinking_is_stripped_before_saving_and_returning(monkeypatch: pytest.MonkeyPatch) -> None:
    raw = (
        "<thinking>Based on the `runway` tool...\nmore</thinking>\n\n"
        "Còn **10** ngày nữa là tới lương."
    )
    for client, table in _client_with_reply(monkeypatch, raw):
        response = client.post("/chat", json=_body())

        assert response.status_code == 200
        assert response.json()["reply"] == "Còn **10** ngày nữa là tới lương."
        stored = [m["content"] for m in _saved(table) if m.get("role") == "assistant"]
        assert stored == ["Còn **10** ngày nữa là tới lương."]


def test_reply_that_is_only_thinking_is_a_contract_error(monkeypatch: pytest.MonkeyPatch) -> None:
    for client, table in _client_with_reply(monkeypatch, "<thinking>only reasoning</thinking>\n"):
        response = client.post("/chat", json=_body(), headers={"Origin": ORIGIN})

        assert response.status_code == 500
        assert response.json()["error"]["code"] == "INTERNAL"
        assert response.headers["access-control-allow-origin"] == ORIGIN
        assert _saved(table) == []  # no conversation, no messages


def test_eleventh_message_in_a_minute_gets_429_and_replays_are_free(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = ScriptedModel([LlmReply((Text("ok"),), "end_turn", 1, 1)])
    clock = TickingClock(datetime(2026, 11, 25, 9, 30, 30, tzinfo=VN_TZ))
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=[ORIGIN])
        client = SessionClient(create_app(settings, build_services(settings, table, model, clock)))
        _assert_minute_limit(client)


def _assert_minute_limit(client: TestClient) -> None:
    ids = [str(uuid4()) for _ in range(11)]
    for request_id in ids[:10]:
        assert client.post("/chat", json=_body(requestId=request_id)).status_code == 200

    refused = client.post("/chat", json=_body(requestId=ids[10]), headers={"Origin": ORIGIN})
    replay = client.post("/chat", json=_body(requestId=ids[0]))

    assert refused.status_code == 429
    assert refused.json()["error"] == {
        "code": "RATE_LIMITED",
        "message": "Bạn nhắn hơi nhanh, đợi chút rồi thử lại nhé.",
    }
    assert refused.headers["retry-after"] == "30"
    assert refused.headers["access-control-allow-origin"] == ORIGIN
    assert replay.status_code == 200  # an already answered requestId is not counted


def test_same_request_id_twice_answers_once(env: Any) -> None:
    client, model, table = env

    first = client.post("/chat", json=_body())
    second = client.post("/chat", json=_body(message="tin khác, cùng requestId"))

    assert second.status_code == 200 and second.json() == first.json()
    assert len(model.calls) == 2  # both rounds belong to the first request only
    saved = table.query(
        KeyConditionExpression=Key("PK").eq("USER#minh")
        & Key("SK").begins_with("CONV#conv-new#MSG#")
    )["Items"]
    assert len(saved) == 2
    ledger = table.get_item(Key={"PK": "USER#minh", "SK": f"REQ#{REQUEST_ID}"})["Item"]
    assert ledger["status"] == "done"
    assert ledger["expiresAt"] == int(datetime(2026, 11, 25, 9, 40, tzinfo=VN_TZ).timestamp())

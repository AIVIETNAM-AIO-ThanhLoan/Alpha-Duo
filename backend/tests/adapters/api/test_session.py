"""Sessions end to end on moto: the user always comes from the token, never from the request."""

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.application.sessions import SESSION_TTL, token_hash
from app.config import Settings
from app.domain.models import VN_TZ
from app.main import build_services, create_app
from tests.dynamo import moto_table, put_seed_items
from tests.fakes import FixedClock, ScriptedModel

ORIGIN = "http://localhost:5173"
NOW = datetime(2026, 11, 25, 9, 30, tzinfo=VN_TZ)


class Clock(FixedClock):
    def later(self, delta: timedelta) -> None:
        object.__setattr__(self, "moment", self.moment + delta)


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Clock, Any]]:
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=[ORIGIN])
        clock = Clock(NOW)
        services = build_services(settings, table, ScriptedModel([]), clock)
        yield TestClient(create_app(settings, services)), clock, table


def _sign_in(client: TestClient, user: str = "minh") -> str:
    response = client.post("/session", json={"userId": user})
    assert response.status_code == 201
    token: str = response.json()["token"]
    return token


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "Origin": ORIGIN}


def _code(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


def test_sample_account_gets_a_token_and_the_table_keeps_only_its_hash(env: Any) -> None:
    client, _, table = env

    body = client.post("/session", json={"userId": "minh"}).json()

    assert body["userId"] == "minh"
    assert datetime.fromisoformat(body["expiresAt"]) == NOW + SESSION_TTL
    sessions = [i for i in table.scan()["Items"] if i.get("entityType") == "SESSION"]
    assert [s["PK"] for s in sessions] == [f"SESSION#{token_hash(body['token'])}"]
    assert body["token"] not in str(sessions)


def test_unknown_user_gets_no_session(env: Any) -> None:
    client, _, _ = env

    assert _code(client.post("/session", json={"userId": "nobody"})) == (404, "USER_NOT_FOUND")


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer nope"}, {"Authorization": "x"}])
def test_no_or_bad_token_is_401(env: Any, headers: dict[str, str]) -> None:
    client, _, _ = env

    response = client.get("/users/minh/summary", headers={**headers, "Origin": ORIGIN})

    assert _code(response) == (401, "UNAUTHORIZED")
    assert response.headers["access-control-allow-origin"] == ORIGIN


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/users/lan/summary"),
        ("GET", "/users/lan/reminders"),
        ("POST", "/users/lan/reminders"),
        ("DELETE", "/users/lan/reminders/gym"),
        ("GET", "/users/lan/challenge"),
        ("GET", "/users/lan/challenge/suggestions"),
        ("POST", "/users/lan/challenge/checkin"),
    ],
)
def test_a_session_cannot_reach_another_user(env: Any, method: str, path: str) -> None:
    client, _, table = env
    token = _sign_in(client)

    def lans_items() -> list[Any]:
        return [i for i in table.scan()["Items"] if i["PK"] == "USER#lan"]

    before = lans_items()
    body = {"requestId": str(uuid4()), "name": "x", "amount": 1_000, "dueDate": "2026-11-28"}

    response = client.request(method, path, json=body, headers=_auth(token))

    assert _code(response) == (403, "FORBIDDEN")
    assert lans_items() == before


def test_chat_takes_the_user_from_the_token(env: Any) -> None:
    client, _, _ = env
    body = {"userId": "lan", "message": "Còn đủ tiền không?", "requestId": str(uuid4())}

    response = client.post("/chat", json=body, headers=_auth(_sign_in(client, "minh")))

    assert _code(response) == (403, "FORBIDDEN")


def test_own_data_works_and_an_expired_token_does_not(env: Any) -> None:
    client, clock, _ = env
    token = _sign_in(client)

    assert client.get("/users/minh/summary", headers=_auth(token)).status_code == 200
    clock.later(SESSION_TTL)
    assert _code(client.get("/users/minh/summary", headers=_auth(token))) == (401, "UNAUTHORIZED")


def test_cors_allows_the_authorization_header(env: Any) -> None:
    client, _, _ = env

    preflight = client.options(
        "/users/minh/summary",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )

    assert preflight.status_code == 200
    assert "authorization" in preflight.headers["access-control-allow-headers"].lower()

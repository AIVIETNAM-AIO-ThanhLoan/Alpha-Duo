"""GET /users/{userId}/reminders on moto, today pinned to the seed expectations date."""

import asyncio
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import modules as tool_modules
from app.adapters.dynamodb.finance import DynamoFinanceReader
from app.application.registry import discover
from app.application.tools import ToolContext
from app.config import Settings
from app.domain.models import VN_TZ
from app.main import build_services, create_app
from tests.dynamo import moto_table, put_seed_items
from tests.fakes import FixedClock, ScriptedModel, without_id
from tests.seed_data import expectations, seed_today
from tests.session_client import SessionClient

ORIGIN = "http://localhost:5173"
NOW = datetime(2026, 11, 25, 9, 30, tzinfo=VN_TZ)


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Any]]:
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=[ORIGIN])
        services = build_services(settings, table, ScriptedModel([]), FixedClock(NOW))
        yield SessionClient(create_app(settings, services)), table


@pytest.mark.parametrize("user_id", ["minh", "lan", "co-ha"])
def test_upcoming_is_the_next_seven_days_from_seed_expectations(env: Any, user_id: str) -> None:
    client, _ = env
    week = expectations()["users"][user_id]["questions"][1]["answer"]

    body = client.get(f"/users/{user_id}/reminders").json()

    assert body["userId"] == user_id and body["asOf"] == "2026-11-25T09:30:00+07:00"
    assert body["upcoming"] == week["items"]
    assert body["upcomingTotal"] == week["total"]


def test_minh_sees_overdue_wifi_and_co_ha_sees_tomorrow_first(env: Any) -> None:
    client, _ = env

    minh = client.get("/users/minh/reminders").json()
    co_ha = client.get("/users/co-ha/reminders").json()

    assert minh["overdue"] == [
        {"recurId": "wifi", "name": "Wifi chia phòng", "dueDate": "2026-11-10", "amount": 100000}
    ]
    assert co_ha["overdue"] == []
    assert (co_ha["upcoming"][0]["name"], co_ha["upcoming"][0]["dueDate"]) == (
        "Thuốc huyết áp",
        "2026-11-26",
    )


def test_card_matches_the_recurring_expenses_tool(env: Any) -> None:
    client, table = env
    card = client.get("/users/minh/reminders").json()
    tool = discover(tool_modules, ["recurring_expenses"])["recurring_expenses"]

    result = asyncio.run(
        tool.invoke(ToolContext("minh", seed_today(), DynamoFinanceReader(table, "minh")), {})
    )

    # The card keeps recurId for editing; the model never gets it.
    assert card["upcomingTotal"] == result.content["upcomingTotal"]
    for key in ("overdue", "upcoming"):
        assert [without_id(p) for p in card[key]] == result.content[key]


def test_unknown_user_cannot_get_a_session_so_is_401(env: Any) -> None:
    client, _ = env

    response = client.get("/users/nobody/reminders", headers={"Origin": ORIGIN})

    # No sample account, no session (POST /session answers 404 USER_NOT_FOUND).
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["access-control-allow-origin"] == ORIGIN

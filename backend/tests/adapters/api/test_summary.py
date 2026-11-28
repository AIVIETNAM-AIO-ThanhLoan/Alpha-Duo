"""GET /users/{userId}/summary on moto, with today pinned to the seed expectations date."""

import asyncio
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import modules as tool_modules
from app.adapters.dynamodb.finance import DynamoFinanceReader
from app.application.registry import discover
from app.application.summary import SummaryService
from app.application.tools import ToolContext
from app.config import Settings
from app.domain.models import VN_TZ
from app.main import create_app
from tests.dynamo import moto_table, put_seed_items
from tests.fakes import FixedClock
from tests.seed_data import expectations, seed_today

ORIGIN = "http://localhost:5173"
NOW = datetime(2026, 11, 25, 9, 30, 15, 987000, tzinfo=VN_TZ)


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Any]]:
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        service = SummaryService(lambda uid: DynamoFinanceReader(table, uid), FixedClock(NOW))
        app = create_app(Settings(allowed_origins=[ORIGIN]), summary_service=service)
        yield TestClient(app), table


@pytest.mark.parametrize(
    ("user_id", "name", "payday", "days"),
    [("minh", "Minh", 5, 10), ("lan", "Lan", 10, 15), ("co-ha", "Cô Hà", 5, 10)],
)
def test_summary_matches_seed_expectations(
    env: Any, user_id: str, name: str, payday: int, days: int
) -> None:
    client, _ = env
    expected = expectations()["users"][user_id]

    response = client.get(f"/users/{user_id}/summary", headers={"Origin": ORIGIN})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert response.json() == {
        "userId": user_id,
        "displayName": name,
        "balance": expected["balance"],
        "spentThisMonth": expected["questions"][2]["answer"]["spentThisMonth"],
        "payday": payday,
        "nextPayday": expected["nextPayday"],
        "daysToPayday": days,
        "asOf": "2026-11-25T09:30:15+07:00",
    }


def test_card_and_runway_tool_give_the_same_numbers(env: Any) -> None:
    client, table = env
    card = client.get("/users/lan/summary").json()
    tool = discover(tool_modules, ["runway"])["runway"]

    result = asyncio.run(
        tool.invoke(ToolContext("lan", seed_today(), DynamoFinanceReader(table, "lan")), {})
    )

    for key in ("balance", "spentThisMonth", "nextPayday", "daysToPayday"):
        assert card[key] == result.content[key]


def test_unknown_user_is_a_contract_404(env: Any) -> None:
    client, _ = env

    response = client.get("/users/nobody/summary", headers={"Origin": ORIGIN})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "USER_NOT_FOUND"
    assert response.headers["access-control-allow-origin"] == ORIGIN

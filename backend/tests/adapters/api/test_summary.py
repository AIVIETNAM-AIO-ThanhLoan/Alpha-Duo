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
from app.application.tools import ToolContext
from app.config import Settings
from app.domain.models import VN_TZ
from app.main import build_services, create_app
from tests.dynamo import moto_table, put_seed_items
from tests.fakes import FixedClock, ScriptedModel
from tests.seed_data import expectations, seed_today
from tests.session_client import SessionClient

ORIGIN = "http://localhost:5173"
# (fixedBeforePayday, safeDailySpend, shortEvenIfNoSpending) on the seed date 25/11
ALLOWANCE = {
    "minh": (1_900_000, 0, 1_627_501),
    "lan": (6_400_000, 500_118, 0),
    "co-ha": (2_650_000, 104_178, 0),
}
NOW = datetime(2026, 11, 25, 9, 30, 15, 987000, tzinfo=VN_TZ)


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Any]]:
    with moto_table(monkeypatch) as table:
        put_seed_items(table)
        settings = Settings(allowed_origins=[ORIGIN])
        services = build_services(settings, table, ScriptedModel([]), FixedClock(NOW))
        yield SessionClient(create_app(settings, services)), table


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
    body = response.json()
    points = body.pop("points")
    assert body == {
        "userId": user_id,
        "displayName": name,
        "balance": expected["balance"],
        "spentThisMonth": expected["questions"][2]["answer"]["spentThisMonth"],
        "payday": payday,
        "nextPayday": expected["nextPayday"],
        "daysToPayday": days,
        "brokeDate": expected["runOutDate"],
        "shortfallAtPayday": expected["shortfallAtPayday"],
        "fixedBeforePayday": ALLOWANCE[user_id][0],
        "safeDailySpend": ALLOWANCE[user_id][1],
        "shortEvenIfNoSpending": ALLOWANCE[user_id][2],
        # Lan's only payment today is a fixed one (insurance), which is not daily spending.
        "spentToday": 0,
        "leftToday": ALLOWANCE[user_id][1],
        "overspentToday": 0,
        "asOf": "2026-11-25T09:30:15+07:00",
    }
    assert len(points) == days + 1
    assert points[0] == {"date": "2026-11-25", "balance": expected["balance"], "dueItems": []}
    assert points[-1]["date"] == expected["nextPayday"]
    assert points[-1]["balance"] == expected["shortfallAtPayday"]


def test_points_list_payments_and_run_out_where_the_runway_tool_says(env: Any) -> None:
    client, _ = env

    body = client.get("/users/minh/summary").json()

    by_date = {p["date"]: p for p in body["points"]}
    assert by_date["2026-11-30"]["dueItems"] == [{"name": "Xăng xe", "amount": 100000}]
    first_negative = next(p["date"] for p in body["points"] if p["balance"] < 0)
    assert first_negative == body["brokeDate"] == "2026-11-29"


def test_card_and_runway_tool_give_the_same_numbers(env: Any) -> None:
    client, table = env
    card = client.get("/users/lan/summary").json()
    tool = discover(tool_modules, ["runway"])["runway"]

    result = asyncio.run(
        tool.invoke(ToolContext("lan", seed_today(), DynamoFinanceReader(table, "lan")), {})
    )

    for key in ("balance", "spentThisMonth", "nextPayday", "daysToPayday", "shortfallAtPayday"):
        assert card[key] == result.content[key]


def test_unknown_user_cannot_get_a_session_so_is_401(env: Any) -> None:
    client, _ = env

    response = client.get("/users/nobody/summary", headers={"Origin": ORIGIN})

    # No sample account, no session (POST /session answers 404 USER_NOT_FOUND).
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["access-control-allow-origin"] == ORIGIN

import asyncio

import pytest

import app.modules
from app.application.registry import discover
from app.application.tools import ToolResult
from tests.fakes import seed_context, without_id
from tests.seed_data import expectations


def _call(user_id: str, raw: dict[str, object] | None = None) -> ToolResult:
    tool = discover(app.modules, ["recurring_expenses"])["recurring_expenses"]
    return asyncio.run(tool.invoke(seed_context(user_id), raw or {}))


@pytest.mark.parametrize("user_id", ["minh", "lan", "co-ha"])
def test_upcoming_matches_seed_expectations(user_id: str) -> None:
    week = expectations()["users"][user_id]["questions"][1]["answer"]

    content = _call(user_id).content

    assert content["upcoming"] == [without_id(i) for i in week["items"]]
    assert content["upcomingTotal"] == week["total"]


def test_minh_has_overdue_wifi_with_its_name() -> None:
    content = _call("minh").content

    assert content["overdue"] == [
        {"name": "Wifi chia phòng", "dueDate": "2026-11-10", "amount": 100000}
    ]


def test_lan_monthly_total_sums_every_monthly_bill() -> None:
    content = _call("lan").content

    assert content["monthlyTotal"] == 6_000_000 + 800_000 + 1_500_000 + 400_000 + 700_000
    assert content["weekly"] == []
    assert content["overdue"] == []


def test_co_ha_weekly_market_is_listed_separately_not_converted() -> None:
    content = _call("co-ha").content
    weekly = {w["name"]: w for w in content["weekly"]}

    market = next(w for name, w in weekly.items() if name.startswith("Đi chợ"))
    assert (market["amount"], market["weekday"]) == (350_000, "Thứ Bảy")
    monthly_sum = sum(m["amount"] for m in content["monthly"])
    assert content["monthlyTotal"] == monthly_sum


def test_arguments_from_the_ai_are_rejected() -> None:
    result = _call("minh", {"add": "Học phí 5 triệu"})

    assert not result.ok

import asyncio

import pytest

import app.modules
from app.application.registry import discover
from app.application.tools import ToolResult
from tests.fakes import seed_context
from tests.seed_data import expectations

SEED_KEYS = ["balance", "dailyVariable", "nextPayday", "runOutDate", "shortfallAtPayday"]


def _call(user_id: str, raw: dict[str, object]) -> ToolResult:
    tool = discover(app.modules, ["runway"])["runway"]
    return asyncio.run(tool.invoke(seed_context(user_id), raw))


@pytest.mark.parametrize("user_id", ["minh", "lan", "co-ha"])
def test_output_matches_seed_expectations(user_id: str) -> None:
    expected = expectations()["users"][user_id]

    result = _call(user_id, {})

    assert result.ok
    assert {k: result.content[k] for k in SEED_KEYS} == {k: expected[k] for k in SEED_KEYS}
    spent = expected["questions"][2]["answer"]["spentThisMonth"]
    assert result.content["spentThisMonth"] == spent


def test_minh_is_short_six_days_before_payday() -> None:
    content = _call("minh", {}).content

    assert content["enough"] is False
    assert content["daysBeforePayday"] == 6
    assert content["daysToPayday"] == 10


def test_lan_has_enough() -> None:
    content = _call("lan", {}).content

    assert content["enough"] is True
    assert content["runOutDate"] is None and content["daysBeforePayday"] is None


@pytest.mark.parametrize("raw", [{"balance": 100_000_000}, {"userId": "lan"}])
def test_numbers_or_user_from_the_ai_are_rejected(raw: dict[str, object]) -> None:
    result = _call("minh", raw)

    assert not result.ok
    assert "Invalid input" in str(result.content["error"])

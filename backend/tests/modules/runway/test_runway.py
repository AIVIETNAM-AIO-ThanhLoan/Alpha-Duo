import asyncio

import pytest

import app.modules
from app.application.registry import discover
from app.application.tools import ToolResult
from tests.fakes import seed_context
from tests.seed_data import expectations

SEED_KEYS = ["balance", "dailyVariable", "nextPayday", "shortfallAtPayday"]


def _call(user_id: str, raw: dict[str, object]) -> ToolResult:
    tool = discover(app.modules, ["runway"])["runway"]
    return asyncio.run(tool.invoke(seed_context(user_id), raw))


@pytest.mark.parametrize("user_id", ["minh", "lan", "co-ha"])
def test_output_matches_seed_expectations(user_id: str) -> None:
    expected = expectations()["users"][user_id]

    result = _call(user_id, {})

    assert result.ok
    assert {k: result.content[k] for k in SEED_KEYS} == {k: expected[k] for k in SEED_KEYS}
    assert result.content["brokeDate"] == expected["runOutDate"]  # same date, clearer name
    spent = expected["questions"][2]["answer"]["spentThisMonth"]
    assert result.content["spentThisMonth"] == spent


def test_minh_day_counts_are_precomputed_from_today() -> None:
    content = _call("minh", {}).content  # today = 2026-11-25

    assert content["enough"] is False
    assert content["brokeDate"] == "2026-11-29"
    assert content["daysUntilBroke"] == 4  # 25/11 -> 29/11: what the user means by "còn mấy ngày"
    assert content["daysToPayday"] == 10  # 25/11 -> 05/12
    assert content["shortfallDaysBeforePayday"] == 6  # 29/11 -> 05/12 without money


def test_lan_has_enough() -> None:
    content = _call("lan", {}).content

    assert content["enough"] is True
    assert content["brokeDate"] is None
    assert content["daysUntilBroke"] == 0
    assert content["shortfallDaysBeforePayday"] is None


def test_the_ambiguous_old_fields_are_gone() -> None:
    content = _call("minh", {}).content

    assert "daysBeforePayday" not in content and "runOutDate" not in content
    assert content.keys() >= {"today", "brokeDate", "daysUntilBroke", "daysToPayday"}


# Computed independently from the raw seed JSON (28 days before 2026-11-25, expense, no
# recurId); each user's category totals also sum to dailyVariable * 28 in seed-expectations.
@pytest.mark.parametrize(
    ("user_id", "expected"),
    [
        ("minh", {"category": "shopping", "label": "Mua sắm", "amount": 988_000}),
        ("lan", {"category": "shopping", "label": "Mua sắm", "amount": 7_656_000}),
        ("co-ha", {"category": "food", "label": "Ăn uống", "amount": 1_127_000}),
    ],
)
def test_top_spending_category(user_id: str, expected: dict[str, object]) -> None:
    assert _call(user_id, {}).content["topSpendingCategory"] == expected


@pytest.mark.parametrize("raw", [{"balance": 100_000_000}, {"userId": "lan"}])
def test_numbers_or_user_from_the_ai_are_rejected(raw: dict[str, object]) -> None:
    result = _call("minh", raw)

    assert not result.ok
    assert "Invalid input" in str(result.content["error"])

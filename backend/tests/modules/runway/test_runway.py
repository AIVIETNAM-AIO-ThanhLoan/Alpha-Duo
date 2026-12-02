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


def test_what_if_daily_spend_is_computed_by_code() -> None:
    content = _call("lan", {"dailySpend": 100_000}).content

    assert content["whatIf"] is True
    assert content["dailyVariable"] == 100_000
    assert content["averageDailySpend"] == expectations()["users"]["lan"]["dailyVariable"]
    # 13.901.775 - 6.400.000 fixed - 15 x 100.000
    assert content["shortfallAtPayday"] == 6_001_775
    assert content["spendLabel"].startswith(
        "Tính với mức tiêu 100.000đ mỗi ngày; thực tế đang tiêu"
    )
    assert content["shortfallLabel"] == "Dự kiến còn 6.001.775đ khi tới ngày lương"


def test_without_daily_spend_the_label_says_real_spending() -> None:
    content = _call("minh", {}).content

    assert content["whatIf"] is False
    assert content["spendLabel"] == (
        "Tính với mức tiêu hiện tại: 77.857đ mỗi ngày (trung bình 28 ngày gần nhất)"
    )


@pytest.mark.parametrize(
    "raw",
    [{"dailySpend": -1}, {"dailySpend": "100k"}, {"dailySpend": 1.5}, {"dailySpend": 50_000_001}],
)
def test_bad_daily_spend_is_a_tool_error_not_a_crash(raw: dict[str, object]) -> None:
    result = _call("lan", raw)

    assert not result.ok
    assert "dailySpend" in str(result.content["error"])


def test_schema_sent_to_the_model_is_a_plain_optional_integer() -> None:
    tool = discover(app.modules, ["runway"])["runway"]

    prop = tool.input_schema["properties"]["dailySpend"]

    assert prop["type"] == "integer" and prop["minimum"] == 0 and "anyOf" not in prop
    assert "dailySpend" not in tool.input_schema.get("required", [])


# (balance - fixed expenses before payday) // days to payday, the same as the summary card:
# lan (13.901.775 - 6.400.000) // 15, co-ha (3.691.780 - 2.650.000) // 10; minh is short
# 272.499 - 1.900.000 even without spending. Nothing is spent on 25/11 in the seed.
@pytest.mark.parametrize(
    ("user_id", "daily", "short", "label"),
    [
        (
            "lan",
            500_118,
            0,
            "Mỗi ngày tiêu tối đa 500.118đ (ngoài các khoản cố định) thì đủ tới lương 10/12; "
            "hôm nay còn tiêu được 500.118đ",
        ),
        (
            "co-ha",
            104_178,
            0,
            "Mỗi ngày tiêu tối đa 104.178đ (ngoài các khoản cố định) thì đủ tới lương 05/12; "
            "hôm nay còn tiêu được 104.178đ",
        ),
        ("minh", 0, 1_627_501, "Kể cả không tiêu gì vẫn thiếu 1.627.501đ tới lương 05/12"),
    ],
)
def test_daily_budget_answers_how_much_per_day(
    user_id: str, daily: int, short: int, label: str
) -> None:
    content = _call(user_id, {}).content

    assert (content["safeDailySpend"], content["shortEvenIfNoSpending"]) == (daily, short)
    assert content["dailyBudgetLabel"] == label


def test_daily_budget_does_not_move_with_a_what_if() -> None:
    real = _call("lan", {}).content
    what_if = _call("lan", {"dailySpend": 50_000}).content

    assert what_if["safeDailySpend"] == real["safeDailySpend"]
    assert (
        what_if["brokeLabel"] != real["brokeLabel"]
        or what_if["shortfallLabel"] != real["shortfallLabel"]
    )

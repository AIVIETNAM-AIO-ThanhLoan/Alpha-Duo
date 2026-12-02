import asyncio
from datetime import date, datetime, timedelta, timezone

import pytest

import app.modules
from app.application.registry import discover
from app.domain.models import Transaction, TxType
from app.modules.runway.categories import PRIORITY
from app.modules.spending_breakdown.breakdown import (
    Period,
    comparison_periods,
    spending_breakdown,
)
from app.modules.spending_breakdown.labels import category_line, increase_label, total_label
from tests.fakes import seed_context
from tests.seed_data import expectations

TODAY = date(2026, 11, 25)
VN = timezone(timedelta(hours=7))


def tx(
    on: date,
    amount: int,
    category: str,
    *,
    type_: TxType = TxType.EXPENSE,
    recur_id: str | None = None,
) -> Transaction:
    at = datetime(on.year, on.month, on.day, 12, tzinfo=VN)
    return Transaction(f"{category}-{on}-{amount}", at, type_, amount, category, recur_id)


def _content(user_id: str) -> dict[str, object]:
    tool = discover(app.modules, ["spending_breakdown"])["spending_breakdown"]
    result = asyncio.run(tool.invoke(seed_context(user_id), {}))
    assert result.ok
    return result.content


@pytest.mark.parametrize(
    ("today", "previous"),
    [
        (date(2026, 11, 25), Period(date(2026, 10, 1), date(2026, 10, 25))),
        (date(2026, 3, 31), Period(date(2026, 2, 1), date(2026, 2, 28))),
        (date(2028, 3, 30), Period(date(2028, 2, 1), date(2028, 2, 29))),
        (date(2027, 1, 10), Period(date(2026, 12, 1), date(2026, 12, 10))),
    ],
)
def test_previous_period_is_the_same_days_of_last_month(today: date, previous: Period) -> None:
    current, prev = comparison_periods(today)

    assert current == Period(today.replace(day=1), today)
    assert prev == previous


def test_counts_fixed_expenses_and_ignores_income_and_days_outside_both_periods() -> None:
    txs = [
        tx(date(2026, 11, 3), 100_000, "food"),
        tx(date(2026, 11, 5), 1_800_000, "bills", recur_id="rent"),
        tx(date(2026, 11, 5), 4_500_000, "income", type_=TxType.INCOME),
        tx(date(2026, 10, 26), 999_000, "food"),  # after the 25th of last month
        tx(date(2026, 11, 26), 999_000, "food"),  # after today
    ]

    b = spending_breakdown(txs, TODAY, PRIORITY)

    assert (b.total, b.previous_total) == (1_900_000, 0)
    assert [(c.category, c.amount) for c in b.categories] == [
        ("bills", 1_800_000),
        ("food", 100_000),
    ]


def test_biggest_increase_is_in_dong_among_categories_spent_both_months() -> None:
    txs = [
        tx(date(2026, 10, 2), 100_000, "food"),
        tx(date(2026, 11, 2), 300_000, "food"),  # +200.000đ, +200%
        tx(date(2026, 10, 2), 1_000_000, "shopping"),
        tx(date(2026, 11, 2), 1_500_000, "shopping"),  # +500.000đ, +50%
        tx(date(2026, 11, 2), 2_000_000, "family"),  # new: no % to compare
    ]

    b = spending_breakdown(txs, TODAY, PRIORITY)

    assert b.biggest_increase is not None
    assert (b.biggest_increase.category, b.biggest_increase.change_percent) == ("shopping", 50)
    assert [c.category for c in b.new_categories] == ["family"]


def test_equal_increases_follow_category_priority() -> None:
    txs = [
        tx(date(2026, 10, 2), 100_000, "shopping"),
        tx(date(2026, 11, 2), 200_000, "shopping"),
        tx(date(2026, 10, 2), 100_000, "food"),
        tx(date(2026, 11, 2), 200_000, "food"),
    ]

    b = spending_breakdown(txs, TODAY, PRIORITY)

    assert b.biggest_increase is not None and b.biggest_increase.category == "food"


def test_no_increase_and_percent_rounds_half_up() -> None:
    txs = [tx(date(2026, 10, 2), 200_000, "food"), tx(date(2026, 11, 2), 199_000, "food")]

    b = spending_breakdown(txs, TODAY, PRIORITY)

    assert b.biggest_increase is None
    assert b.categories[0].change_percent == -1  # -0.5% rounds away from zero
    assert increase_label(b) == "Không nhóm nào tăng so với cùng kỳ tháng trước"
    assert category_line(b.categories[0]) == (
        "Ăn uống: 199.000đ (cùng kỳ tháng trước 200.000đ, giảm 1.000đ, tức -1%)"
    )


def test_nothing_spent_last_month() -> None:
    b = spending_breakdown([tx(date(2026, 11, 2), 50_000, "food")], TODAY, PRIORITY)

    assert total_label(b) == (
        "Từ 01/11–25/11 đã tiêu 50.000đ; cùng kỳ tháng trước (01/10–25/10) chưa có khoản chi nào"
    )


@pytest.mark.parametrize("user_id", ["minh", "lan", "co-ha"])
def test_total_matches_runway_spent_this_month(user_id: str) -> None:
    content = _content(user_id)

    spent = expectations()["users"][user_id]["questions"][2]["answer"]["spentThisMonth"]
    assert content["total"] == spent
    categories = content["categories"]
    assert isinstance(categories, list)
    assert sum(c["amount"] for c in categories) == spent


def test_minh_labels() -> None:
    content = _content("minh")

    assert content["totalLabel"] == (
        "Từ 01/11–25/11 đã tiêu 3.842.000đ; cùng kỳ tháng trước (01/10–25/10) là "
        "2.628.000đ, tăng 1.214.000đ, tức +46%"
    )
    assert content["topLabel"] == "Tốn nhiều nhất: Hoá đơn 1.800.000đ (47% tổng chi)"
    assert content["increaseLabel"] == (
        "Tăng mạnh nhất: Di chuyển, 417.000đ so với 100.000đ cùng kỳ tháng trước "
        "(tăng 317.000đ, +317%)"
    )


def test_labels_never_sound_like_running_out_of_money() -> None:
    # reply_filter would strip emoji from an ordinary answer that says these words.
    for user_id in ["minh", "lan", "co-ha"]:
        text = " ".join(str(v) for v in _content(user_id).values()).lower()
        assert not any(w in text for w in ["thiếu", "cạn", "không đủ", "hết tiền"])

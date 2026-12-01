"""What is left to spend today: safe daily spend minus today's non-recurring spending."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from app.domain.forecast import TodayAllowance, spent_today, today_allowance
from app.domain.models import Transaction, TxType

TODAY = date(2026, 11, 25)
VN = timezone(timedelta(hours=7))


def tx(
    amount: int,
    at: datetime,
    *,
    type_: TxType = TxType.EXPENSE,
    recur_id: str | None = None,
) -> Transaction:
    return Transaction(f"t{amount}{at.isoformat()}", at, type_, amount, "food", recur_id)


@pytest.mark.parametrize(
    ("safe", "spent", "expected"),
    [
        (500_118, 0, TodayAllowance(0, 500_118, 0)),
        (500_118, 120_000, TodayAllowance(120_000, 380_118, 0)),
        (500_118, 500_118, TodayAllowance(500_118, 0, 0)),
        (500_118, 545_118, TodayAllowance(545_118, 0, 45_000)),
        # Not enough even without spending: every dong spent today is over the allowance.
        (0, 80_000, TodayAllowance(80_000, 0, 80_000)),
        (0, 0, TodayAllowance(0, 0, 0)),
    ],
)
def test_today_allowance_never_goes_negative(
    safe: int, spent: int, expected: TodayAllowance
) -> None:
    assert today_allowance(safe, spent) == expected


def test_spent_today_counts_only_non_recurring_expenses_dated_today() -> None:
    transactions = [
        tx(50_000, datetime(2026, 11, 25, 8, 0, tzinfo=VN)),
        tx(70_000, datetime(2026, 11, 25, 21, 30, tzinfo=VN)),
        tx(700_000, datetime(2026, 11, 25, 9, 0, tzinfo=VN), recur_id="insurance"),
        tx(4_500_000, datetime(2026, 11, 25, 10, 0, tzinfo=VN), type_=TxType.INCOME),
        tx(30_000, datetime(2026, 11, 24, 23, 59, tzinfo=VN)),
        tx(40_000, datetime(2026, 11, 26, 0, 1, tzinfo=VN)),
    ]

    assert spent_today(transactions, TODAY) == 120_000


def test_spent_today_uses_vietnam_dates_not_utc() -> None:
    # 17:30 UTC on 24/11 is 00:30 on 25/11 in Vietnam; 17:30 UTC on 25/11 is already 26/11.
    transactions = [
        tx(60_000, datetime(2026, 11, 24, 17, 30, tzinfo=UTC)),
        tx(90_000, datetime(2026, 11, 25, 17, 30, tzinfo=UTC)),
    ]

    assert spent_today(transactions, TODAY) == 60_000

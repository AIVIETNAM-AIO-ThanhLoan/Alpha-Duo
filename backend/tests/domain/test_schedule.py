from datetime import date

import pytest

from app.domain.forecast import forecast_runway
from app.domain.models import Cycle, InvalidRecordError, Profile, RecurringExpense
from app.domain.schedule import clamp_day, is_due, monthly_fixed_total, next_payday


def _monthly(day: int, amount: int = 100, active: bool = True) -> RecurringExpense:
    return RecurringExpense("r", "R", amount, Cycle.MONTHLY, "bills", due_day=day, active=active)


def _weekly(weekday: int, amount: int = 10) -> RecurringExpense:
    return RecurringExpense("w", "W", amount, Cycle.WEEKLY, "food", due_weekday=weekday)


def test_clamp_day_uses_last_day_of_short_month() -> None:
    assert clamp_day(2026, 2, 31) == date(2026, 2, 28)
    assert clamp_day(2028, 2, 30) == date(2028, 2, 29)


@pytest.mark.parametrize(
    ("payday", "today", "expected"),
    [
        (5, date(2026, 11, 25), date(2026, 12, 5)),
        (25, date(2026, 11, 24), date(2026, 11, 25)),
        (25, date(2026, 11, 25), date(2026, 12, 25)),
        (10, date(2026, 12, 20), date(2027, 1, 10)),
        (31, date(2027, 1, 31), date(2027, 2, 28)),
    ],
)
def test_next_payday_is_strictly_after_today(payday: int, today: date, expected: date) -> None:
    assert next_payday(payday, today) == expected


def test_is_due_monthly_weekly_and_inactive() -> None:
    assert is_due(_monthly(31), date(2026, 11, 30))
    assert is_due(_weekly(0), date(2026, 11, 30))  # a Monday
    assert not is_due(_weekly(0), date(2026, 12, 1))
    assert not is_due(_monthly(30, active=False), date(2026, 11, 30))


def test_monthly_total_skips_weekly_and_inactive() -> None:
    expenses = [_monthly(1, 600), _monthly(2, 400), _monthly(3, 999, active=False), _weekly(5)]

    assert monthly_fixed_total(expenses) == 1000


def test_forecast_counts_payment_due_today_as_paid() -> None:
    profile = Profile("u", "U", balance=500, payday=5)
    today = date(2026, 12, 3)

    result = forecast_runway(profile, [_monthly(3, 1000)], [], today)

    assert result.enough
    assert result.shortfall_at_payday == 500
    assert result.days_to_payday == 2


def test_invalid_schedule_is_rejected() -> None:
    with pytest.raises(InvalidRecordError):
        RecurringExpense("x", "X", 1, Cycle.MONTHLY, "other", due_day=0)
    with pytest.raises(InvalidRecordError):
        RecurringExpense("x", "X", 1, Cycle.WEEKLY, "other", due_weekday=7)
    with pytest.raises(InvalidRecordError):
        RecurringExpense("x", "X", -1, Cycle.MONTHLY, "other", due_day=1)

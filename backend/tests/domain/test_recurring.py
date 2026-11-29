from dataclasses import replace
from datetime import date, timedelta

import pytest

from app.domain.models import Cycle, InvalidRecordError, RecurringExpense, Reminder, ReminderStatus
from app.domain.recurring import (
    MAX_DAYS_AHEAD,
    InvalidDueDateError,
    check_due_date,
    first_due,
    new_expense,
    reschedule,
    shown_dates,
)
from app.domain.schedule import is_due, monthly_fixed_total, overdue_payments, upcoming

TODAY = date(2026, 11, 25)
WIFI = RecurringExpense("wifi", "Wifi", 100, Cycle.MONTHLY, "bills", due_day=10)
WIFI_LATE = Reminder("wifi", date(2026, 11, 10), 100, ReminderStatus.PENDING)


def test_one_off_is_due_once_and_stays_out_of_the_monthly_total() -> None:
    e = new_expense("x", "Sinh nhật", 500, date(2026, 11, 28), monthly=False)

    assert [p.due_date for p in upcoming([e], TODAY, days=365)] == [date(2026, 11, 28)]
    assert monthly_fixed_total([e]) == 0


def test_past_one_off_is_overdue() -> None:
    e = new_expense("x", "Sinh nhật", 500, date(2026, 11, 20), monthly=False)

    assert [(p.name, p.due_date) for p in overdue_payments([], [e], TODAY)] == [
        ("Sinh nhật", date(2026, 11, 20))
    ]
    assert overdue_payments([], [replace(e, active=False)], TODAY) == []


def test_monthly_starts_on_its_first_date() -> None:
    e = new_expense("x", "Học phí", 500, date(2027, 1, 31), monthly=True)

    assert not is_due(e, date(2026, 12, 31))
    assert is_due(e, date(2027, 1, 31)) and is_due(e, date(2027, 2, 28))


def test_moving_an_overdue_bill_retires_the_old_date() -> None:
    moved = reschedule(WIFI, date(2026, 11, 27))

    assert overdue_payments([WIFI_LATE], [moved], TODAY) == []
    assert first_due(moved, TODAY) == date(2026, 11, 27)
    assert first_due(moved, date(2026, 11, 28)) == date(2026, 12, 27)


def test_weekly_moves_to_the_new_weekday() -> None:
    weekly = RecurringExpense("f", "Xăng", 1, Cycle.WEEKLY, "transport", due_weekday=0)

    moved = reschedule(weekly, date(2026, 12, 2))

    assert [p.due_date for p in upcoming([moved], TODAY, 14)] == [
        date(2026, 12, 2),
        date(2026, 12, 9),
    ]


def test_edited_name_and_amount_show_on_the_overdue_line() -> None:
    edited = replace(WIFI, name="Wifi mới", amount=120)

    [late] = overdue_payments([WIFI_LATE], [edited], TODAY)

    assert (late.name, late.amount) == ("Wifi mới", 120)


def test_shown_dates_include_overdue_and_the_clamped_next_one() -> None:
    last_day = RecurringExpense("r", "R", 1, Cycle.MONTHLY, "bills", due_day=31)

    assert shown_dates(WIFI, [WIFI_LATE], TODAY)[0] == date(2026, 11, 10)
    assert shown_dates(last_day, [WIFI_LATE], TODAY)[0] == date(2026, 11, 30)


@pytest.mark.parametrize("due", [TODAY - timedelta(days=1), TODAY + timedelta(MAX_DAYS_AHEAD + 1)])
def test_due_date_must_be_from_today_and_not_too_far(due: date) -> None:
    check_due_date(TODAY, TODAY)
    with pytest.raises(InvalidDueDateError):
        check_due_date(due, TODAY)


def test_one_off_needs_a_date() -> None:
    with pytest.raises(InvalidRecordError):
        RecurringExpense("x", "X", 1, Cycle.ONCE, "other")

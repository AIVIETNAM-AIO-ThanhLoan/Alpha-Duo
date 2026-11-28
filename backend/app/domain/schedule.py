import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.models import Cycle, RecurringExpense, Reminder, ReminderStatus

UPCOMING_DAYS = 7


@dataclass(frozen=True, slots=True)
class DuePayment:
    recur_id: str
    name: str
    due_date: date
    amount: int


def clamp_day(year: int, month: int, day: int) -> date:
    """Day 31 in a 30-day month (or 29-31 in February) falls on the last day."""
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def next_payday(payday: int, today: date) -> date:
    """First payday strictly after today."""
    candidate = clamp_day(today.year, today.month, payday)
    if candidate > today:
        return candidate
    year, month = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    return clamp_day(year, month, payday)


def is_due(expense: RecurringExpense, day: date) -> bool:
    if not expense.active:
        return False
    if expense.cycle is Cycle.WEEKLY:
        return day.weekday() == expense.due_weekday
    return expense.due_day is not None and day == clamp_day(day.year, day.month, expense.due_day)


def upcoming(
    expenses: Iterable[RecurringExpense], today: date, days: int = UPCOMING_DAYS
) -> list[DuePayment]:
    """Payments due from tomorrow through `days` days ahead, by date."""
    expense_list = list(expenses)
    result: list[DuePayment] = []
    for offset in range(1, days + 1):
        day = today + timedelta(days=offset)
        result.extend(
            DuePayment(e.recur_id, e.name, day, e.amount) for e in expense_list if is_due(e, day)
        )
    return result


def overdue(reminders: Iterable[Reminder], today: date) -> list[Reminder]:
    late = (r for r in reminders if r.status is ReminderStatus.PENDING and r.due_date < today)
    return sorted(late, key=lambda r: r.due_date)


def overdue_payments(
    reminders: Iterable[Reminder], expenses: Iterable[RecurringExpense], today: date
) -> list[DuePayment]:
    """Overdue reminders as payments, named after their recurring expense."""
    names = {e.recur_id: e.name for e in expenses}
    return [
        DuePayment(r.recur_id, names.get(r.recur_id, r.recur_id), r.due_date, r.amount)
        for r in overdue(reminders, today)
    ]


def monthly_fixed_total(expenses: Iterable[RecurringExpense]) -> int:
    """Active monthly expenses only; weekly ones are listed separately, never converted."""
    return sum(e.amount for e in expenses if e.active and e.cycle is Cycle.MONTHLY)

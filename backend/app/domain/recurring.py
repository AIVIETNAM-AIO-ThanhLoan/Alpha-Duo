"""Rules for recurring expenses the user creates or edits from the reminder card."""

from collections.abc import Iterable
from dataclasses import replace
from datetime import date, timedelta

from app.domain.models import Cycle, ExpenseKind, RecurringExpense, Reminder
from app.domain.schedule import is_due, overdue_payments

MAX_ACTIVE = 50
MAX_DAYS_AHEAD = 5 * 366
# Longest gap between two monthly occurrences, with room to spare.
_SEARCH_DAYS = 62


class InvalidDueDateError(ValueError):
    """The due date is before today or too far ahead."""


def check_due_date(due: date, today: date) -> None:
    if not today <= due <= today + timedelta(days=MAX_DAYS_AHEAD):
        raise InvalidDueDateError("due date out of range")


def new_expense(
    recur_id: str,
    name: str,
    amount: int,
    due: date,
    *,
    monthly: bool,
    kind: ExpenseKind = ExpenseKind.PAY,
) -> RecurringExpense:
    if monthly:
        return RecurringExpense(
            recur_id,
            name,
            amount,
            Cycle.MONTHLY,
            "other",
            due_day=due.day,
            starts_on=due,
            kind=kind,
        )
    return RecurringExpense(recur_id, name, amount, Cycle.ONCE, "other", due_date=due, kind=kind)


def first_due(expense: RecurringExpense, start: date) -> date | None:
    """First occurrence on or after `start` (a one-off's only date, even if already past)."""
    if expense.cycle is Cycle.ONCE:
        return expense.due_date
    start = max(start, expense.starts_on or start)
    days = (start + timedelta(days=n) for n in range(_SEARCH_DAYS))
    return next((d for d in days if is_due(expense, d)), None)


def shown_dates(
    expense: RecurringExpense, reminders: Iterable[Reminder], today: date
) -> list[date]:
    """Dates the card may be showing for this expense: overdue ones first, then the next."""
    mine = [r for r in reminders if r.recur_id == expense.recur_id]
    late = [p.due_date for p in overdue_payments(mine, [expense], today)]
    ahead = [first_due(expense, today), first_due(expense, today + timedelta(days=1))]
    return late + [d for d in ahead if d is not None and d not in late]


def reschedule(expense: RecurringExpense, due: date) -> RecurringExpense:
    """Move the expense to `due`; starts_on also retires occurrences before that date."""
    if expense.cycle is Cycle.ONCE:
        return replace(expense, due_date=due)
    if expense.cycle is Cycle.WEEKLY:
        return replace(expense, due_weekday=due.weekday(), starts_on=due)
    return replace(expense, due_day=due.day, starts_on=due)

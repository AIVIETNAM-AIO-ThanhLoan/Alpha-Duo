import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.models import (
    Cycle,
    ExpenseKind,
    RecurringExpense,
    Reminder,
    ReminderStatus,
    Transaction,
    TxType,
)

UPCOMING_DAYS = 7


@dataclass(frozen=True, slots=True)
class DuePayment:
    recur_id: str
    name: str
    due_date: date
    amount: int
    kind: ExpenseKind = ExpenseKind.PAY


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
    if not expense.active or (expense.starts_on and day < expense.starts_on):
        return False
    if expense.cycle is Cycle.ONCE:
        return day == expense.due_date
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
            DuePayment(e.recur_id, e.name, day, e.amount, e.kind)
            for e in expense_list
            if is_due(e, day)
        )
    return result


def due_today_unpaid(
    expenses: Iterable[RecurringExpense],
    reminders: Iterable[Reminder],
    transactions: Iterable[Transaction],
    today: date,
) -> list[DuePayment]:
    """Payments due today, without those paid today (a transaction) or marked done."""
    settled = {
        t.recur_id for t in transactions if t.type is TxType.EXPENSE and t.local_date == today
    } | {r.recur_id for r in reminders if r.status is ReminderStatus.DONE and r.due_date == today}
    return [
        DuePayment(e.recur_id, e.name, today, e.amount, e.kind)
        for e in expenses
        if is_due(e, today) and e.recur_id not in settled
    ]


def overdue(reminders: Iterable[Reminder], today: date) -> list[Reminder]:
    late = (r for r in reminders if r.status is ReminderStatus.PENDING and r.due_date < today)
    return sorted(late, key=lambda r: r.due_date)


def overdue_payments(
    reminders: Iterable[Reminder], expenses: Iterable[RecurringExpense], today: date
) -> list[DuePayment]:
    """Overdue reminders and past one-off expenses, with the expense's current name and amount.

    Reminders of a deleted expense, or from before its new start date, no longer count.
    """
    by_id = {e.recur_id: e for e in expenses}
    result: list[DuePayment] = []
    for r in overdue(reminders, today):
        e = by_id.get(r.recur_id)
        if e is None:
            result.append(DuePayment(r.recur_id, r.recur_id, r.due_date, r.amount))
        elif e.active and not (e.starts_on and r.due_date < e.starts_on):
            result.append(DuePayment(e.recur_id, e.name, r.due_date, e.amount, e.kind))
    result.extend(
        DuePayment(e.recur_id, e.name, e.due_date, e.amount, e.kind)
        for e in by_id.values()
        if e.active and e.cycle is Cycle.ONCE and e.due_date and e.due_date < today
    )
    return sorted(result, key=lambda p: p.due_date)


def monthly_fixed_total(expenses: Iterable[RecurringExpense]) -> int:
    """Active monthly expenses only; weekly ones are listed separately, never converted."""
    return sum(e.amount for e in payable(expenses) if e.active and e.cycle is Cycle.MONTHLY)


def payable(expenses: Iterable[RecurringExpense]) -> list[RecurringExpense]:
    """Only money the user pays out; what friends owe (COLLECT) never lowers a forecast."""
    return [e for e in expenses if e.kind is ExpenseKind.PAY]

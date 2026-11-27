"""Runway forecast. Reference formula: scripts/seed/forecast.py (formulaVersion 1).

Overdue reminders are not subtracted: the reference formula leaves them out.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.models import Profile, RecurringExpense, Transaction, TxType
from app.domain.schedule import is_due, next_payday

VARIABLE_WINDOW_DAYS = 28


@dataclass(frozen=True, slots=True)
class RunwayForecast:
    balance: int
    daily_variable: int
    next_payday: date
    days_to_payday: int
    run_out_date: date | None
    days_before_payday: int | None
    shortfall_at_payday: int
    spent_this_month: int

    @property
    def enough(self) -> bool:
        return self.run_out_date is None


def daily_variable(transactions: Iterable[Transaction], today: date) -> int:
    """Average daily non-recurring spend over the 28 days before today, rounded down."""
    start = today - timedelta(days=VARIABLE_WINDOW_DAYS)
    total = sum(
        t.amount
        for t in transactions
        if t.type is TxType.EXPENSE and t.recur_id is None and start <= t.local_date < today
    )
    return total // VARIABLE_WINDOW_DAYS


def spent_this_month(transactions: Iterable[Transaction], today: date) -> int:
    """All expenses, recurring included, from the 1st of this month through today."""
    return sum(
        t.amount
        for t in transactions
        if t.type is TxType.EXPENSE
        and t.local_date <= today
        and (t.local_date.year, t.local_date.month) == (today.year, today.month)
    )


def forecast_runway(
    profile: Profile,
    expenses: Sequence[RecurringExpense],
    transactions: Sequence[Transaction],
    today: date,
) -> RunwayForecast:
    """Simulate each day from tomorrow through payday, before the salary arrives.

    Expenses due today count as already paid.
    """
    variable = daily_variable(transactions, today)
    payday = next_payday(profile.payday, today)
    balance = profile.balance
    run_out: date | None = None
    day = today
    while day < payday:
        day += timedelta(days=1)
        balance -= variable + sum(e.amount for e in expenses if is_due(e, day))
        if balance < 0 and run_out is None:
            run_out = day
    return RunwayForecast(
        balance=profile.balance,
        daily_variable=variable,
        next_payday=payday,
        days_to_payday=(payday - today).days,
        run_out_date=run_out,
        days_before_payday=(payday - run_out).days if run_out else None,
        shortfall_at_payday=balance,
        spent_this_month=spent_this_month(transactions, today),
    )

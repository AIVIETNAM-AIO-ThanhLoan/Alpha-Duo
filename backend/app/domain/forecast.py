"""Runway forecast. Reference formula: scripts/seed/forecast.py (formulaVersion 1).

Overdue reminders are not subtracted: the reference formula leaves them out.
"""

from collections.abc import Iterable, Iterator, Sequence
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
    # Days from today to run_out_date; 0 when the money lasts until payday.
    days_until_broke: int
    # Days between run_out_date and payday (how long the user is without money).
    days_before_payday: int | None
    shortfall_at_payday: int
    spent_this_month: int

    @property
    def enough(self) -> bool:
        return self.run_out_date is None


@dataclass(frozen=True, slots=True)
class CategoryTotal:
    category: str
    amount: int


def forecast_window_start(today: date) -> date:
    """Earliest transaction date a forecast needs: the 28-day average and the 1st of the month."""
    return min(today - timedelta(days=VARIABLE_WINDOW_DAYS), today.replace(day=1))


def variable_spending(transactions: Iterable[Transaction], today: date) -> Iterator[Transaction]:
    """Non-recurring expenses in the 28 days before today (income excluded)."""
    start = today - timedelta(days=VARIABLE_WINDOW_DAYS)
    return (
        t
        for t in transactions
        if t.type is TxType.EXPENSE and t.recur_id is None and start <= t.local_date < today
    )


def daily_variable(transactions: Iterable[Transaction], today: date) -> int:
    """Average daily non-recurring spend over the 28 days before today, rounded down."""
    return sum(t.amount for t in variable_spending(transactions, today)) // VARIABLE_WINDOW_DAYS


def top_variable_category(
    transactions: Iterable[Transaction], today: date, priority: Sequence[str]
) -> CategoryTotal | None:
    """Category with the most variable spending; ties go to the earlier one in `priority`.

    Codes missing from `priority` rank after all listed ones. None when nothing was spent.
    """
    totals: dict[str, int] = {}
    for t in variable_spending(transactions, today):
        totals[t.category] = totals.get(t.category, 0) + t.amount
    rank = {code: i for i, code in enumerate(priority)}
    best = min(
        totals.items(),
        key=lambda kv: (-kv[1], rank.get(kv[0], len(rank)), kv[0]),
        default=None,
    )
    return CategoryTotal(*best) if best and best[1] > 0 else None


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
        days_until_broke=(run_out - today).days if run_out else 0,
        days_before_payday=(payday - run_out).days if run_out else None,
        shortfall_at_payday=balance,
        spent_this_month=spent_this_month(transactions, today),
    )

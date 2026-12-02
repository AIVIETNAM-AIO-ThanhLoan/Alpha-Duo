"""Runway forecast. Reference formula: scripts/seed/forecast.py (formulaVersion 1).

Overdue reminders are not subtracted: the reference formula leaves them out.
"""

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from app.domain.models import Profile, RecurringExpense, Transaction, TxType
from app.domain.schedule import is_due, next_payday, payable

VARIABLE_WINDOW_DAYS = 28
# Upper bound for a what-if daily spend: 50 million dong a day is far above any real user.
MAX_DAILY_SPEND = 50_000_000


@dataclass(frozen=True, slots=True)
class DayBalance:
    day: date
    # End-of-day balance in dong; negative once the money has run out.
    balance: int
    due: tuple[RecurringExpense, ...]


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
    # Today (current balance, nothing due) then each day through payday, before the salary.
    days: tuple[DayBalance, ...] = ()
    # Real average non-recurring spend per day over the last 28 days. Differs from
    # daily_variable only when the forecast was run with a what-if daily spend.
    average_daily_variable: int = 0
    # True when daily_variable is the user's what-if amount, not the real average.
    what_if: bool = False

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


def daily_balances(
    balance: int,
    variable: int,
    expenses: Sequence[RecurringExpense],
    today: date,
    payday: date,
) -> tuple[DayBalance, ...]:
    """Today, then each day from tomorrow through payday minus the daily variable spend and
    the expenses due that day. Expenses due today count as already paid."""
    days = [DayBalance(today, balance, ())]
    day = today
    while day < payday:
        day += timedelta(days=1)
        due = tuple(e for e in expenses if is_due(e, day))
        balance -= variable + sum(e.amount for e in due)
        days.append(DayBalance(day, balance, due))
    return tuple(days)


def forecast_runway(
    profile: Profile,
    expenses: Sequence[RecurringExpense],
    transactions: Sequence[Transaction],
    today: date,
    daily_spend: int | None = None,
) -> RunwayForecast:
    """Simulate each day from tomorrow through payday, before the salary arrives.

    Expenses due today count as already paid. Money others owe the user (COLLECT
    reminders) is left out: it may never arrive. `daily_spend` replaces the 28-day average of
    non-recurring spending for a what-if ("if I spend 100k a day"); None uses the average.
    """
    if daily_spend is not None and daily_spend < 0:
        raise ValueError("daily_spend must not be negative")
    average = daily_variable(transactions, today)
    variable = average if daily_spend is None else daily_spend
    payday = next_payday(profile.payday, today)
    days = daily_balances(profile.balance, variable, payable(expenses), today, payday)
    run_out = next((d.day for d in days[1:] if d.balance < 0), None)
    return RunwayForecast(
        balance=profile.balance,
        daily_variable=variable,
        next_payday=payday,
        days_to_payday=(payday - today).days,
        run_out_date=run_out,
        days_until_broke=(run_out - today).days if run_out else 0,
        days_before_payday=(payday - run_out).days if run_out else None,
        shortfall_at_payday=days[-1].balance,
        spent_this_month=spent_this_month(transactions, today),
        days=days,
        average_daily_variable=average,
        what_if=daily_spend is not None,
    )


@dataclass(frozen=True, slots=True)
class SpendingAllowance:
    # Fixed expenses due from tomorrow through payday (dong).
    fixed_before_payday: int
    # Most the user can spend per day, rounded down, and still not run out before the
    # salary arrives; 0 when even spending nothing is not enough.
    safe_daily_spend: int
    # How much is missing at payday when spending nothing at all; 0 when there is enough.
    short_even_if_no_spending: int


def spending_allowance(forecast: RunwayForecast) -> SpendingAllowance:
    """Daily budget until payday: (balance - fixed expenses before payday) / days to payday."""
    fixed = sum(e.amount for d in forecast.days[1:] for e in d.due)
    available = forecast.balance - fixed
    days = max(forecast.days_to_payday, 1)
    return SpendingAllowance(
        fixed_before_payday=fixed,
        safe_daily_spend=available // days if available > 0 else 0,
        short_even_if_no_spending=-available if available < 0 else 0,
    )


@dataclass(frozen=True, slots=True)
class TodayAllowance:
    # Non-recurring expenses dated today (dong). Fixed payments are not counted: they are
    # already outside the daily allowance.
    spent_today: int
    # safe_daily_spend - spent_today, never below 0.
    left_today: int
    # How much today's spending went over safe_daily_spend; 0 when within it.
    overspent_today: int


def spent_today(transactions: Iterable[Transaction], today: date) -> int:
    """Non-recurring expenses dated today, the same kind of spending as the daily allowance."""
    return sum(
        t.amount
        for t in transactions
        if t.type is TxType.EXPENSE and t.recur_id is None and t.local_date == today
    )


def today_allowance(safe_daily_spend: int, spent: int) -> TodayAllowance:
    """What is left to spend today, or how much today's spending went over the allowance."""
    return TodayAllowance(
        spent_today=spent,
        left_today=max(safe_daily_spend - spent, 0),
        overspent_today=max(spent - safe_daily_spend, 0),
    )

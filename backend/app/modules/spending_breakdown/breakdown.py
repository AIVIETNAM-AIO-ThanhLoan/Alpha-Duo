"""Spending by category this month, against the same days of last month.

Pure functions. All expenses count, fixed ones included, so the total matches runway's
spentThisMonth. Comparing the same days (1st to today's day) keeps a half-finished month
from looking cheaper than a whole one.
"""

import calendar
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from app.domain.models import Transaction, TxType


@dataclass(frozen=True, slots=True)
class Period:
    start: date
    end: date


@dataclass(frozen=True, slots=True)
class CategoryChange:
    category: str
    amount: int
    previous_amount: int

    @property
    def change(self) -> int:
        return self.amount - self.previous_amount

    @property
    def change_percent(self) -> int | None:
        """Rounded half up; None when nothing was spent in the category last month."""
        if self.previous_amount == 0:
            return None
        return _percent(self.change, self.previous_amount)


@dataclass(frozen=True, slots=True)
class Breakdown:
    current: Period
    previous: Period
    total: int
    previous_total: int
    # Biggest amount first; ties follow the category priority order.
    categories: tuple[CategoryChange, ...]
    # Largest increase in dong among categories also spent on last month; None if none grew.
    biggest_increase: CategoryChange | None
    # Spent this month, nothing in the same days of last month.
    new_categories: tuple[CategoryChange, ...]

    @property
    def total_change_percent(self) -> int | None:
        if self.previous_total == 0:
            return None
        return _percent(self.total - self.previous_total, self.previous_total)


def _percent(part: int, whole: int) -> int:
    sign = -1 if part < 0 else 1
    return sign * ((abs(part) * 200 + whole) // (2 * whole))


def comparison_periods(today: date) -> tuple[Period, Period]:
    """This month from the 1st through today, and the same days of last month.

    When last month is shorter (31/03 against February) it ends on its last day.
    """
    prev_month_end = today.replace(day=1).toordinal() - 1
    prev_end = date.fromordinal(prev_month_end)
    last_day = calendar.monthrange(prev_end.year, prev_end.month)[1]
    previous = Period(prev_end.replace(day=1), prev_end.replace(day=min(today.day, last_day)))
    return Period(today.replace(day=1), today), previous


def _totals(transactions: Iterable[Transaction], period: Period) -> dict[str, int]:
    totals: dict[str, int] = {}
    for t in transactions:
        if t.type is TxType.EXPENSE and period.start <= t.local_date <= period.end:
            totals[t.category] = totals.get(t.category, 0) + t.amount
    return totals


def spending_breakdown(
    transactions: Sequence[Transaction], today: date, priority: Sequence[str]
) -> Breakdown:
    current, previous = comparison_periods(today)
    now, before = _totals(transactions, current), _totals(transactions, previous)
    rank = {code: i for i, code in enumerate(priority)}

    def order(c: CategoryChange) -> tuple[int, int, str]:
        return (-c.amount, rank.get(c.category, len(rank)), c.category)

    changes = sorted(
        (CategoryChange(code, now.get(code, 0), before.get(code, 0)) for code in now | before),
        key=order,
    )
    grown = [c for c in changes if c.previous_amount > 0 and c.change > 0]
    return Breakdown(
        current=current,
        previous=previous,
        total=sum(now.values()),
        previous_total=sum(before.values()),
        categories=tuple(c for c in changes if c.amount > 0 or c.previous_amount > 0),
        biggest_increase=min(grown, key=lambda c: (-c.change, *order(c)[1:]), default=None),
        new_categories=tuple(c for c in changes if c.previous_amount == 0 and c.amount > 0),
    )

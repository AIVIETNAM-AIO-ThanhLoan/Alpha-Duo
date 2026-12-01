"""How much less to spend each day to put a sum aside by a date. Pure functions.

The saving comes out of non-fixed spending (runway's 28-day daily average): fixed bills are
never cut. Feasibility is how big a share of that daily spending has to go.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

# A cut up to this share of daily spending is realistic; up to HARD_PERCENT is hard.
COMFORT_PERCENT = 25
HARD_PERCENT = 50
ROUND_TO = 1_000


class GoalStatus(StrEnum):
    FEASIBLE = "feasible"
    HARD = "hard"
    UNREALISTIC = "unrealistic"
    INVALID_AMOUNT = "invalid_amount"
    DEADLINE_PASSED = "deadline_passed"
    NO_SPENDING_DATA = "no_spending_data"


@dataclass(frozen=True, slots=True)
class SavingsPlan:
    status: GoalStatus
    amount: int
    deadline: date
    days_left: int
    daily_variable: int
    # Less to spend each day, rounded up to 1.000đ; 0 when no plan could be made.
    daily_cut: int = 0
    # daily_cut as a share of daily_variable, rounded half up.
    cut_percent: int = 0
    # daily_variable - daily_cut, never below 0.
    max_daily_spend: int = 0
    # COMFORT_PERCENT of daily_variable, rounded down to 1.000đ. With that cut: the deadline
    # that would work, and what fits by the original deadline.
    comfort_cut: int = 0
    suggested_deadline: date | None = None
    achievable_amount: int | None = None


def _round_up(amount: int) -> int:
    return -(-amount // ROUND_TO) * ROUND_TO


def _status(cut_percent: int, lasts_until_payday: bool) -> GoalStatus:
    # Money that will not last until payday cannot be put aside comfortably.
    if cut_percent <= COMFORT_PERCENT and lasts_until_payday:
        return GoalStatus.FEASIBLE
    if cut_percent <= HARD_PERCENT:
        return GoalStatus.HARD
    return GoalStatus.UNREALISTIC


def plan_savings(
    amount: int, deadline: date, today: date, daily_variable: int, lasts_until_payday: bool
) -> SavingsPlan:
    days = (deadline - today).days
    base = SavingsPlan(GoalStatus.FEASIBLE, amount, deadline, max(days, 0), daily_variable)
    if amount <= 0:
        return _with(base, status=GoalStatus.INVALID_AMOUNT)
    if days <= 0:
        return _with(base, status=GoalStatus.DEADLINE_PASSED)
    if daily_variable <= 0:
        return _with(base, status=GoalStatus.NO_SPENDING_DATA)
    cut = _round_up(-(-amount // days))
    percent = (cut * 200 + daily_variable) // (2 * daily_variable)
    status = _status(percent, lasts_until_payday)
    comfort = daily_variable * COMFORT_PERCENT // 100 // ROUND_TO * ROUND_TO
    suggest = percent > COMFORT_PERCENT and comfort > 0
    return SavingsPlan(
        status=status,
        amount=amount,
        deadline=deadline,
        days_left=days,
        daily_variable=daily_variable,
        daily_cut=cut,
        cut_percent=percent,
        max_daily_spend=max(daily_variable - cut, 0),
        comfort_cut=comfort,
        suggested_deadline=today + timedelta(days=-(-amount // comfort)) if suggest else None,
        achievable_amount=comfort * days if suggest else None,
    )


def _with(plan: SavingsPlan, status: GoalStatus) -> SavingsPlan:
    return SavingsPlan(status, plan.amount, plan.deadline, plan.days_left, plan.daily_variable)

"""Numbers for the summary card. Same inputs and formula as the runway tool, so the card
and the assistant's answer always agree."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from app.application.chat import Clock, business_now
from app.application.ports import FinanceReader
from app.domain.forecast import (
    DayBalance,
    SpendingAllowance,
    TodayAllowance,
    forecast_runway,
    forecast_window_start,
    spending_allowance,
    spent_today,
    today_allowance,
)


@dataclass(frozen=True, slots=True)
class AccountSummary:
    user_id: str
    display_name: str
    balance: int
    spent_this_month: int
    payday: int
    next_payday: date
    days_to_payday: int
    # Same simulation as the runway tool, so the chart matches the assistant's answer.
    broke_date: date | None
    shortfall_at_payday: int
    days: tuple[DayBalance, ...]
    allowance: SpendingAllowance
    today: TodayAllowance
    as_of: datetime


class SummaryService:
    def __init__(self, finance_for: Callable[[str], FinanceReader], clock: Clock) -> None:
        self._finance_for = finance_for
        self._clock = clock

    async def summary(self, user_id: str) -> AccountSummary:
        """Raises ProfileNotFoundError for an unknown user."""
        finance = self._finance_for(user_id)
        today = self._clock.today()
        profile, expenses, transactions = await asyncio.gather(
            finance.get_profile(),
            finance.list_recurring(),
            finance.list_transactions(forecast_window_start(today), today),
        )
        f = forecast_runway(profile, expenses, transactions, today)
        allowance = spending_allowance(f)
        return AccountSummary(
            user_id=user_id,
            display_name=profile.display_name,
            balance=f.balance,
            spent_this_month=f.spent_this_month,
            payday=profile.payday,
            next_payday=f.next_payday,
            days_to_payday=f.days_to_payday,
            broke_date=f.run_out_date,
            shortfall_at_payday=f.shortfall_at_payday,
            days=f.days,
            allowance=allowance,
            today=today_allowance(allowance.safe_daily_spend, spent_today(transactions, today)),
            as_of=business_now(self._clock).replace(microsecond=0),
        )

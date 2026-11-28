"""Read-only reminder card shown when the app opens (decided 2026-11-28).

Upcoming comes from the RECUR schedule (next 7 days from tomorrow), overdue from pending
REMIND records: the same domain functions as the recurring_expenses tool.
"""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.application.chat import Clock, business_now
from app.application.ports import FinanceReader
from app.domain.schedule import DuePayment, overdue_payments, upcoming


@dataclass(frozen=True, slots=True)
class ReminderCard:
    user_id: str
    as_of: datetime
    overdue: list[DuePayment]
    upcoming: list[DuePayment]

    @property
    def upcoming_total(self) -> int:
        return sum(p.amount for p in self.upcoming)


class ReminderService:
    def __init__(self, finance_for: Callable[[str], FinanceReader], clock: Clock) -> None:
        self._finance_for = finance_for
        self._clock = clock

    async def card(self, user_id: str) -> ReminderCard:
        """Raises ProfileNotFoundError for an unknown user."""
        finance = self._finance_for(user_id)
        today = self._clock.today()
        _, expenses, reminders = await asyncio.gather(
            finance.get_profile(), finance.list_recurring(), finance.list_reminders()
        )
        active = [e for e in expenses if e.active]
        return ReminderCard(
            user_id=user_id,
            as_of=business_now(self._clock).replace(microsecond=0),
            overdue=overdue_payments(reminders, expenses, today),
            upcoming=upcoming(active, today),
        )

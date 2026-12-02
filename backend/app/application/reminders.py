"""Read-only reminder card shown when the app opens (decided 2026-11-28).

Upcoming comes from the RECUR schedule: what is due today and not paid yet, then the next
7 days. Overdue is strictly before today, so nothing is listed twice. Apart from today's
payments, the lists come from the same domain functions as the recurring_expenses tool.
"""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.application.chat import Clock, business_now
from app.application.ports import FinanceReader
from app.domain.models import ExpenseKind
from app.domain.schedule import DuePayment, due_today_unpaid, overdue_payments, upcoming


@dataclass(frozen=True, slots=True)
class ReminderCard:
    user_id: str
    as_of: datetime
    overdue: list[DuePayment]
    upcoming: list[DuePayment]

    @property
    def upcoming_total(self) -> int:
        # Only what the user pays out; money to collect from friends is not a cost.
        return sum(p.amount for p in self.upcoming if p.kind is ExpenseKind.PAY)


class ReminderService:
    def __init__(self, finance_for: Callable[[str], FinanceReader], clock: Clock) -> None:
        self._finance_for = finance_for
        self._clock = clock

    async def card(self, user_id: str) -> ReminderCard:
        """Raises ProfileNotFoundError for an unknown user."""
        finance = self._finance_for(user_id)
        today = self._clock.today()
        _, expenses, reminders, paid_today = await asyncio.gather(
            finance.get_profile(),
            finance.list_recurring(),
            finance.list_reminders(),
            finance.list_transactions(today, today),
        )
        active = [e for e in expenses if e.active]
        return ReminderCard(
            user_id=user_id,
            as_of=business_now(self._clock).replace(microsecond=0),
            overdue=overdue_payments(reminders, expenses, today),
            upcoming=due_today_unpaid(active, reminders, paid_today, today)
            + upcoming(active, today),
        )

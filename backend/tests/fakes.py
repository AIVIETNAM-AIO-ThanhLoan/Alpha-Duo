from datetime import date

from app.application.tools import ToolContext
from app.domain.models import Profile, RecurringExpense, Reminder, Transaction
from tests.seed_data import SeedUser, seed_today, seed_user


class InMemoryFinance:
    """FinanceReader backed by one sample user."""

    def __init__(self, user: SeedUser) -> None:
        self._user = user

    async def get_profile(self) -> Profile:
        return self._user.profile

    async def list_recurring(self) -> list[RecurringExpense]:
        return list(self._user.expenses)

    async def list_reminders(self) -> list[Reminder]:
        return list(self._user.reminders)

    async def list_transactions(self, start: date, end: date) -> list[Transaction]:
        return [t for t in self._user.transactions if start <= t.local_date <= end]


def seed_context(user_id: str) -> ToolContext:
    return ToolContext(user_id, seed_today(), InMemoryFinance(seed_user(user_id)))

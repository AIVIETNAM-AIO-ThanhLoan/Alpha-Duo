from datetime import date
from typing import Protocol

from app.domain.models import Profile, RecurringExpense, Reminder, Transaction


class ProfileNotFoundError(LookupError):
    """No PROFILE record for this user id (the API answers 404 USER_NOT_FOUND)."""


class FinanceReader(Protocol):
    """Read-only finance data, already scoped to the current user.

    Tools never receive a user id, so they cannot read another user's records.
    """

    async def get_profile(self) -> Profile:
        """Raises ProfileNotFoundError when the user does not exist."""
        ...

    async def list_recurring(self) -> list[RecurringExpense]: ...

    async def list_reminders(self) -> list[Reminder]: ...

    async def list_transactions(self, start: date, end: date) -> list[Transaction]:
        """Transactions whose local date is within [start, end]."""
        ...

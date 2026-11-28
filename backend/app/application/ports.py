from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, Protocol

from app.domain.models import Profile, RecurringExpense, Reminder, Transaction


class ProfileNotFoundError(LookupError):
    """No PROFILE record for this user id (the API answers 404 USER_NOT_FOUND)."""


class ConversationNotFoundError(LookupError):
    """The conversation id does not exist for this user (404 CONVERSATION_NOT_FOUND)."""


@dataclass(frozen=True, slots=True)
class StoredMessage:
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class ConversationStore(Protocol):
    """Chat history, already scoped to the current user. Message text is data only."""

    async def exists(self, conversation_id: str) -> bool: ...

    async def create(self, conversation_id: str, title: str, created_at: datetime) -> None: ...

    async def recent(self, conversation_id: str, limit: int) -> list[StoredMessage]:
        """The last `limit` messages, oldest first."""
        ...

    async def append(self, conversation_id: str, message: StoredMessage) -> None:
        """Never overwrites: two messages with the same timestamp is an error."""
        ...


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

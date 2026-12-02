from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, Protocol

from app.domain.challenge import Challenge, ChallengeDay, ChallengeStatus, DayResult
from app.domain.models import Profile, RecurringExpense, Reminder, Transaction


class ProfileNotFoundError(LookupError):
    """No PROFILE record for this user id (the API answers 404 USER_NOT_FOUND)."""


class ConversationNotFoundError(LookupError):
    """The conversation id does not exist for this user (404 CONVERSATION_NOT_FOUND)."""


class ReminderNotFoundError(LookupError):
    """This user has no active reminder with that id (404 REMINDER_NOT_FOUND)."""


class NoRescueLeftError(Exception):
    """The challenge has no rescue left (409 NO_RESCUE_LEFT)."""


@dataclass(frozen=True, slots=True)
class ChallengeRecord:
    challenge: Challenge
    days: tuple[ChallengeDay, ...]


@dataclass(frozen=True, slots=True)
class StoredMessage:
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    """What is known about one requestId: still running, done (with its result) or failed."""

    status: Literal["pending", "done", "failed"]
    reply: str | None = None
    conversation_id: str | None = None
    result: str | None = None  # serialized result of a write that is not a chat turn


class RequestLedger(Protocol):
    """Idempotency records (REQ#<requestId>), scoped to the current user."""

    async def begin(
        self, request_id: str, now: datetime, expires_at: datetime
    ) -> LedgerEntry | None:
        """Claim the id. None means "yours, go ahead"; otherwise the live entry someone else holds.

        A failed or expired entry can be claimed again.
        """
        ...

    async def finish(self, request_id: str, reply: str, conversation_id: str) -> None: ...

    async def finish_with(self, request_id: str, result: str) -> None: ...

    async def fail(self, request_id: str) -> None: ...


class RecurringWriter(Protocol):
    """Writes to one user's RECUR records. For the API only, never handed to a tool.

    update and deactivate raise ReminderNotFoundError when there is no active record.
    """

    async def create(self, expense: RecurringExpense) -> None:
        """Never overwrites an existing record."""
        ...

    async def update(self, before: RecurringExpense, after: RecurringExpense) -> None:
        """Writes only what changed, so concurrent edits of other fields survive."""
        ...

    async def deactivate(
        self, recur_id: str, request_id: str, expires_at: datetime | None
    ) -> None: ...


class ChallengeWriter(Protocol):
    """Writes to one user's CHALLENGE records. For the API only, never handed to a tool.

    Every write can be repeated safely with the same arguments.
    """

    async def create(self, challenge: Challenge) -> None: ...

    async def record_day(
        self, challenge_id: str, day: date, result: DayResult, request_id: str, now: datetime
    ) -> None:
        """The first record of a day stays; later ones are ignored."""
        ...

    async def use_rescue(self, challenge_id: str, day: date) -> None:
        """Spend the rescue on `day` (at most once per day). NoRescueLeftError when none."""
        ...

    async def set_status(self, challenge_id: str, status: ChallengeStatus) -> None:
        """Only an active challenge changes status."""
        ...


@dataclass(frozen=True, slots=True)
class SessionRecord:
    user_id: str
    expires_at: datetime


class SessionStore(Protocol):
    """Session records, keyed by a hash of the token (the token itself is never stored)."""

    async def create(
        self, token_hash: str, user_id: str, created_at: datetime, expires_at: datetime
    ) -> None: ...

    async def find(self, token_hash: str) -> SessionRecord | None: ...


class RateCounter(Protocol):
    """Per-user hit counters (RATE#<window>), each with its own expiry."""

    async def hit(self, window: str, limit: int, expires_at: datetime) -> bool:
        """Count one hit; False (and nothing counted) when the window is already full."""
        ...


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

    async def latest_challenge(self) -> ChallengeRecord | None:
        """The most recently created challenge that was not stopped, with its days."""
        ...

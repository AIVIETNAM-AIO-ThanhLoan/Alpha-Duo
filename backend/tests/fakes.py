from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime

from app.application.llm import LlmReply, ToolSpec, Turn
from app.application.ports import ChallengeRecord, StoredMessage
from app.application.tools import ToolContext
from app.domain.models import Profile, RecurringExpense, Reminder, Transaction
from tests.seed_data import SeedUser, seed_today, seed_user


class InMemoryFinance:
    """FinanceReader backed by one sample user."""

    def __init__(self, user: SeedUser, challenge: ChallengeRecord | None = None) -> None:
        self._user = user
        self.challenge = challenge

    async def get_profile(self) -> Profile:
        return self._user.profile

    async def list_recurring(self) -> list[RecurringExpense]:
        return list(self._user.expenses)

    async def list_reminders(self) -> list[Reminder]:
        return list(self._user.reminders)

    async def list_transactions(self, start: date, end: date) -> list[Transaction]:
        return [t for t in self._user.transactions if start <= t.local_date <= end]

    async def latest_challenge(self) -> ChallengeRecord | None:
        return self.challenge


def seed_context(user_id: str) -> ToolContext:
    return ToolContext(user_id, seed_today(), InMemoryFinance(seed_user(user_id)))


@dataclass
class ScriptedModel:
    """Fake LanguageModel: returns the scripted replies in order (repeating the last one)."""

    replies: list[LlmReply]
    calls: list[tuple[tuple[str, ...], list[Turn], list[str]]] = field(default_factory=list)

    async def converse(
        self, system: Sequence[str], turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> LlmReply:
        self.calls.append((tuple(system), list(turns), [t.name for t in tools]))
        return self.replies[min(len(self.calls), len(self.replies)) - 1]


@dataclass
class InMemoryConversations:
    titles: dict[str, str] = field(default_factory=dict)
    messages: dict[str, list[StoredMessage]] = field(default_factory=dict)

    async def exists(self, conversation_id: str) -> bool:
        return conversation_id in self.titles

    async def create(self, conversation_id: str, title: str, created_at: datetime) -> None:
        self.titles[conversation_id] = title
        self.messages[conversation_id] = []

    async def recent(self, conversation_id: str, limit: int) -> list[StoredMessage]:
        return self.messages[conversation_id][-limit:]

    async def append(self, conversation_id: str, message: StoredMessage) -> None:
        self.messages[conversation_id].append(message)


@dataclass
class InMemoryCounter:
    hits: dict[str, int] = field(default_factory=dict)

    async def hit(self, window: str, limit: int, expires_at: datetime) -> bool:
        if self.hits.get(window, 0) >= limit:
            return False
        self.hits[window] = self.hits.get(window, 0) + 1
        return True


@dataclass(frozen=True)
class FixedClock:
    moment: datetime

    def now(self) -> datetime:
        return self.moment

    def today(self) -> date:
        return seed_today()


def without_id(payment: dict[str, object]) -> dict[str, object]:
    """A reminder as the AI sees it: the app's API has recurId, tool output never does."""
    return {k: v for k, v in payment.items() if k != "recurId"}

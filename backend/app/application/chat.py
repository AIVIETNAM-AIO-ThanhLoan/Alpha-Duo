"""One chat turn: load context, run the orchestrator under one deadline, then save."""

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Protocol

from app.application.llm import Text, Turn
from app.application.orchestrator import Orchestrator
from app.application.ports import (
    ConversationNotFoundError,
    ConversationStore,
    FinanceReader,
    StoredMessage,
)
from app.application.prompt import PromptTemplate, render_system_prompt
from app.application.reply_filter import tidy_reply
from app.application.tools import ReminderSuggestion, ToolContext

HISTORY_LIMIT = 20
TITLE_CHARS = 40
# API contract: answer within ~25 s. Covers reads, every model round and retries;
# the rest is left for saving messages and Lambda overhead.
REQUEST_BUDGET_SECONDS = 22.0


class ChatTimeoutError(Exception):
    """The turn did not finish within the request budget; nothing was saved."""


class Clock(Protocol):
    """Two notions of "now", on purpose.

    - today(): the business date. Every number shown to the user (forecasts, reminders,
      asOf) uses it, so DEMO_TODAY can pin it for a demo.
    - now(): the real instant. Only for storage order, rate-limit windows and TTLs, which
      must keep moving even when the business date is pinned.
    """

    def now(self) -> datetime:
        """Timezone-aware current time in Vietnam (never pinned)."""
        ...

    def today(self) -> date:
        """Business date in Vietnam; DEMO_TODAY when set."""
        ...


def business_now(clock: Clock) -> datetime:
    """Real time of day on the business date; equals clock.now() when no date is pinned."""
    now = clock.now()
    return datetime.combine(clock.today(), now.timetz())


@dataclass(frozen=True, slots=True)
class UserScope:
    finance: FinanceReader
    conversations: ConversationStore


@dataclass(frozen=True, slots=True)
class ChatReply:
    reply: str
    conversation_id: str
    # Not stored with the request: a replayed duplicate answers without the card.
    suggestion: ReminderSuggestion | None = None


def history_turns(messages: Sequence[StoredMessage]) -> list[Turn]:
    """Model history must start with the user and alternate roles."""
    turns: list[Turn] = []
    for m in messages:
        if not turns and m.role == "assistant":
            continue
        if turns and turns[-1].role == m.role:
            previous = turns.pop().blocks
            turns.append(Turn(m.role, (*previous, Text(m.content))))
        else:
            turns.append(Turn(m.role, (Text(m.content),)))
    return turns


class ChatService:
    def __init__(
        self,
        orchestrator: Orchestrator,
        template: PromptTemplate,
        scope_for: Callable[[str], UserScope],
        clock: Clock,
        new_conversation_id: Callable[[], str],
        budget_seconds: float = REQUEST_BUDGET_SECONDS,
    ) -> None:
        self._orchestrator = orchestrator
        self._template = template
        self._scope_for = scope_for
        self._clock = clock
        self._new_id = new_conversation_id
        self._budget = budget_seconds

    async def _answer(
        self,
        user_id: str,
        scope: UserScope,
        conversation_id: str | None,
        message: str,
        serious: bool,
    ) -> tuple[str, ReminderSuggestion | None]:
        profile = await scope.finance.get_profile()
        history: list[StoredMessage] = []
        if conversation_id is not None:
            if not await scope.conversations.exists(conversation_id):
                raise ConversationNotFoundError(conversation_id)
            history = await scope.conversations.recent(conversation_id, HISTORY_LIMIT)
        system = render_system_prompt(self._template, profile, serious)
        ctx = ToolContext(user_id, self._clock.today(), scope.finance)
        answer = await self._orchestrator.answer(
            ctx, system.blocks, history_turns(history), message
        )
        return tidy_reply(answer.text, serious, message), answer.suggestion

    async def reply(
        self, user_id: str, conversation_id: str | None, message: str, serious: bool
    ) -> ChatReply:
        scope = self._scope_for(user_id)
        asked_at = self._clock.now()
        try:
            async with asyncio.timeout(self._budget):
                text, suggestion = await self._answer(
                    user_id, scope, conversation_id, message, serious
                )
        except TimeoutError as exc:
            raise ChatTimeoutError(f"no answer within {self._budget}s") from exc

        if conversation_id is None:
            conversation_id = self._new_id()
            await scope.conversations.create(conversation_id, message[:TITLE_CHARS], asked_at)
        answered_at = max(self._clock.now(), asked_at + timedelta(milliseconds=1))
        await scope.conversations.append(conversation_id, StoredMessage("user", message, asked_at))
        await scope.conversations.append(
            conversation_id, StoredMessage("assistant", text, answered_at)
        )
        return ChatReply(text, conversation_id, suggestion)

"""GuardedChat rules: replay when done, wait while running, rerun after a failure."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

import pytest

import app.modules
from app.adapters.prompts import read_system_prompt
from app.application.chat import ChatService, ChatTimeoutError, UserScope
from app.application.limits import RateLimiter
from app.application.llm import LanguageModelError, LlmReply, Text, ToolSpec, Turn
from app.application.orchestrator import Orchestrator
from app.application.ports import LedgerEntry
from app.application.registry import discover
from app.application.safety import GuardedChat
from app.domain.models import VN_TZ
from tests.fakes import (
    FixedClock,
    InMemoryConversations,
    InMemoryCounter,
    InMemoryFinance,
    ScriptedModel,
)
from tests.seed_data import seed_user

NOW = datetime(2026, 11, 25, 9, 30, tzinfo=VN_TZ)
OK = LlmReply((Text("Đủ nhé."),), "end_turn", 1, 1)


@dataclass
class InMemoryLedger:
    entries: dict[str, LedgerEntry] = field(default_factory=dict)

    async def begin(
        self, request_id: str, now: datetime, expires_at: datetime
    ) -> LedgerEntry | None:
        entry = self.entries.get(request_id)
        if entry is not None and entry.status != "failed":
            return entry
        self.entries[request_id] = LedgerEntry("pending")
        return None

    async def finish(self, request_id: str, reply: str, conversation_id: str) -> None:
        self.entries[request_id] = LedgerEntry("done", reply, conversation_id)

    async def fail(self, request_id: str) -> None:
        self.entries[request_id] = LedgerEntry("failed")


class SlowModel(ScriptedModel):
    async def converse(
        self, system: str, turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> LlmReply:
        await asyncio.sleep(0.05)
        return await super().converse(system, turns, tools)


class FailOnceModel(ScriptedModel):
    async def converse(
        self, system: str, turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> LlmReply:
        reply = await super().converse(system, turns, tools)
        if len(self.calls) == 1:
            raise LanguageModelError("throttled")
        return reply


def _guard(
    model: ScriptedModel, wait: float = 1.0, ledger: InMemoryLedger | None = None
) -> tuple[GuardedChat, InMemoryConversations]:
    conversations = InMemoryConversations()
    shared = ledger or InMemoryLedger()
    chat = ChatService(
        Orchestrator(model, discover(app.modules, ["runway"])),
        read_system_prompt("v1"),
        lambda uid: UserScope(InMemoryFinance(seed_user(uid)), conversations),
        FixedClock(NOW),
        lambda: "conv-1",
    )
    limiter = RateLimiter(lambda uid: InMemoryCounter(), FixedClock(NOW))
    guard = GuardedChat(chat, lambda uid: shared, FixedClock(NOW), limiter, wait, 0.01)
    return guard, conversations


def test_duplicate_sent_while_running_waits_for_the_same_answer() -> None:
    model = SlowModel([OK])
    guard, conversations = _guard(model)

    async def both() -> list[str]:
        results = await asyncio.gather(
            guard.reply("lan", "r1", None, "đủ không", False),
            guard.reply("lan", "r1", None, "đủ không", False),
        )
        return [r.reply for r in results]

    assert asyncio.run(both()) == ["Đủ nhé.", "Đủ nhé."]
    assert len(model.calls) == 1
    assert len(conversations.messages["conv-1"]) == 2


def test_failed_request_can_be_sent_again() -> None:
    model = FailOnceModel([OK])
    guard, _ = _guard(model)

    with pytest.raises(LanguageModelError):
        asyncio.run(guard.reply("lan", "r1", None, "đủ không", False))
    assert asyncio.run(guard.reply("lan", "r1", None, "đủ không", False)).reply == "Đủ nhé."


def test_duplicate_gives_up_after_the_budget() -> None:
    stuck = InMemoryLedger({"r1": LedgerEntry("pending")})  # another Lambda still on it
    guard, _ = _guard(ScriptedModel([OK]), wait=0.03, ledger=stuck)

    with pytest.raises(ChatTimeoutError):
        asyncio.run(guard.reply("lan", "r1", None, "đủ không", False))

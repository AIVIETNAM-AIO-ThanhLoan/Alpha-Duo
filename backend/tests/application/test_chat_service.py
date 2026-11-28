import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

import pytest

import app.modules
from app.adapters.prompts import read_system_prompt
from app.application.chat import ChatService, ChatTimeoutError, UserScope, history_turns
from app.application.llm import LlmReply, Text, ToolCall, ToolReturn, ToolSpec, Turn
from app.application.orchestrator import Orchestrator
from app.application.ports import ConversationNotFoundError, ProfileNotFoundError, StoredMessage
from app.application.registry import discover
from app.domain.models import VN_TZ, Profile
from tests.fakes import FixedClock, InMemoryConversations, InMemoryFinance, ScriptedModel
from tests.seed_data import expectations, seed_user

NOW = datetime(2026, 11, 25, 9, 30, tzinfo=VN_TZ)
QUESTION = "Còn đủ tiền tới lương không?"
RUNWAY_THEN_TEXT = [
    LlmReply((ToolCall("c1", "runway", {}),), "tool_use", 900, 20),
    LlmReply((Text("Hết tiền ngày 29/11."),), "end_turn", 1100, 40),
]


class NoSuchUser(InMemoryFinance):
    async def get_profile(self) -> Profile:
        raise ProfileNotFoundError("nobody")


@dataclass
class Setup:
    model: ScriptedModel
    conversations: InMemoryConversations = field(default_factory=InMemoryConversations)

    def service(self, budget: float = 5.0) -> ChatService:
        tools = discover(app.modules, ["runway", "recurring_expenses"])

        def scope_for(user_id: str) -> UserScope:
            finance = NoSuchUser(seed_user("lan")) if user_id == "nobody" else None
            return UserScope(finance or InMemoryFinance(seed_user(user_id)), self.conversations)

        return ChatService(
            Orchestrator(self.model, tools),
            read_system_prompt("v1"),
            scope_for,
            FixedClock(NOW),
            lambda: "conv-test",
            budget_seconds=budget,
        )


def _reply(setup: Setup, user_id: str = "minh", conversation_id: str | None = None) -> str:
    result = asyncio.run(setup.service().reply(user_id, conversation_id, QUESTION, False))
    return result.reply


def test_minh_question_calls_runway_with_seed_numbers() -> None:
    setup = Setup(ScriptedModel(RUNWAY_THEN_TEXT))

    reply = asyncio.run(setup.service().reply("minh", None, QUESTION, False))

    assert reply.reply == "Hết tiền ngày 29/11." and reply.conversation_id == "conv-test"
    tool_result = setup.model.calls[1][1][-1].blocks[0]
    assert isinstance(tool_result, ToolReturn) and tool_result.ok
    expected = expectations()["users"]["minh"]
    for key in ("balance", "shortfallAtPayday", "nextPayday"):
        assert tool_result.content[key] == expected[key]
    assert tool_result.content["brokeDate"] == expected["runOutDate"]
    saved = setup.conversations.messages["conv-test"]
    assert [(m.role, m.content) for m in saved] == [("user", QUESTION), ("assistant", reply.reply)]
    assert saved[0].created_at < saved[1].created_at


def test_system_prompt_has_the_profile_but_never_the_message() -> None:
    setup = Setup(ScriptedModel([LlmReply((Text("ok"),), "end_turn", 1, 1)]))

    _reply(setup, "co-ha")

    (rules, user_block), turns, _ = setup.model.calls[0]
    assert "Tên gọi: Cô Hà" in user_block and "Cô Hà" not in rules
    assert QUESTION not in rules + user_block
    assert turns[-1] == Turn("user", (Text(QUESTION),))


def test_unknown_user_and_conversation_raise_and_save_nothing() -> None:
    setup = Setup(ScriptedModel(RUNWAY_THEN_TEXT))

    with pytest.raises(ProfileNotFoundError):
        _reply(setup, "nobody")
    with pytest.raises(ConversationNotFoundError):
        _reply(setup, "minh", "conv-missing")
    assert setup.conversations.messages == {} and setup.model.calls == []


def test_existing_conversation_sends_history_first() -> None:
    setup = Setup(ScriptedModel([LlmReply((Text("ok"),), "end_turn", 1, 1)]))
    asyncio.run(setup.conversations.create("conv-1", "t", NOW))
    asyncio.run(setup.conversations.append("conv-1", StoredMessage("user", "chào", NOW)))
    asyncio.run(setup.conversations.append("conv-1", StoredMessage("assistant", "Chào!", NOW)))

    _reply(setup, "minh", "conv-1")

    turns = setup.model.calls[0][1]
    assert [t.role for t in turns] == ["user", "assistant", "user"]
    assert len(setup.conversations.messages["conv-1"]) == 4


def test_history_starts_with_user_and_alternates() -> None:
    pairs = [("assistant", "a0"), ("user", "u1"), ("user", "u2"), ("assistant", "a1")]

    turns = history_turns([StoredMessage(role, text, NOW) for role, text in pairs])

    assert turns == [Turn("user", (Text("u1"), Text("u2"))), Turn("assistant", (Text("a1"),))]


class SlowModel(ScriptedModel):
    async def converse(
        self, system: Sequence[str], turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> LlmReply:
        await asyncio.sleep(1)
        return await super().converse(system, turns, tools)


def test_one_deadline_covers_the_whole_turn_and_nothing_is_saved() -> None:
    setup = Setup(SlowModel(RUNWAY_THEN_TEXT))

    with pytest.raises(ChatTimeoutError):
        asyncio.run(setup.service(budget=0.05).reply("minh", None, QUESTION, False))
    assert setup.conversations.messages == {}

import asyncio
from collections.abc import Sequence

import pytest

from app.application.fallback import FallbackModel
from app.application.llm import LanguageModelError, LlmReply, Text, ToolSpec, Turn
from tests.fakes import ScriptedModel

TURNS = [Turn("user", (Text("hi"),))]
PRIMARY = LlmReply((Text("primary"),), "end_turn", 1, 1)
BACKUP = LlmReply((Text("backup"),), "end_turn", 2, 2)


class Failing:
    def __init__(self) -> None:
        self.calls = 0

    async def converse(
        self, system: Sequence[str], turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> LlmReply:
        self.calls += 1
        raise LanguageModelError("down")


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def _ask(model: FallbackModel) -> LlmReply:
    return asyncio.run(model.converse(("R",), TURNS, []))


def test_primary_answers_when_healthy() -> None:
    backup = ScriptedModel([BACKUP])
    model = FallbackModel(ScriptedModel([PRIMARY]), backup, "deepseek", "bedrock")

    assert _ask(model) == PRIMARY
    assert backup.calls == []


def test_backup_answers_when_primary_fails_and_primary_rests_for_cooldown(
    caplog: pytest.LogCaptureFixture,
) -> None:
    primary, backup, clock = Failing(), ScriptedModel([BACKUP]), Clock()
    model = FallbackModel(primary, backup, "deepseek", "bedrock", cooldown_seconds=60, now=clock)

    assert _ask(model) == BACKUP
    assert "llm_fallback from=deepseek to=bedrock reason=LanguageModelError" in caplog.text

    clock.t += 59
    assert _ask(model) == BACKUP
    assert primary.calls == 1  # skipped during the cooldown

    clock.t += 2
    assert _ask(model) == BACKUP
    assert primary.calls == 2  # tried again after it


def test_backup_failure_is_raised() -> None:
    model = FallbackModel(Failing(), Failing(), "deepseek", "bedrock")

    with pytest.raises(LanguageModelError):
        _ask(model)

import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ValidationError

from app.application.ports import FinanceReader
from app.domain.models import ExpenseKind

logger = logging.getLogger(__name__)

Risk = Literal["read", "write", "money"]
JsonObject = dict[str, object]


class ToolError(Exception):
    """Expected failure the AI should hear about (e.g. data not available)."""


class UnsupportedToolError(Exception):
    """A tool cannot be registered safely."""


@dataclass(frozen=True, slots=True)
class ToolContext:
    user_id: str
    today: date
    finance: FinanceReader


@dataclass(frozen=True, slots=True)
class ReminderSuggestion:
    """A reminder a tool proposes. Nothing is saved: the app shows it as a card and the
    user creates it with the normal reminder API (decided 2026-12-02, docs/adr/0006)."""

    name: str
    amount: int
    due_date: date
    kind: ExpenseKind


@dataclass(frozen=True, slots=True)
class ChallengeDraft:
    """A savings challenge a tool proposes. Nothing is saved: the app shows a "Bắt đầu" card
    and the user creates it with POST /users/{userId}/challenge."""

    title: str
    keyword: str
    target_days: int | None  # None: open-ended streak
    daily_amount: int
    saved_if_complete: int | None


Suggestion = ReminderSuggestion | ChallengeDraft


@runtime_checkable
class SuggestsReminder(Protocol):
    """Implemented by a tool output that proposes a reminder."""

    def reminder_suggestion(self) -> ReminderSuggestion | None: ...


@runtime_checkable
class ProposesChallenge(Protocol):
    """Implemented by a tool output that proposes a savings challenge."""

    def challenge_draft(self) -> ChallengeDraft | None: ...


def _suggestion_of(output: object) -> Suggestion | None:
    if isinstance(output, SuggestsReminder):
        return output.reminder_suggestion()
    if isinstance(output, ProposesChallenge):
        return output.challenge_draft()
    return None


@runtime_checkable
class Tool[InputT: BaseModel, OutputT: BaseModel](Protocol):
    name: str
    version: str
    description: str
    input_model: type[InputT]
    output_model: type[OutputT]
    risk: Risk

    async def run(self, ctx: ToolContext, data: InputT) -> OutputT: ...


@dataclass(frozen=True, slots=True)
class ToolResult:
    ok: bool
    content: JsonObject
    suggestion: Suggestion | None = None


@dataclass(frozen=True, slots=True)
class BoundTool:
    """A tool with its types erased, so the registry can hold tools of any shape."""

    name: str
    version: str
    description: str
    risk: Risk
    input_schema: JsonObject
    invoke: Callable[[ToolContext, Mapping[str, object]], Awaitable[ToolResult]]


def _validation_summary(exc: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(p) for p in err['loc']) or 'input'}: {err['msg']}" for err in exc.errors()
    )


def bind[InputT: BaseModel, OutputT: BaseModel](tool: Tool[InputT, OutputT]) -> BoundTool:
    if tool.risk == "money":
        raise UnsupportedToolError(f"{tool.name}: money tools need the confirmation flow")

    async def invoke(ctx: ToolContext, raw: Mapping[str, object]) -> ToolResult:
        started = time.perf_counter()
        status = "ok"
        try:
            data = tool.input_model.model_validate(raw)
            output = await tool.run(ctx, data)
            content = output.model_dump(mode="json", by_alias=True)
            return ToolResult(True, content, _suggestion_of(output))
        except ValidationError as exc:
            status = "invalid_input"
            return ToolResult(False, {"error": f"Invalid input: {_validation_summary(exc)}"})
        except ToolError as exc:
            status = "tool_error"
            return ToolResult(False, {"error": str(exc)})
        finally:
            logger.info(
                "tool_call name=%s version=%s status=%s duration_ms=%d",
                tool.name,
                tool.version,
                status,
                (time.perf_counter() - started) * 1000,
            )

    return BoundTool(
        name=tool.name,
        version=tool.version,
        description=tool.description,
        risk=tool.risk,
        input_schema=tool.input_model.model_json_schema(),
        invoke=invoke,
    )

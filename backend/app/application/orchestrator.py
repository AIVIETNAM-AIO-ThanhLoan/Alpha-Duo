import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.application.llm import (
    LanguageModel,
    LanguageModelError,
    Text,
    ToolCall,
    ToolReturn,
    ToolSpec,
    Turn,
)
from app.application.tools import BoundTool, ToolContext, ToolResult

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 3
MAX_REPLY_CHARS = 2000
FALLBACK_REPLY = "Mình chưa lấy được số liệu lúc này, bạn thử lại sau ít phút nhé."


@dataclass(frozen=True, slots=True)
class Answer:
    text: str
    tools_called: tuple[str, ...]
    input_tokens: int
    output_tokens: int


# Some models (e.g. Amazon Nova) write their reasoning into the visible text.
_THINKING_BLOCK = re.compile(r"<thinking\b[^>]*>.*?</thinking\s*>", re.IGNORECASE | re.DOTALL)
_UNCLOSED_THINKING = re.compile(r"<thinking\b[^>]*>.*\Z", re.IGNORECASE | re.DOTALL)
_STRAY_CLOSING_TAG = re.compile(r"</thinking\s*>", re.IGNORECASE)


class EmptyReplyError(LanguageModelError):
    """The model produced no answer the user can see (nothing is saved; API says INTERNAL)."""


def strip_thinking(text: str) -> str:
    """Drop every <thinking>...</thinking> block, any unclosed one (to the end) and stray
    closing tags, then trim surrounding whitespace."""
    text = _THINKING_BLOCK.sub("", text)
    text = _UNCLOSED_THINKING.sub("", text)
    return _STRAY_CLOSING_TAG.sub("", text).strip()


def _visible_reply(text: str) -> str:
    text = strip_thinking(text)
    if not text:
        raise EmptyReplyError("model reply is empty after removing thinking")
    return text if len(text) <= MAX_REPLY_CHARS else text[: MAX_REPLY_CHARS - 1] + "…"


class Orchestrator:
    """Runs the model/tool loop. Which tool runs, and with what data, is decided here."""

    def __init__(
        self,
        model: LanguageModel,
        tools: Mapping[str, BoundTool],
        max_tool_rounds: int = MAX_TOOL_ROUNDS,
    ) -> None:
        self._model = model
        self._tools = dict(tools)
        self._specs = [ToolSpec(t.name, t.description, t.input_schema) for t in tools.values()]
        self._max_rounds = max_tool_rounds

    async def _run(self, ctx: ToolContext, call: ToolCall) -> ToolReturn:
        tool = self._tools.get(call.name)
        result = (
            await tool.invoke(ctx, call.arguments)
            if tool
            else ToolResult(False, {"error": f"Unknown tool: {call.name}"})
        )
        return ToolReturn(call.call_id, result.ok, result.content)

    async def answer(
        self, ctx: ToolContext, system: Sequence[str], history: Sequence[Turn], message: str
    ) -> Answer:
        """`system` is a list of blocks, e.g. SystemPrompt.blocks (rules, then user data).

        The user's message only ever travels as a user turn, never inside `system`.
        """
        turns = [*history, Turn("user", (Text(message),))]
        called: list[str] = []
        tokens_in = tokens_out = 0
        for round_no in range(1, self._max_rounds + 1):
            reply = await self._model.converse(system, turns, self._specs)
            tokens_in += reply.input_tokens
            tokens_out += reply.output_tokens
            logger.info(
                "llm_call round=%d stop=%s input_tokens=%d output_tokens=%d",
                round_no,
                reply.stop_reason,
                reply.input_tokens,
                reply.output_tokens,
            )
            calls = [b for b in reply.blocks if isinstance(b, ToolCall)]
            if not calls:
                text = "".join(b.text for b in reply.blocks if isinstance(b, Text))
                return Answer(_visible_reply(text), tuple(called), tokens_in, tokens_out)
            turns.append(Turn("assistant", reply.blocks))
            returns = [await self._run(ctx, call) for call in calls]
            called.extend(call.name for call in calls)
            turns.append(Turn("user", tuple(returns)))
        logger.warning("tool_round_limit reached rounds=%d", self._max_rounds)
        return Answer(FALLBACK_REPLY, tuple(called), tokens_in, tokens_out)

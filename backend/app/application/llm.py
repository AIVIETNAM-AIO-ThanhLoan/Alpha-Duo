"""Provider-neutral conversation types and the language model port.

Only the adapters (adapters/bedrock, adapters/deepseek) know a provider's wire format.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from app.application.tools import JsonObject

StopReason = Literal["end_turn", "tool_use", "max_tokens", "other"]


@dataclass(frozen=True, slots=True)
class Text:
    text: str


@dataclass(frozen=True, slots=True)
class ToolCall:
    call_id: str
    name: str
    arguments: JsonObject


@dataclass(frozen=True, slots=True)
class ToolReturn:
    call_id: str
    ok: bool
    content: JsonObject


@dataclass(frozen=True, slots=True)
class ProviderBlock:
    """A provider block we do not interpret (e.g. model reasoning).

    Kept in the assistant turn and sent back unchanged: some models reject a tool loop
    whose earlier reasoning blocks were dropped or edited.
    """

    payload: JsonObject


Block = Text | ToolCall | ToolReturn | ProviderBlock


class LanguageModelError(Exception):
    """The model could not be reached or returned something unusable."""


@dataclass(frozen=True, slots=True)
class Turn:
    role: Literal["user", "assistant"]
    blocks: tuple[Block, ...]


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    input_schema: JsonObject


@dataclass(frozen=True, slots=True)
class LlmReply:
    blocks: tuple[Block, ...]
    stop_reason: StopReason
    input_tokens: int
    output_tokens: int


class LanguageModel(Protocol):
    async def converse(
        self, system: Sequence[str], turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> LlmReply: ...

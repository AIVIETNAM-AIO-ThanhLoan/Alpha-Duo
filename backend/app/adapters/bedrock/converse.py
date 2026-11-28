"""LanguageModel on Amazon Bedrock's Converse API (shapes checked against botocore 1.44)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from typing import TYPE_CHECKING, cast

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.application.llm import (
    Block,
    LanguageModelError,
    LlmReply,
    ProviderBlock,
    StopReason,
    Text,
    ToolCall,
    ToolReturn,
    ToolSpec,
    Turn,
)
from app.application.tools import JsonObject

if TYPE_CHECKING:
    from mypy_boto3_bedrock_runtime import BedrockRuntimeClient
    from mypy_boto3_bedrock_runtime.type_defs import (
        ContentBlockOutputTypeDef,
        ContentBlockTypeDef,
        ConverseResponseTypeDef,
        InferenceConfigurationTypeDef,
        MessageTypeDef,
        SystemContentBlockTypeDef,
        ToolResultBlockTypeDef,
        ToolTypeDef,
    )

logger = logging.getLogger(__name__)

# The API contract allows ~25 s per request; the orchestrator's overall deadline is the
# real cap, these only stop a single call from hanging.
CLIENT_CONFIG = Config(
    connect_timeout=3, read_timeout=15, retries={"total_max_attempts": 2, "mode": "standard"}
)
_STOP_REASONS: dict[str, StopReason] = {
    "end_turn": "end_turn",
    "tool_use": "tool_use",
    "max_tokens": "max_tokens",
}


def make_client(region: str) -> BedrockRuntimeClient:
    return boto3.client("bedrock-runtime", region_name=region, config=CLIENT_CONFIG)


def _block_to_wire(block: Block) -> ContentBlockTypeDef:
    match block:
        case Text(text):
            return {"text": text}
        case ToolCall(call_id, name, arguments):
            return {"toolUse": {"toolUseId": call_id, "name": name, "input": arguments}}
        case ToolReturn(call_id, ok, content):
            result: ToolResultBlockTypeDef = {
                "toolUseId": call_id,
                "content": [{"json": content}],
                "status": "success" if ok else "error",
            }
            return {"toolResult": result}
        case ProviderBlock(payload):
            # Sent back exactly as Bedrock returned it.
            return cast("ContentBlockTypeDef", payload)


def _turn_to_wire(turn: Turn) -> MessageTypeDef:
    # Bedrock rejects empty text blocks; they carry nothing anyway.
    blocks = [b for b in turn.blocks if not (isinstance(b, Text) and not b.text.strip())]
    return {"role": turn.role, "content": [_block_to_wire(b) for b in blocks]}


def _converse_schema(schema: JsonObject) -> JsonObject:
    """Top level reduced to type/properties/required.

    Amazon Nova accepts only these three top-level keys (Nova user guide, tool definition);
    Claude accepts the same subset. Extra arguments are still refused by the Pydantic input
    model (extra="forbid") before any tool runs.
    """
    trimmed: JsonObject = {"type": "object", "properties": schema.get("properties", {})}
    if "required" in schema:
        trimmed["required"] = schema["required"]
    return trimmed


def _tool_to_wire(spec: ToolSpec) -> ToolTypeDef:
    return {
        "toolSpec": {
            "name": spec.name,
            "description": spec.description,
            "inputSchema": {"json": _converse_schema(spec.input_schema)},
        }
    }


def _block_from_wire(item: ContentBlockOutputTypeDef) -> Block:
    if "text" in item:
        return Text(item["text"])
    if "toolUse" in item:
        use = item["toolUse"]
        return ToolCall(use["toolUseId"], use["name"], dict(use["input"]))
    return ProviderBlock(dict(item))


def _reply_from_wire(response: ConverseResponseTypeDef) -> LlmReply:
    message = response["output"].get("message")
    if message is None:
        raise LanguageModelError("Converse returned no message")
    usage = response["usage"]
    return LlmReply(
        blocks=tuple(_block_from_wire(item) for item in message["content"]),
        stop_reason=_STOP_REASONS.get(response["stopReason"], "other"),
        input_tokens=usage["inputTokens"],
        output_tokens=usage["outputTokens"],
    )


class BedrockConverseModel:
    def __init__(self, client: BedrockRuntimeClient, model_id: str, max_tokens: int) -> None:
        self._client = client
        self._model_id = model_id
        self._max_tokens = max_tokens

    def _call(
        self, system: Sequence[str], messages: list[MessageTypeDef], tools: list[ToolTypeDef]
    ) -> ConverseResponseTypeDef:
        # One SystemContentBlock per block, in order; Bedrock rejects empty text blocks.
        # No cachePoint yet: support and minimum length for the chosen model are unverified.
        system_blocks: list[SystemContentBlockTypeDef] = [{"text": b} for b in system if b]
        inference: InferenceConfigurationTypeDef = {"maxTokens": self._max_tokens}
        if tools:
            return self._client.converse(
                modelId=self._model_id,
                system=system_blocks,
                messages=messages,
                inferenceConfig=inference,
                toolConfig={"tools": tools},
            )
        return self._client.converse(
            modelId=self._model_id,
            system=system_blocks,
            messages=messages,
            inferenceConfig=inference,
        )

    async def converse(
        self, system: Sequence[str], turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> LlmReply:
        messages = [_turn_to_wire(t) for t in turns]
        wire_tools = [_tool_to_wire(t) for t in tools]
        try:
            response = await asyncio.to_thread(self._call, system, messages, wire_tools)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "unknown")
            logger.warning("bedrock_error code=%s", code)
            raise LanguageModelError(f"Bedrock call failed: {code}") from exc
        except BotoCoreError as exc:
            logger.warning("bedrock_error code=%s", type(exc).__name__)
            raise LanguageModelError("Bedrock could not be reached") from exc
        return _reply_from_wire(response)

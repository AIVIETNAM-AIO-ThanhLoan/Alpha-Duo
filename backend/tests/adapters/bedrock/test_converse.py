"""Bedrock adapter against botocore's Stubber: no network, params validated by the real model."""

import asyncio
from collections.abc import Iterator

import boto3
import pytest
from botocore.stub import ANY, Stubber

import app.modules
from app.adapters.bedrock.converse import BedrockConverseModel, _converse_schema
from app.application.llm import (
    LanguageModelError,
    LlmReply,
    ProviderBlock,
    Text,
    ToolCall,
    ToolReturn,
    ToolSpec,
    Turn,
)
from app.application.registry import discover

MODEL_ID = "test.model-id-v1"
REASONING = {"reasoningContent": {"reasoningText": {"text": "thinking", "signature": "sig"}}}
TOOL_USE = {"toolUse": {"toolUseId": "tu-1", "name": "runway", "input": {}}}
SYSTEM = ("RULES", "USER")
BASE = {
    "modelId": MODEL_ID,
    "system": [{"text": "RULES"}, {"text": "USER"}],
    "inferenceConfig": {"maxTokens": 800},
}


def _response(content: list[dict[str, object]], stop: str) -> dict[str, object]:
    return {
        "output": {"message": {"role": "assistant", "content": content}},
        "stopReason": stop,
        "usage": {"inputTokens": 120, "outputTokens": 30, "totalTokens": 150},
        "metrics": {"latencyMs": 900},
    }


def _result(call_id: str, content: dict[str, object], status: str) -> dict[str, object]:
    return {"toolResult": {"toolUseId": call_id, "content": [{"json": content}], "status": status}}


@pytest.fixture
def stub() -> Iterator[tuple[BedrockConverseModel, Stubber]]:
    client = boto3.client(
        "bedrock-runtime",
        region_name="ap-southeast-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )
    with Stubber(client) as stubber:
        yield BedrockConverseModel(client, MODEL_ID, max_tokens=800), stubber
        stubber.assert_no_pending_responses()


def _specs() -> list[ToolSpec]:
    tools = discover(app.modules, ["runway", "recurring_expenses"]).values()
    return [ToolSpec(t.name, t.description, t.input_schema) for t in tools]


def test_tool_schema_keeps_only_keys_nova_accepts() -> None:
    pydantic_schema: dict[str, object] = {
        "title": "Example",
        "description": "Docstring text",
        "type": "object",
        "additionalProperties": False,
        "properties": {"days": {"type": "integer", "description": "How many days"}},
        "required": ["days"],
    }

    assert _converse_schema(pydantic_schema) == {
        "type": "object",
        "properties": {"days": {"type": "integer", "description": "How many days"}},
        "required": ["days"],
    }
    assert _converse_schema({"title": "Empty", "type": "object"}) == {
        "type": "object",
        "properties": {},
    }


def _run(model: BedrockConverseModel, turns: list[Turn], tools: list[ToolSpec]) -> LlmReply:
    return asyncio.run(model.converse(SYSTEM, turns, tools))


def test_text_reply_with_real_tool_schemas(stub: tuple[BedrockConverseModel, Stubber]) -> None:
    model, stubber = stub
    specs = _specs()
    wire_tools = [
        {
            "toolSpec": {
                "name": s.name,
                "description": s.description,
                # Nova wants only type/properties/required at the top level; runway's optional
                # dailySpend is a property, and nothing is required.
                "inputSchema": {
                    "json": {"type": "object", "properties": s.input_schema.get("properties", {})}
                },
            }
        }
        for s in specs
    ]
    expected = BASE | {
        "messages": [{"role": "user", "content": [{"text": "chào"}]}],
        "toolConfig": {"tools": wire_tools},
    }
    stubber.add_response("converse", _response([{"text": "Chào bạn!"}], "end_turn"), expected)

    reply = _run(model, [Turn("user", (Text("chào"),))], specs)

    assert reply == LlmReply((Text("Chào bạn!"),), "end_turn", 120, 30)


def test_tool_loop_round_trip_keeps_reasoning(stub: tuple[BedrockConverseModel, Stubber]) -> None:
    model, stubber = stub
    stubber.add_response("converse", _response([REASONING, TOOL_USE], "tool_use"))

    first = _run(model, [Turn("user", (Text("đủ tiền không"),))], _specs())

    assert first.stop_reason == "tool_use"
    assert first.blocks == (ProviderBlock(REASONING), ToolCall("tu-1", "runway", {}))

    returns = (
        ToolReturn("tu-1", True, {"balance": 272499}),
        ToolReturn("tu-2", False, {"error": "Unknown tool"}),
    )
    turns = [Turn("user", (Text("đủ tiền không"),)), Turn("assistant", first.blocks)]
    expected_messages = [
        {"role": "user", "content": [{"text": "đủ tiền không"}]},
        # Reasoning goes back byte-for-byte, in its original position.
        {"role": "assistant", "content": [REASONING, TOOL_USE]},
        {
            "role": "user",
            "content": [
                _result("tu-1", {"balance": 272499}, "success"),
                _result("tu-2", {"error": "Unknown tool"}, "error"),
            ],
        },
    ]
    stubber.add_response(
        "converse",
        _response([{"text": "Hết tiền 29/11."}], "end_turn"),
        BASE | {"messages": expected_messages, "toolConfig": {"tools": ANY}},
    )

    reply = _run(model, [*turns, Turn("user", returns)], _specs())

    assert reply.blocks == (Text("Hết tiền 29/11."),)


def test_no_tools_means_no_tool_config(stub: tuple[BedrockConverseModel, Stubber]) -> None:
    model, stubber = stub
    expected = BASE | {"messages": [{"role": "user", "content": [{"text": "hi"}]}]}
    stubber.add_response("converse", _response([{"text": "ok"}], "max_tokens"), expected)

    reply = _run(model, [Turn("user", (Text("hi"), Text("  ")))], [])

    assert reply.stop_reason == "max_tokens"


@pytest.mark.parametrize("code", ["ThrottlingException", "AccessDeniedException"])
def test_aws_errors_become_language_model_error(
    stub: tuple[BedrockConverseModel, Stubber], code: str
) -> None:
    model, stubber = stub
    stubber.add_client_error("converse", service_error_code=code, http_status_code=429)

    with pytest.raises(LanguageModelError, match=code):
        _run(model, [Turn("user", (Text("hi"),))], [])

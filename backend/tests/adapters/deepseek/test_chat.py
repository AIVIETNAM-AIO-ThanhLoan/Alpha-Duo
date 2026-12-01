"""DeepSeek adapter with a scripted transport: no network, wire shapes checked per request."""

import asyncio
import io
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

import pytest

import app.modules
from app.adapters.deepseek.chat import DeepSeekChatModel, DeepSeekHttpError, make_transport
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
from app.application.orchestrator import Orchestrator
from app.application.registry import discover
from app.application.tools import JsonObject
from tests.fakes import seed_context

SYSTEM = ("RULES", "USER")


def _response(message: JsonObject, finish: str, prompt: int = 120, out: int = 30) -> JsonObject:
    return {
        "id": "x",
        "choices": [
            {"index": 0, "message": {"role": "assistant", **message}, "finish_reason": finish}
        ],
        "usage": {"prompt_tokens": prompt, "completion_tokens": out, "total_tokens": prompt + out},
    }


class Scripted:
    def __init__(self, *responses: JsonObject) -> None:
        self.responses = list(responses)
        self.bodies: list[dict[str, Any]] = []

    def __call__(self, body: JsonObject) -> JsonObject:
        self.bodies.append(json.loads(json.dumps(body)))
        return self.responses.pop(0)


def _model(send: Callable[[JsonObject], JsonObject]) -> DeepSeekChatModel:
    return DeepSeekChatModel(send, "deepseek-chat", max_tokens=800, temperature=0.5)


def _specs() -> list[ToolSpec]:
    tools = discover(app.modules, ["runway", "recurring_expenses"]).values()
    return [ToolSpec(t.name, t.description, t.input_schema) for t in tools]


def test_text_reply_request_and_usage() -> None:
    send = Scripted(_response({"content": "Chào bạn!"}, "stop"))
    specs = _specs()

    reply = asyncio.run(_model(send).converse(SYSTEM, [Turn("user", (Text("chào"),))], specs))

    assert reply == LlmReply((Text("Chào bạn!"),), "end_turn", 120, 30)
    body = send.bodies[0]
    assert body["model"] == "deepseek-chat"
    assert body["max_tokens"] == 800
    assert body["temperature"] == 0.5
    assert body["stream"] is False
    assert body["messages"] == [
        {"role": "system", "content": "RULES\n\nUSER"},
        {"role": "user", "content": "chào"},
    ]
    assert [t["function"]["name"] for t in body["tools"]] == [s.name for s in specs]
    assert body["tools"][0]["type"] == "function"
    assert body["tools"][0]["function"]["parameters"] == specs[0].input_schema


def test_no_tools_key_when_no_tools() -> None:
    send = Scripted(_response({"content": "ok"}, "stop"))

    asyncio.run(_model(send).converse(("R",), [Turn("user", (Text("hi"),))], []))

    assert "tools" not in send.bodies[0]


def test_tool_loop_round_trip() -> None:
    call = {"id": "call_0", "type": "function", "function": {"name": "runway", "arguments": "{}"}}
    send = Scripted(
        _response({"content": "", "tool_calls": [call]}, "tool_calls"),
        _response({"content": "Còn 10 ngày nữa tới lương."}, "stop"),
    )
    model = _model(send)
    user = Turn("user", (Text("đủ tiền không"),))

    first = asyncio.run(model.converse(SYSTEM, [user], _specs()))

    assert first.stop_reason == "tool_use"
    assert first.blocks == (ToolCall("call_0", "runway", {}),)

    turns = [
        user,
        Turn("assistant", first.blocks),
        Turn(
            "user",
            (
                ToolReturn("call_0", True, {"balanceText": "272.499đ"}),
                ToolReturn("call_1", False, {"error": "Unknown tool"}),
            ),
        ),
    ]
    second = asyncio.run(model.converse(SYSTEM, turns, _specs()))

    assert second.blocks == (Text("Còn 10 ngày nữa tới lương."),)
    assert send.bodies[1]["messages"][1:] == [
        {"role": "user", "content": "đủ tiền không"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_0",
                    "type": "function",
                    "function": {"name": "runway", "arguments": "{}"},
                }
            ],
        },
        # Vietnamese stays readable (no \\u escapes), so numbers are copied as written.
        {"role": "tool", "tool_call_id": "call_0", "content": '{"balanceText": "272.499đ"}'},
        {
            "role": "tool",
            "tool_call_id": "call_1",
            "content": '{"error": "Unknown tool"}',
        },
    ]


def test_failed_tool_return_is_marked_as_error() -> None:
    send = Scripted(_response({"content": "ok"}, "stop"))
    turns = [
        Turn("user", (Text("x"),)),
        Turn("assistant", (ToolCall("c1", "runway", {}),)),
        Turn("user", (ToolReturn("c1", False, {"message": "bad input"}),)),
    ]

    asyncio.run(_model(send).converse(SYSTEM, turns, []))

    tool_message = send.bodies[0]["messages"][-1]
    assert json.loads(tool_message["content"]) == {"error": True, "message": "bad input"}


def test_other_providers_blocks_and_empty_text_are_not_sent() -> None:
    send = Scripted(_response({"content": "ok"}, "stop"))
    turns = [
        Turn("user", (Text("x"),)),
        Turn("assistant", (ProviderBlock({"reasoningContent": {}}), Text("trả lời"))),
        Turn("user", (Text("  "),)),
        Turn("user", (Text("tiếp"),)),
    ]

    asyncio.run(_model(send).converse(SYSTEM, turns, []))

    assert send.bodies[0]["messages"][1:] == [
        {"role": "user", "content": "x"},
        {"role": "assistant", "content": "trả lời"},
        {"role": "user", "content": "tiếp"},
    ]


def test_reasoning_content_is_dropped_and_stop_reasons_map() -> None:
    send = Scripted(
        _response({"content": "a", "reasoning_content": "hmm"}, "length"),
        _response({"content": "b"}, "content_filter"),
    )
    model = _model(send)
    turns = [Turn("user", (Text("x"),))]

    first = asyncio.run(model.converse(SYSTEM, turns, []))
    second = asyncio.run(model.converse(SYSTEM, turns, []))

    assert first.blocks == (Text("a"),)
    assert first.stop_reason == "max_tokens"
    assert second.stop_reason == "other"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('{"months": 2}', {"months": 2}),
        ("", {}),
        (None, {}),
        ("not json", {"invalid_arguments": "not json"}),
        ("[1, 2]", {"invalid_arguments": "[1, 2]"}),
    ],
)
def test_tool_arguments_are_parsed_or_refused(raw: object, expected: JsonObject) -> None:
    call = {"id": "c", "type": "function", "function": {"name": "runway", "arguments": raw}}
    send = Scripted(_response({"content": None, "tool_calls": [call]}, "tool_calls"))

    reply = asyncio.run(_model(send).converse(SYSTEM, [Turn("user", (Text("x"),))], []))

    assert reply.blocks == (ToolCall("c", "runway", expected),)


def test_response_without_choices_is_a_model_error() -> None:
    send = Scripted({"error": {"message": "x"}})

    with pytest.raises(LanguageModelError):
        asyncio.run(_model(send).converse(SYSTEM, [Turn("user", (Text("x"),))], []))


def test_orchestrator_runs_real_tools_through_deepseek_wire() -> None:
    call = {"id": "call_0", "type": "function", "function": {"name": "runway", "arguments": "{}"}}
    send = Scripted(
        _response({"content": None, "tool_calls": [call]}, "tool_calls", 1000, 20),
        _response({"content": "Bạn còn đủ tiền tới lương nha."}, "stop", 1500, 40),
    )
    orchestrator = Orchestrator(_model(send), discover(app.modules, ["runway"]))

    answer = asyncio.run(orchestrator.answer(seed_context("minh"), SYSTEM, [], "đủ tiền không"))

    assert answer.text == "Bạn còn đủ tiền tới lương nha."
    assert answer.tools_called == ("runway",)
    assert (answer.input_tokens, answer.output_tokens) == (2500, 60)
    tool_message = send.bodies[1]["messages"][-1]
    assert tool_message["role"] == "tool"
    assert json.loads(tool_message["content"])  # real runway output, valid JSON


# --- HTTP transport (urlopen patched; never reaches the network) ---


class _FakeResponse(io.BytesIO):
    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def test_transport_sends_key_only_in_header(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_urlopen(request: object, timeout: float) -> _FakeResponse:
        seen["url"] = request.full_url  # type: ignore[attr-defined]
        seen["auth"] = request.get_header("Authorization")  # type: ignore[attr-defined]
        seen["body"] = request.data  # type: ignore[attr-defined]
        seen["timeout"] = timeout
        return _FakeResponse(json.dumps({"ok": 1}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    send = make_transport("sk-secret", "https://api.deepseek.com/", 10.0)

    assert send({"model": "m", "messages": [{"role": "user", "content": "đ"}]}) == {"ok": 1}
    assert seen["url"] == "https://api.deepseek.com/chat/completions"
    assert seen["auth"] == "Bearer sk-secret"
    assert seen["timeout"] == 10.0
    assert b"sk-secret" not in seen["body"]  # type: ignore[operator]
    assert "đ".encode() in seen["body"]  # type: ignore[operator]


def test_transport_http_error_keeps_only_status(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fake_urlopen(request: object, timeout: float) -> _FakeResponse:
        raise urllib.error.HTTPError("u", 401, "Unauthorized", {}, io.BytesIO(b"bad key"))  # type: ignore[arg-type]

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    model = _model(make_transport("sk-secret", "https://api.deepseek.com", 10.0))

    with pytest.raises(DeepSeekHttpError) as info:
        asyncio.run(model.converse(SYSTEM, [Turn("user", (Text("x"),))], []))

    assert info.value.status == 401
    assert "sk-secret" not in str(info.value)
    assert "sk-secret" not in caplog.text
    assert "deepseek_error status=401" in caplog.text


def test_transport_timeout_is_a_model_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request: object, timeout: float) -> _FakeResponse:
        raise TimeoutError("timed out")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    send = make_transport("k", "https://api.deepseek.com", 10.0)

    with pytest.raises(LanguageModelError, match="could not be reached"):
        send({})

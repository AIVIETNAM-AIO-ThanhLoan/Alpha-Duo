"""LanguageModel on DeepSeek's Chat Completions API (OpenAI-compatible, with tool calling).

Uses the standard library for HTTP so the Lambda bundle gets no new dependency. The API key
is only ever put in the Authorization header: it is never logged or returned in an error.
"""

from __future__ import annotations

import asyncio
import json
import logging
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from typing import cast

from app.application.llm import (
    Block,
    LanguageModelError,
    LlmReply,
    StopReason,
    Text,
    ToolCall,
    ToolReturn,
    ToolSpec,
    Turn,
)
from app.application.tools import JsonObject

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.deepseek.com"
_STOP_REASONS: dict[str, StopReason] = {
    "stop": "end_turn",
    "tool_calls": "tool_use",
    "length": "max_tokens",
}

# Sends one request body and returns the decoded JSON response. Swapped out in tests.
Transport = Callable[[JsonObject], JsonObject]


class DeepSeekHttpError(LanguageModelError):
    def __init__(self, status: int) -> None:
        super().__init__(f"DeepSeek call failed: HTTP {status}")
        self.status = status


def make_transport(api_key: str, base_url: str, timeout_seconds: float) -> Transport:
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    def send(body: JsonObject) -> JsonObject:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                return cast(JsonObject, json.loads(response.read().decode("utf-8")))
        except urllib.error.HTTPError as exc:
            # The body may echo request details; only the status is logged.
            raise DeepSeekHttpError(exc.code) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LanguageModelError("DeepSeek could not be reached") from exc
        except ValueError as exc:
            raise LanguageModelError("DeepSeek returned invalid JSON") from exc

    return send


def _tool_to_wire(spec: ToolSpec) -> JsonObject:
    return {
        "type": "function",
        "function": {
            "name": spec.name,
            "description": spec.description,
            "parameters": spec.input_schema,
        },
    }


def _assistant_to_wire(turn: Turn) -> JsonObject:
    text = "".join(b.text for b in turn.blocks if isinstance(b, Text))
    calls = [
        {
            "id": b.call_id,
            "type": "function",
            "function": {
                "name": b.name,
                "arguments": json.dumps(b.arguments, ensure_ascii=False, default=str),
            },
        }
        for b in turn.blocks
        if isinstance(b, ToolCall)
    ]
    message: JsonObject = {"role": "assistant", "content": text or None}
    if calls:
        message["tool_calls"] = calls
    # ProviderBlock (another provider's opaque block) has no DeepSeek equivalent: dropped.
    return message


def _user_to_wire(turn: Turn) -> list[JsonObject]:
    messages: list[JsonObject] = []
    for block in turn.blocks:
        if isinstance(block, ToolReturn):
            content = block.content if block.ok else {"error": True, **block.content}
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": block.call_id,
                    "content": json.dumps(content, ensure_ascii=False, default=str),
                }
            )
    text = "".join(b.text for b in turn.blocks if isinstance(b, Text))
    if text.strip():
        messages.append({"role": "user", "content": text})
    return messages


def _messages_to_wire(system: Sequence[str], turns: Sequence[Turn]) -> list[JsonObject]:
    messages: list[JsonObject] = []
    system_text = "\n\n".join(b for b in system if b)
    if system_text:
        messages.append({"role": "system", "content": system_text})
    for turn in turns:
        if turn.role == "assistant":
            messages.append(_assistant_to_wire(turn))
        else:
            messages.extend(_user_to_wire(turn))
    return messages


def _arguments(raw: object) -> JsonObject:
    if isinstance(raw, dict):
        return cast(JsonObject, raw)
    try:
        parsed = json.loads(raw) if isinstance(raw, str) and raw.strip() else {}
    except ValueError:
        parsed = None
    if isinstance(parsed, dict):
        return cast(JsonObject, parsed)
    # Not an object: the tool's input model (extra="forbid") refuses this and the model
    # sees an error it can correct, instead of the tool running with made-up defaults.
    return {"invalid_arguments": str(raw)[:200]}


def _reply_from_wire(response: JsonObject) -> LlmReply:
    try:
        choice = cast(list[JsonObject], response["choices"])[0]
        message = cast(JsonObject, choice["message"])
    except (KeyError, IndexError, TypeError) as exc:
        raise LanguageModelError("DeepSeek returned no message") from exc
    # reasoning_content (deepseek-reasoner) is dropped: it must not be sent back, and the
    # Bedrock fallback could not read it either.
    blocks: list[Block] = []
    content = message.get("content")
    if isinstance(content, str) and content:
        blocks.append(Text(content))
    for call in cast(list[JsonObject], message.get("tool_calls") or []):
        function = cast(JsonObject, call.get("function") or {})
        blocks.append(
            ToolCall(
                str(call.get("id", "")),
                str(function.get("name", "")),
                _arguments(function.get("arguments")),
            )
        )
    usage = cast(JsonObject, response.get("usage") or {})
    stop_reason = _STOP_REASONS.get(str(choice.get("finish_reason")), "other")
    if any(isinstance(b, ToolCall) for b in blocks):
        stop_reason = "tool_use"
    return LlmReply(
        blocks=tuple(blocks),
        stop_reason=stop_reason,
        input_tokens=int(cast(int, usage.get("prompt_tokens", 0))),
        output_tokens=int(cast(int, usage.get("completion_tokens", 0))),
    )


class DeepSeekChatModel:
    def __init__(self, send: Transport, model_id: str, max_tokens: int, temperature: float) -> None:
        self._send = send
        self._model_id = model_id
        self._max_tokens = max_tokens
        self._temperature = temperature

    def request_body(
        self, system: Sequence[str], turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> JsonObject:
        body: JsonObject = {
            "model": self._model_id,
            "messages": _messages_to_wire(system, turns),
            "max_tokens": self._max_tokens,
            "temperature": self._temperature,
            "stream": False,
        }
        if tools:
            body["tools"] = [_tool_to_wire(t) for t in tools]
        return body

    async def converse(
        self, system: Sequence[str], turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> LlmReply:
        body = self.request_body(system, turns, tools)
        try:
            response = await asyncio.to_thread(self._send, body)
        except DeepSeekHttpError as exc:
            logger.warning("deepseek_error status=%d", exc.status)
            raise
        except LanguageModelError as exc:
            logger.warning("deepseek_error reason=%s", exc)
            raise
        return _reply_from_wire(response)

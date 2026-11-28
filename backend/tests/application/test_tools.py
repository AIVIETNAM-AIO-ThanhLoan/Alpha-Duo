import asyncio
import logging

import pytest

from app.application.tools import ToolResult, UnsupportedToolError, bind
from tests.application.fake_modules.echo.tool import EchoTool
from tests.fakes import seed_context


def _invoke(raw: dict[str, object]) -> ToolResult:
    return asyncio.run(bind(EchoTool()).invoke(seed_context("minh"), raw))


def test_valid_input_returns_output() -> None:
    assert _invoke({"text": "hi"}) == ToolResult(True, {"text": "hi"})


@pytest.mark.parametrize("raw", [{}, {"text": ""}, {"text": "hi", "userId": "lan"}])
def test_invalid_input_is_reported_to_the_ai(raw: dict[str, object]) -> None:
    result = _invoke(raw)

    assert not result.ok
    assert str(result.content["error"]).startswith("Invalid input")


def test_tool_error_is_reported_to_the_ai() -> None:
    assert _invoke({"text": "unavailable"}) == ToolResult(False, {"error": "data not available"})


def test_unexpected_error_is_not_swallowed() -> None:
    with pytest.raises(RuntimeError):
        _invoke({"text": "crash"})


def test_every_call_is_logged_without_content(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        _invoke({"text": "secret-9988776655"})

    assert "name=echo version=1.0.0 status=ok" in caplog.text
    assert "9988776655" not in caplog.text


def test_schema_comes_from_input_model() -> None:
    schema = bind(EchoTool()).input_schema

    assert schema["required"] == ["text"]


def test_money_tools_are_refused_until_confirmation_exists() -> None:
    class Transfer(EchoTool):
        risk = "money"

    with pytest.raises(UnsupportedToolError):
        bind(Transfer())

from datetime import date

import pytest
from pydantic import ValidationError

from app.config import BedrockSettings, DeepSeekSettings, Settings


@pytest.mark.parametrize(("raw", "expected"), [("2026-11-25", date(2026, 11, 25)), ("", None)])
def test_demo_today_is_read_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: date | None
) -> None:
    monkeypatch.setenv("DEMO_TODAY", raw)

    assert Settings(_env_file=None).demo_today == expected


def test_bedrock_settings_come_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BEDROCK_MODEL_ID", "from-env")
    monkeypatch.setenv("BEDROCK_REGION", "ap-southeast-1")

    settings = BedrockSettings()

    assert settings.model_id == "from-env"
    assert settings.region == "ap-southeast-1"
    assert settings.max_tokens == 800


def test_model_and_region_have_no_hard_coded_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)
    monkeypatch.delenv("BEDROCK_REGION", raising=False)

    with pytest.raises(ValidationError):
        BedrockSettings(_env_file=None)


def test_deepseek_is_the_default_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_PROVIDER", raising=False)

    assert Settings(_env_file=None).llm_provider == "deepseek"


def test_deepseek_settings_defaults_and_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-from-env")

    settings = DeepSeekSettings(_env_file=None)

    assert settings.model_id == "deepseek-chat"
    assert settings.api_key.get_secret_value() == "sk-from-env"
    assert "sk-from-env" not in repr(settings)
    assert settings.timeout_seconds < 22  # leaves room for the Bedrock fallback


def test_unknown_provider_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)

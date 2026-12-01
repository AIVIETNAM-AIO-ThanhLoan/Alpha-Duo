import pytest
from pydantic import SecretStr

from app.adapters.bedrock.converse import BedrockConverseModel
from app.adapters.model_factory import build_model
from app.application.fallback import FallbackModel
from app.config import BedrockSettings, DeepSeekSettings

BEDROCK = BedrockSettings(model_id="apac.amazon.nova-pro-v1:0", region="ap-southeast-1")


def test_deepseek_with_key_falls_back_to_bedrock() -> None:
    model = build_model("deepseek", BEDROCK, DeepSeekSettings(api_key=SecretStr("sk-x")))

    assert isinstance(model, FallbackModel)


def test_deepseek_without_key_uses_bedrock_only(caplog: pytest.LogCaptureFixture) -> None:
    model = build_model("deepseek", BEDROCK, DeepSeekSettings(_env_file=None))

    assert isinstance(model, BedrockConverseModel)
    assert "DEEPSEEK_API_KEY is empty" in caplog.text


def test_bedrock_provider_ignores_deepseek_key() -> None:
    model = build_model("bedrock", BEDROCK, DeepSeekSettings(api_key=SecretStr("sk-x")))

    assert isinstance(model, BedrockConverseModel)

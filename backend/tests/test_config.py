import pytest
from pydantic import ValidationError

from app.config import BedrockSettings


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

from datetime import date
from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _split(value: object) -> object:
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # NoDecode: these env vars are comma-separated strings, not JSON.
    allowed_origins: Annotated[list[str], NoDecode]
    enabled_tools: Annotated[list[str], NoDecode]
    table_name: str
    prompt_version: str = "v1"
    # Empty means "use the real date in Vietnam"; set YYYY-MM-DD only to pin a demo day.
    demo_today: date | None = None
    log_level: str = "INFO"

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        value = _split(value)
        if isinstance(value, list) and "*" in value:
            raise ValueError("ALLOWED_ORIGINS must list exact origins, not '*'")
        return value

    @field_validator("enabled_tools", mode="before")
    @classmethod
    def _split_tools(cls, value: object) -> object:
        return _split(value)

    @field_validator("demo_today", mode="before")
    @classmethod
    def _empty_is_none(cls, value: object) -> object:
        return None if value == "" else value


class BedrockSettings(BaseSettings):
    """BEDROCK_MODEL_ID, BEDROCK_REGION, BEDROCK_MAX_TOKENS. Read only when the model is built."""

    model_config = SettingsConfigDict(env_prefix="BEDROCK_", env_file=".env", extra="ignore")

    model_id: str
    region: str
    max_tokens: int = 800


@lru_cache
def get_settings() -> Settings:
    return Settings()

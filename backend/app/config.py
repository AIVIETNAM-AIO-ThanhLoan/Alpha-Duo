from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # NoDecode: the env var is a comma-separated string, not JSON.
    allowed_origins: Annotated[list[str], NoDecode]
    log_level: str = "INFO"

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            value = [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, list) and "*" in value:
            raise ValueError("ALLOWED_ORIGINS must list exact origins, not '*'")
        return value


class BedrockSettings(BaseSettings):
    """BEDROCK_MODEL_ID, BEDROCK_REGION, BEDROCK_MAX_TOKENS. Read only when the model is built."""

    model_config = SettingsConfigDict(env_prefix="BEDROCK_", env_file=".env", extra="ignore")

    model_id: str
    region: str
    max_tokens: int = 800


@lru_cache
def get_settings() -> Settings:
    return Settings()

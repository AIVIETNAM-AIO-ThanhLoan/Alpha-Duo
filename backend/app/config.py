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


@lru_cache
def get_settings() -> Settings:
    return Settings()

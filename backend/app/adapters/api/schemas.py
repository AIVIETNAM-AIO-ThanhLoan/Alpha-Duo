from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_MESSAGES = 50
MAX_CONTENT_CHARS = 4_000
# Frontend sends a JPEG resized to <= 1024px as a data URL; Lambda caps payloads at 6 MB.
MAX_IMAGE_CHARS = 3_000_000


class ChatMessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=MAX_CONTENT_CHARS)


class ChatRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: str = Field(alias="userId", min_length=1, max_length=100)
    messages: list[ChatMessageIn] = Field(min_length=1, max_length=MAX_MESSAGES)
    image: str | None = Field(default=None, max_length=MAX_IMAGE_CHARS)


class ChatResponse(BaseModel):
    reply: str

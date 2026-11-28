from typing import Annotated
from uuid import UUID

from pydantic import UUID4, BaseModel, ConfigDict, StringConstraints
from pydantic.alias_generators import to_camel

MAX_MESSAGE_CHARS = 1_000
MAX_ID_CHARS = 64

# Unknown ids must reach the handler (404 per contract), so only the length is checked here.
Identifier = Annotated[str, StringConstraints(min_length=1, max_length=MAX_ID_CHARS)]
MessageText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_CHARS)
]


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, validate_by_name=True, validate_by_alias=True
    )


class ChatRequest(ApiModel):
    user_id: Identifier
    conversation_id: Identifier | None = None
    message: MessageText
    request_id: UUID4
    serious: bool = False


class ChatResponse(ApiModel):
    reply: str
    conversation_id: str
    request_id: UUID

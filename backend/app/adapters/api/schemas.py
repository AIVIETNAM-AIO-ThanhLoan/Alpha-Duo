from datetime import date
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import UUID4, BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel

from app.application.tools import ChallengeDraft, ReminderSuggestion, Suggestion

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


class SuggestedReminderOut(ApiModel):
    """A reminder the assistant proposes. Nothing is saved until the user confirms it and
    the app calls POST /users/{userId}/reminders with these values."""

    name: str
    amount: int = Field(description="Whole dong.")
    due_date: date
    kind: Literal["pay", "collect"]

    @classmethod
    def of(cls, s: Suggestion | None) -> Self | None:
        if not isinstance(s, ReminderSuggestion):
            return None
        return cls(name=s.name, amount=s.amount, due_date=s.due_date, kind=s.kind.value)


class SuggestedChallengeOut(ApiModel):
    """A savings challenge the assistant proposes. Nothing is saved until the user taps
    "Bắt đầu" and the app calls POST /users/{userId}/challenge."""

    title: str
    keyword: str
    target_days: int | None = Field(description="null: open-ended streak.")
    daily_amount: int = Field(description="Whole dong.")
    saved_if_complete: int | None = Field(description="Whole dong; null if open-ended.")

    @classmethod
    def of(cls, s: Suggestion | None) -> Self | None:
        if not isinstance(s, ChallengeDraft):
            return None
        return cls(
            title=s.title,
            keyword=s.keyword,
            target_days=s.target_days,
            daily_amount=s.daily_amount,
            saved_if_complete=s.saved_if_complete,
        )


class ChatResponse(ApiModel):
    reply: str
    conversation_id: str
    request_id: UUID
    suggested_reminder: SuggestedReminderOut | None = None
    suggested_challenge: SuggestedChallengeOut | None = None

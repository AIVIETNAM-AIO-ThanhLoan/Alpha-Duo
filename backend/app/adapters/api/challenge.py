from datetime import date
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends, Path, Request
from pydantic import UUID4, ConfigDict, Field, StringConstraints, model_validator

from app.adapters.api.schemas import MAX_ID_CHARS, ApiModel
from app.application.challenges import ChallengeService, ChallengeView, Phase
from app.domain.challenge import MAX_DAILY, MAX_DAYS, MIN_DAILY, MIN_DAYS

router = APIRouter()

# The picker shows two of the user's habits plus a free-text box.
SUGGESTION_COUNT = 2

PathId = Annotated[str, Path(min_length=1, max_length=MAX_ID_CHARS)]
Keyword = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[^\x00-\x1f\x7f]+$"
    ),
    Field(description="What the user gives up, e.g. 'trà sữa'. User text: data only."),
]


class DayOut(ApiModel):
    date: date
    result: Literal["kept", "rescued", "missed", "pending", "upcoming"]
    amount: int = Field(description="Saved that day (dong): dailyAmount if kept or rescued.")


class ChallengeOut(ApiModel):
    challenge_id: str
    title: str
    keyword: str
    daily_amount: int
    target_days: int | None = Field(description="null: open-ended streak, counts until stopped.")
    start_date: date
    end_date: date | None
    phase: Phase
    streak: int
    best_streak: int
    held_days: int
    saved_so_far: int
    saved_if_complete: int | None = Field(description="null for an open-ended streak.")
    days_left: int | None = Field(description="null for an open-ended or finished challenge.")
    today_status: Literal["kept", "missed", "pending"]
    rescues_left: int
    can_rescue_yesterday: bool
    days: list[DayOut]
    message: str | None = Field(default=None, description="Short cheer after a check-in.")

    @classmethod
    def of(cls, v: ChallengeView) -> Self:
        c = v.challenge
        return cls(
            challenge_id=c.challenge_id,
            title=c.title,
            keyword=c.keyword,
            daily_amount=c.daily_amount,
            target_days=c.target_days,
            start_date=c.start_date,
            end_date=c.end_date,
            phase=v.phase,
            streak=v.streak,
            best_streak=v.best_streak,
            held_days=v.held_days,
            saved_so_far=v.saved_so_far,
            saved_if_complete=v.saved_if_complete,
            days_left=v.days_left,
            today_status=v.today_status,
            rescues_left=c.rescues_left,
            can_rescue_yesterday=v.can_rescue_yesterday,
            days=[DayOut(date=d.day, result=d.state.value, amount=d.amount) for d in v.days],
            message=v.message,
        )


class CurrentOut(ApiModel):
    challenge: ChallengeOut | None


class _WriteRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID4


class CreateChallengeRequest(_WriteRequest):
    keyword: Keyword
    target_days: int | None = Field(
        default=None,
        strict=True,
        ge=MIN_DAYS,
        le=MAX_DAYS,
        description="Leave out for an open-ended streak.",
    )
    daily_amount: int | None = Field(
        default=None,
        strict=True,
        ge=MIN_DAILY,
        le=MAX_DAILY,
        description="Whole dong. Leave out to use the user's own average; 400 AMOUNT_NEEDED "
        "when there is none.",
    )


class SuggestionOut(ApiModel):
    keyword: str
    daily_amount: int = Field(description="Average spend per day that had one (dong).")


class SuggestionsOut(ApiModel):
    items: list[SuggestionOut]


class CheckinRequest(_WriteRequest):
    result: Literal["kept", "missed"]
    rescue: bool = False
    day: Literal["today", "yesterday"] = "today"

    @model_validator(mode="after")
    def _yesterday_is_only_a_rescue(self) -> Self:
        if self.day == "yesterday" and not (self.result == "missed" and self.rescue):
            raise ValueError("yesterday can only be rescued")
        return self


class StopRequest(_WriteRequest):
    pass


def get_service(request: Request) -> ChallengeService:
    service = request.app.state.challenge_service
    if not isinstance(service, ChallengeService):
        raise RuntimeError("challenge service is not configured")
    return service


Service = Annotated[ChallengeService, Depends(get_service)]


@router.get("/users/{user_id}/challenge")
async def current_challenge(user_id: PathId, service: Service) -> CurrentOut:
    view = await service.current(user_id)
    return CurrentOut(challenge=ChallengeOut.of(view) if view else None)


@router.get("/users/{user_id}/challenge/suggestions")
async def suggestions(user_id: PathId, service: Service) -> SuggestionsOut:
    items = await service.suggestions(user_id, SUGGESTION_COUNT)
    return SuggestionsOut(
        items=[SuggestionOut(keyword=i.keyword, daily_amount=i.daily_amount) for i in items]
    )


@router.post("/users/{user_id}/challenge", status_code=201)
async def create_challenge(
    user_id: PathId, body: CreateChallengeRequest, service: Service
) -> ChallengeOut:
    view = await service.create(
        user_id, str(body.request_id), body.keyword, body.target_days, body.daily_amount
    )
    return ChallengeOut.of(view)


@router.post("/users/{user_id}/challenge/checkin")
async def checkin(user_id: PathId, body: CheckinRequest, service: Service) -> ChallengeOut:
    view = await service.checkin(
        user_id,
        str(body.request_id),
        body.result,
        rescue=body.rescue,
        yesterday=body.day == "yesterday",
    )
    return ChallengeOut.of(view)


@router.post("/users/{user_id}/challenge/stop")
async def stop(user_id: PathId, body: StopRequest, service: Service) -> CurrentOut:
    await service.stop(user_id, str(body.request_id))
    return CurrentOut(challenge=None)

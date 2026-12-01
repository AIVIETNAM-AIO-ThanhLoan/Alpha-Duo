from datetime import date, datetime
from typing import Annotated, Self

from fastapi import APIRouter, Depends, Path, Request

from app.adapters.api.schemas import MAX_ID_CHARS, ApiModel
from app.application.summary import SummaryService
from app.domain.forecast import DayBalance

router = APIRouter()


class DueItemOut(ApiModel):
    name: str
    amount: int


class ForecastPointOut(ApiModel):
    date: date
    balance: int
    due_items: list[DueItemOut]

    @classmethod
    def of(cls, d: DayBalance) -> Self:
        return cls(
            date=d.day,
            balance=d.balance,
            due_items=[DueItemOut(name=e.name, amount=e.amount) for e in d.due],
        )


class SummaryResponse(ApiModel):
    user_id: str
    display_name: str
    balance: int
    spent_this_month: int
    payday: int
    next_payday: date
    days_to_payday: int
    broke_date: date | None
    shortfall_at_payday: int
    points: list[ForecastPointOut]
    fixed_before_payday: int
    safe_daily_spend: int
    short_even_if_no_spending: int
    spent_today: int
    left_today: int
    overspent_today: int
    as_of: datetime


def get_summary_service(request: Request) -> SummaryService:
    service = request.app.state.summary_service
    if not isinstance(service, SummaryService):
        raise RuntimeError("summary service is not configured")
    return service


@router.get("/users/{user_id}/summary")
async def summary(
    user_id: Annotated[str, Path(min_length=1, max_length=MAX_ID_CHARS)],
    service: Annotated[SummaryService, Depends(get_summary_service)],
) -> SummaryResponse:
    s = await service.summary(user_id)
    return SummaryResponse(
        user_id=s.user_id,
        display_name=s.display_name,
        balance=s.balance,
        spent_this_month=s.spent_this_month,
        payday=s.payday,
        next_payday=s.next_payday,
        days_to_payday=s.days_to_payday,
        broke_date=s.broke_date,
        shortfall_at_payday=s.shortfall_at_payday,
        points=[ForecastPointOut.of(d) for d in s.days],
        fixed_before_payday=s.allowance.fixed_before_payday,
        safe_daily_spend=s.allowance.safe_daily_spend,
        short_even_if_no_spending=s.allowance.short_even_if_no_spending,
        spent_today=s.today.spent_today,
        left_today=s.today.left_today,
        overspent_today=s.today.overspent_today,
        as_of=s.as_of,
    )

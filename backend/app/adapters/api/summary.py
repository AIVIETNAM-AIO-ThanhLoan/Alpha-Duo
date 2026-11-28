from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request

from app.adapters.api.schemas import MAX_ID_CHARS, ApiModel
from app.application.summary import SummaryService

router = APIRouter()


class SummaryResponse(ApiModel):
    user_id: str
    display_name: str
    balance: int
    spent_this_month: int
    payday: int
    next_payday: date
    days_to_payday: int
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
        as_of=s.as_of,
    )

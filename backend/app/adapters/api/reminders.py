from datetime import date, datetime
from typing import Annotated, Self

from fastapi import APIRouter, Depends, Path, Request

from app.adapters.api.schemas import MAX_ID_CHARS, ApiModel
from app.application.reminders import ReminderService
from app.domain.schedule import DuePayment

router = APIRouter()


class PaymentOut(ApiModel):
    recur_id: str
    name: str
    due_date: date
    amount: int

    @classmethod
    def of(cls, p: DuePayment) -> Self:
        return cls(recur_id=p.recur_id, name=p.name, due_date=p.due_date, amount=p.amount)


class RemindersResponse(ApiModel):
    user_id: str
    as_of: datetime
    overdue: list[PaymentOut]
    upcoming: list[PaymentOut]
    upcoming_total: int


def get_reminder_service(request: Request) -> ReminderService:
    service = request.app.state.reminder_service
    if not isinstance(service, ReminderService):
        raise RuntimeError("reminder service is not configured")
    return service


@router.get("/users/{user_id}/reminders")
async def reminders(
    user_id: Annotated[str, Path(min_length=1, max_length=MAX_ID_CHARS)],
    service: Annotated[ReminderService, Depends(get_reminder_service)],
) -> RemindersResponse:
    card = await service.card(user_id)
    return RemindersResponse(
        user_id=card.user_id,
        as_of=card.as_of,
        overdue=[PaymentOut.of(p) for p in card.overdue],
        upcoming=[PaymentOut.of(p) for p in card.upcoming],
        upcoming_total=card.upcoming_total,
    )

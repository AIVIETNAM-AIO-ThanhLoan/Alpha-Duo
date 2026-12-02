from datetime import date, datetime
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends, Path, Request
from pydantic import Field, SerializerFunctionWrapHandler, model_serializer

from app.adapters.api.schemas import MAX_ID_CHARS, ApiModel
from app.application.reminders import ReminderService
from app.domain.models import ExpenseKind
from app.domain.schedule import DuePayment

router = APIRouter()


class PaymentOut(ApiModel):
    recur_id: str
    name: str
    due_date: date
    amount: int
    # Only sent for money friends owe the user, so payments keep their original shape.
    kind: Literal["collect"] | None = Field(
        default=None, description="'collect': friends owe the user this; not a cost."
    )

    @model_serializer(mode="wrap")
    def _omit_pay_kind(self, handler: SerializerFunctionWrapHandler) -> dict[str, object]:
        data: dict[str, object] = handler(self)
        if self.kind is None:
            data.pop("kind", None)
        return data

    @classmethod
    def of(cls, p: DuePayment) -> Self:
        return cls(
            recur_id=p.recur_id,
            name=p.name,
            due_date=p.due_date,
            amount=p.amount,
            kind="collect" if p.kind is ExpenseKind.COLLECT else None,
        )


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

import asyncio
from dataclasses import dataclass

from app.application.tools import ToolContext
from app.domain.models import RecurringExpense, Reminder
from app.domain.schedule import DuePayment, monthly_fixed_total, overdue, upcoming


@dataclass(frozen=True, slots=True)
class Overview:
    active: list[RecurringExpense]
    upcoming: list[DuePayment]
    overdue: list[DuePayment]
    monthly_total: int


def _as_payment(reminder: Reminder, names: dict[str, str]) -> DuePayment:
    name = names.get(reminder.recur_id, reminder.recur_id)
    return DuePayment(reminder.recur_id, name, reminder.due_date, reminder.amount)


async def load_overview(ctx: ToolContext) -> Overview:
    expenses, reminders = await asyncio.gather(
        ctx.finance.list_recurring(), ctx.finance.list_reminders()
    )
    active = [e for e in expenses if e.active]
    names = {e.recur_id: e.name for e in expenses}
    return Overview(
        active=active,
        upcoming=upcoming(active, ctx.today),
        overdue=[_as_payment(r, names) for r in overdue(reminders, ctx.today)],
        monthly_total=monthly_fixed_total(active),
    )

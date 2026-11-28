import asyncio
from dataclasses import dataclass

from app.application.tools import ToolContext
from app.domain.models import RecurringExpense
from app.domain.schedule import DuePayment, monthly_fixed_total, overdue_payments, upcoming


@dataclass(frozen=True, slots=True)
class Overview:
    active: list[RecurringExpense]
    upcoming: list[DuePayment]
    overdue: list[DuePayment]
    monthly_total: int


async def load_overview(ctx: ToolContext) -> Overview:
    expenses, reminders = await asyncio.gather(
        ctx.finance.list_recurring(), ctx.finance.list_reminders()
    )
    active = [e for e in expenses if e.active]
    return Overview(
        active=active,
        upcoming=upcoming(active, ctx.today),
        overdue=overdue_payments(reminders, expenses, ctx.today),
        monthly_total=monthly_fixed_total(active),
    )

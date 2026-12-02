import asyncio
from dataclasses import dataclass

from app.application.tools import ToolContext
from app.domain.models import ExpenseKind, RecurringExpense
from app.domain.schedule import (
    DuePayment,
    monthly_fixed_total,
    overdue_payments,
    payable,
    upcoming,
)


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
    # This tool lists what the user must pay; money friends owe them is not part of it.
    active = [e for e in payable(expenses) if e.active]
    late = overdue_payments(reminders, expenses, ctx.today)
    return Overview(
        active=active,
        upcoming=upcoming(active, ctx.today),
        overdue=[p for p in late if p.kind is ExpenseKind.PAY],
        monthly_total=monthly_fixed_total(active),
    )

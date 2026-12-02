from app.application.tools import ToolContext
from app.modules.runway.categories import PRIORITY
from app.modules.spending_breakdown.breakdown import (
    Breakdown,
    comparison_periods,
    spending_breakdown,
)


async def load_breakdown(ctx: ToolContext) -> Breakdown:
    _, previous = comparison_periods(ctx.today)
    transactions = await ctx.finance.list_transactions(previous.start, ctx.today)
    return spending_breakdown(transactions, ctx.today, PRIORITY)

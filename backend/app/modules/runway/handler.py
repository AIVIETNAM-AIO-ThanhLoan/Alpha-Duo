import asyncio
from dataclasses import dataclass
from datetime import timedelta

from app.application.tools import ToolContext
from app.domain.forecast import (
    VARIABLE_WINDOW_DAYS,
    CategoryTotal,
    RunwayForecast,
    forecast_runway,
    top_variable_category,
)
from app.modules.runway.categories import PRIORITY


@dataclass(frozen=True, slots=True)
class RunwayResult:
    forecast: RunwayForecast
    top_category: CategoryTotal | None


async def load_forecast(ctx: ToolContext) -> RunwayResult:
    # The window must cover both the 28-day average and the 1st of the month.
    start = min(ctx.today - timedelta(days=VARIABLE_WINDOW_DAYS), ctx.today.replace(day=1))
    profile, expenses, transactions = await asyncio.gather(
        ctx.finance.get_profile(),
        ctx.finance.list_recurring(),
        ctx.finance.list_transactions(start, ctx.today),
    )
    return RunwayResult(
        forecast=forecast_runway(profile, expenses, transactions, ctx.today),
        top_category=top_variable_category(transactions, ctx.today, PRIORITY),
    )

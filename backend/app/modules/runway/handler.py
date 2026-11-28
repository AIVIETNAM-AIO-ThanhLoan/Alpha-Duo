import asyncio
from dataclasses import dataclass

from app.application.tools import ToolContext
from app.domain.forecast import (
    CategoryTotal,
    RunwayForecast,
    forecast_runway,
    forecast_window_start,
    top_variable_category,
)
from app.modules.runway.categories import PRIORITY


@dataclass(frozen=True, slots=True)
class RunwayResult:
    forecast: RunwayForecast
    top_category: CategoryTotal | None


async def load_forecast(ctx: ToolContext) -> RunwayResult:
    profile, expenses, transactions = await asyncio.gather(
        ctx.finance.get_profile(),
        ctx.finance.list_recurring(),
        ctx.finance.list_transactions(forecast_window_start(ctx.today), ctx.today),
    )
    return RunwayResult(
        forecast=forecast_runway(profile, expenses, transactions, ctx.today),
        top_category=top_variable_category(transactions, ctx.today, PRIORITY),
    )

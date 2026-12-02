import asyncio
from dataclasses import dataclass

from app.application.tools import ToolContext
from app.domain.forecast import (
    CategoryTotal,
    RunwayForecast,
    SpendingAllowance,
    TodayAllowance,
    forecast_runway,
    forecast_window_start,
    spending_allowance,
    spent_today,
    today_allowance,
    top_variable_category,
)
from app.modules.runway.categories import PRIORITY


@dataclass(frozen=True, slots=True)
class RunwayResult:
    forecast: RunwayForecast
    top_category: CategoryTotal | None
    # Same numbers as the summary card (GET /summary), so chat and card agree.
    allowance: SpendingAllowance
    today: TodayAllowance


async def load_forecast(ctx: ToolContext, daily_spend: int | None = None) -> RunwayResult:
    profile, expenses, transactions = await asyncio.gather(
        ctx.finance.get_profile(),
        ctx.finance.list_recurring(),
        ctx.finance.list_transactions(forecast_window_start(ctx.today), ctx.today),
    )
    forecast = forecast_runway(profile, expenses, transactions, ctx.today, daily_spend)
    allowance = spending_allowance(forecast)
    return RunwayResult(
        forecast=forecast,
        top_category=top_variable_category(transactions, ctx.today, PRIORITY),
        allowance=allowance,
        today=today_allowance(allowance.safe_daily_spend, spent_today(transactions, ctx.today)),
    )

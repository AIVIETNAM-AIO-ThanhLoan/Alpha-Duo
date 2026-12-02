import asyncio
from dataclasses import dataclass, replace

from app.application.tools import ToolContext
from app.domain.forecast import (
    RunwayForecast,
    SpendingAllowance,
    TodayAllowance,
    forecast_runway,
    forecast_window_start,
    spending_allowance,
    spent_today,
    today_allowance,
)


@dataclass(frozen=True, slots=True)
class PurchaseCheck:
    price: int
    before: RunwayForecast
    after: RunwayForecast
    allowance_after: SpendingAllowance
    today_after: TodayAllowance

    @property
    def can_pay_now(self) -> bool:
        return self.price <= self.before.balance


async def check_purchase(ctx: ToolContext, price: int) -> PurchaseCheck:
    """Run the runway forecast twice: as things are, and as if `price` left the balance today.

    Nothing is bought or recorded; the purchase only exists inside this forecast.
    """
    profile, expenses, transactions = await asyncio.gather(
        ctx.finance.get_profile(),
        ctx.finance.list_recurring(),
        ctx.finance.list_transactions(forecast_window_start(ctx.today), ctx.today),
    )
    before = forecast_runway(profile, expenses, transactions, ctx.today)
    bought = replace(profile, balance=profile.balance - price)
    after = forecast_runway(bought, expenses, transactions, ctx.today)
    allowance = spending_allowance(after)
    return PurchaseCheck(
        price=price,
        before=before,
        after=after,
        allowance_after=allowance,
        today_after=today_allowance(
            allowance.safe_daily_spend, spent_today(transactions, ctx.today)
        ),
    )

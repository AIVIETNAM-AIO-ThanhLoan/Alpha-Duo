from dataclasses import dataclass
from datetime import date

from app.application.tools import ToolContext
from app.modules.runway.handler import load_forecast
from app.modules.savings_goal.plan import SavingsPlan, plan_savings


@dataclass(frozen=True, slots=True)
class GoalResult:
    plan: SavingsPlan
    lasts_until_payday: bool
    next_payday: date
    run_out_date: date | None


async def load_plan(ctx: ToolContext, amount: int, deadline: date) -> GoalResult:
    forecast = (await load_forecast(ctx)).forecast
    plan = plan_savings(amount, deadline, ctx.today, forecast.daily_variable, forecast.enough)
    return GoalResult(plan, forecast.enough, forecast.next_payday, forecast.run_out_date)

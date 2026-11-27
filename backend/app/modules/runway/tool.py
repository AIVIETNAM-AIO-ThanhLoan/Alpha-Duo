from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.application.tools import Risk, ToolContext
from app.domain.forecast import RunwayForecast
from app.modules.runway.handler import load_forecast


class RunwayInput(BaseModel):
    """No arguments: every number comes from the user's own account."""

    model_config = ConfigDict(extra="forbid")


class RunwayOutput(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    balance: int
    daily_variable: int
    next_payday: date
    days_to_payday: int
    enough: bool
    run_out_date: date | None
    days_before_payday: int | None
    shortfall_at_payday: int
    spent_this_month: int

    @classmethod
    def from_forecast(cls, f: RunwayForecast) -> Self:
        return cls(
            balance=f.balance,
            daily_variable=f.daily_variable,
            next_payday=f.next_payday,
            days_to_payday=f.days_to_payday,
            enough=f.enough,
            run_out_date=f.run_out_date,
            days_before_payday=f.days_before_payday,
            shortfall_at_payday=f.shortfall_at_payday,
            spent_this_month=f.spent_this_month,
        )


class RunwayTool:
    name: str = "runway"
    version: str = "1.0.0"
    description: str = (
        "Forecast whether the user's money lasts until the next payday. Call it for questions "
        "about the current balance, having enough money until payday, when money runs out, "
        "how much is left or missing at payday, days until payday, or how much was spent "
        "this month. Takes no arguments: data always comes from the user's own account, so "
        "never pass numbers from the conversation. Amounts are whole dong (VND). "
        "shortfallAtPayday is the balance at the end of payday before salary arrives; a "
        "negative value means the user is short by that amount. runOutDate is null when "
        "the money lasts. daysBeforePayday is how many days before payday the money runs out."
    )
    input_model: type[RunwayInput] = RunwayInput
    output_model: type[RunwayOutput] = RunwayOutput
    risk: Risk = "read"

    async def run(self, ctx: ToolContext, data: RunwayInput) -> RunwayOutput:
        return RunwayOutput.from_forecast(await load_forecast(ctx))


TOOL = RunwayTool()

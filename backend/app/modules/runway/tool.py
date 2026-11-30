from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.application.tools import Risk, ToolContext
from app.domain.forecast import CategoryTotal
from app.modules.runway.categories import label_for
from app.modules.runway.handler import RunwayResult, load_forecast
from app.modules.runway.labels import broke_label, payday_label, shortfall_label


class RunwayInput(BaseModel):
    """No arguments: every number comes from the user's own account."""

    model_config = ConfigDict(extra="forbid")


class TopSpendingCategory(BaseModel):
    category: str
    label: str
    amount: int

    @classmethod
    def from_total(cls, t: CategoryTotal | None) -> Self | None:
        return cls(category=t.category, label=label_for(t.category), amount=t.amount) if t else None


class RunwayOutput(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    today: date
    balance: int
    daily_variable: int
    next_payday: date
    days_to_payday: int
    enough: bool
    broke_date: date | None
    days_until_broke: int
    shortfall_days_before_payday: int | None
    shortfall_at_payday: int
    spent_this_month: int
    top_spending_category: TopSpendingCategory | None
    payday_label: str = Field(
        description="Vietnamese sentence: days until payday and its date (dd/mm). Copy verbatim."
    )
    broke_label: str = Field(
        description="Vietnamese sentence: when the money runs out, or that it lasts until "
        "payday. Copy verbatim."
    )
    shortfall_label: str = Field(
        description="Vietnamese sentence: days without money and total missing in dong, or "
        "what is left at payday. Copy verbatim."
    )

    @classmethod
    def from_result(cls, today: date, result: RunwayResult) -> Self:
        f = result.forecast
        return cls(
            today=today,
            balance=f.balance,
            daily_variable=f.daily_variable,
            next_payday=f.next_payday,
            days_to_payday=f.days_to_payday,
            enough=f.enough,
            broke_date=f.run_out_date,
            days_until_broke=f.days_until_broke,
            shortfall_days_before_payday=f.days_before_payday,
            shortfall_at_payday=f.shortfall_at_payday,
            spent_this_month=f.spent_this_month,
            top_spending_category=TopSpendingCategory.from_total(result.top_category),
            payday_label=payday_label(f),
            broke_label=broke_label(f, today),
            shortfall_label=shortfall_label(f, today),
        )


class RunwayTool:
    name: str = "runway"
    version: str = "2.1.0"
    description: str = (
        "Forecast whether the user's money lasts until the next payday. Call it for questions "
        "about the current balance, having enough money until payday, when money runs out, "
        "how much is left or missing at payday, days until payday, or how much was spent "
        "this month. Takes no arguments: data always comes from the user's own account, so "
        "never pass numbers from the conversation. Amounts are whole dong (VND). "
        "Every day count is already computed; never subtract dates yourself. "
        "When you state a number of days, the payday, the run-out date or the amount missing "
        "or left at payday, copy the matching label word for word, pick only the labels the "
        "question needs, and change nothing except adding ** around an amount: "
        "paydayLabel for 'how many days until payday'; brokeLabel for 'when do I run out'; "
        "shortfallLabel for how long and how much is missing, or how much is left. "
        "Dates are dd/mm: 05/12 là một ngày trong lịch, không phải 5 ngày. Never turn a date "
        "into a number of days. For other amounts (balance, spentThisMonth) copy the field. "
        "today: the date all fields are computed for; use it, not your own idea of the date. "
        "daysToPayday: days from today until nextPayday. "
        "brokeDate: the day the money runs out, or null if it lasts until payday. "
        "daysUntilBroke: days from today until brokeDate (use this for 'how many days until "
        "I run out'); 0 means the money lasts and brokeDate is null. "
        "shortfallDaysBeforePayday: how many days the user is without money before payday "
        "(brokeDate to nextPayday), or null; it is NOT the days until running out. "
        "shortfallAtPayday: balance at the end of payday before salary arrives; a negative "
        "value means the user is short by that amount. "
        "topSpendingCategory is where most non-fixed spending went in the last 28 days "
        "(use its Vietnamese label when suggesting what to cut); null if there was none."
    )
    input_model: type[RunwayInput] = RunwayInput
    output_model: type[RunwayOutput] = RunwayOutput
    risk: Risk = "read"

    async def run(self, ctx: ToolContext, data: RunwayInput) -> RunwayOutput:
        return RunwayOutput.from_result(ctx.today, await load_forecast(ctx))


TOOL = RunwayTool()

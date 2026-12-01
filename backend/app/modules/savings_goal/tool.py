from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

from app.application.tools import Risk, ToolContext, ToolError
from app.modules.savings_goal.deadline import DeadlineError, EndOf, resolve_deadline
from app.modules.savings_goal.handler import GoalResult, load_plan
from app.modules.savings_goal.labels import payday_warning, plan_label, suggestion_label
from app.modules.savings_goal.plan import GoalStatus

MAX_GOAL = 10_000_000_000


class SavingsGoalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, validate_by_name=True)

    amount: int = Field(
        le=MAX_GOAL,
        description="Sum the user wants to put aside, whole dong (VND). '2 triệu' = 2000000, "
        "'500k' = 500000. Pass what the user said even if it is 0 or negative.",
    )
    deadline: str | None = Field(
        default=None,
        max_length=10,
        description="A calendar date the user named, written as they said it: 'dd/mm' "
        "(e.g. '31/12'; code picks the next one after today), 'dd/mm/yyyy' or YYYY-MM-DD. "
        "Default null. Give exactly one of deadline, withinDays, byEndOf.",
    )
    within_days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
        description="Days from today, for 'trong 30 ngày', '2 tuần nữa' (14), '3 tháng nữa' "
        "(90). Default null.",
    )
    by_end_of: EndOf | None = Field(
        default=None,
        description="this_month for 'cuối tháng này', next_month for 'cuối tháng sau', "
        "this_year for 'cuối năm'. Default null.",
    )
    purpose: str | None = Field(
        default=None,
        max_length=60,
        description="What the saving is for, in the user's words (e.g. 'mua quà Tết'). "
        "Optional, default null; never used in any calculation.",
    )

    @model_validator(mode="after")
    def _one_deadline(self) -> Self:
        given = [self.deadline, self.within_days, self.by_end_of]
        if sum(v is not None for v in given) != 1:
            raise ValueError("give exactly one of deadline, withinDays, byEndOf")
        return self


class SavingsGoalOutput(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    today: date
    status: GoalStatus = Field(
        description="feasible, hard, unrealistic, invalid_amount, deadline_passed, or "
        "no_spending_data."
    )
    amount: int = Field(description="Goal in whole dong.")
    deadline: date
    purpose: str | None
    days_left: int = Field(description="Days from today until the deadline.")
    daily_variable: int = Field(description="Current non-fixed spending per day, dong.")
    daily_cut: int = Field(description="Spend this much less each day, dong; 0 if no plan.")
    cut_percent: int = Field(description="dailyCut as % of dailyVariable.")
    max_daily_spend: int = Field(description="Most to spend per day to reach the goal, dong.")
    lasts_until_payday: bool = Field(description="False when money runs out before payday.")
    plan_label: str = Field(description="Vietnamese sentence: the plan and verdict. Copy.")
    suggestion_label: str | None = Field(
        description="Vietnamese sentence: a later deadline or a smaller sum, or null. Copy."
    )
    payday_warning: str | None = Field(
        description="Vietnamese sentence when money runs out before payday, or null. Copy."
    )

    @classmethod
    def build(cls, today: date, purpose: str | None, r: GoalResult) -> Self:
        p = r.plan
        return cls(
            today=today,
            status=p.status,
            amount=p.amount,
            deadline=p.deadline,
            purpose=purpose,
            days_left=p.days_left,
            daily_variable=p.daily_variable,
            daily_cut=p.daily_cut,
            cut_percent=p.cut_percent,
            max_daily_spend=p.max_daily_spend,
            lasts_until_payday=r.lasts_until_payday,
            plan_label=plan_label(p, today),
            suggestion_label=suggestion_label(p, today),
            payday_warning=payday_warning(r.run_out_date, r.next_payday, today),
        )


class SavingsGoalTool:
    name: str = "savings_goal"
    version: str = "1.0.0"
    description: str = (
        "Plan putting aside a sum of money by a date: how much less to spend each day and "
        "whether that is realistic. Call it when the user wants to save, để dành, tiết kiệm, "
        "gom tiền a specific amount before a date (e.g. 'muốn để dành 2 triệu trước Tết'). "
        "If the amount or the deadline is missing, ask for it instead of guessing. "
        "Do NOT call it for: how long the money lasts, enough until payday or when it runs "
        "out (use runway); fixed bills (use recurring_expenses); where the money went "
        "(use spending_breakdown). This only computes; it saves nothing. Every number is "
        "already computed from the user's own account: copy planLabel, then suggestionLabel "
        "and paydayWarning when not null, word for word, changing nothing except adding ** "
        "around an amount. Never compute amounts, percentages or dates yourself. "
        "A non-null paydayWarning means the money runs out before payday: always include "
        "it, and answer seriously, with no emoji and no jokes."
    )
    input_model: type[SavingsGoalInput] = SavingsGoalInput
    output_model: type[SavingsGoalOutput] = SavingsGoalOutput
    risk: Risk = "read"

    async def run(self, ctx: ToolContext, data: SavingsGoalInput) -> SavingsGoalOutput:
        try:
            deadline = resolve_deadline(ctx.today, data.deadline, data.within_days, data.by_end_of)
        except DeadlineError as exc:
            raise ToolError(str(exc)) from exc
        result = await load_plan(ctx, data.amount, deadline)
        return SavingsGoalOutput.build(ctx.today, data.purpose, result)


TOOL = SavingsGoalTool()

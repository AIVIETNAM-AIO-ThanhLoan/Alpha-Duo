from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.application.tools import Risk, ToolContext
from app.modules.runway.categories import label_for
from app.modules.spending_breakdown.breakdown import Breakdown, CategoryChange
from app.modules.spending_breakdown.handler import load_breakdown
from app.modules.spending_breakdown.labels import (
    category_line,
    increase_label,
    new_categories_label,
    top_label,
    total_label,
)


class _CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class SpendingBreakdownInput(BaseModel):
    """No arguments: the transactions always come from the user's own account."""

    model_config = ConfigDict(extra="forbid")


class CategorySpending(_CamelModel):
    category: str = Field(description="Category code, e.g. food, shopping.")
    label: str = Field(description="Vietnamese category name to show the user.")
    amount: int = Field(description="Spent this month through today, whole dong.")
    previous_amount: int = Field(description="Spent in the same days of last month, dong.")
    change_percent: int | None = Field(
        description="Change against last month in percent; null when last month was 0."
    )
    line: str = Field(description="Vietnamese sentence for this category. Copy verbatim.")

    @classmethod
    def from_change(cls, c: CategoryChange) -> Self:
        return cls(
            category=c.category,
            label=label_for(c.category),
            amount=c.amount,
            previous_amount=c.previous_amount,
            change_percent=c.change_percent,
            line=category_line(c),
        )


class SpendingBreakdownOutput(_CamelModel):
    today: date
    period_start: date = Field(description="First day counted this month.")
    previous_start: date = Field(description="First day of the same days last month.")
    previous_end: date = Field(description="Last day of the same days last month.")
    total: int = Field(description="All expenses this month through today, whole dong.")
    previous_total: int = Field(description="All expenses in the same days last month, dong.")
    categories: list[CategorySpending] = Field(description="Biggest amount first.")
    total_label: str = Field(description="Vietnamese sentence: total and change. Copy verbatim.")
    top_label: str = Field(description="Vietnamese sentence: the costliest category. Copy.")
    increase_label: str = Field(
        description="Vietnamese sentence: the category that grew most, with %. Copy verbatim."
    )
    new_categories_label: str | None = Field(
        description="Vietnamese sentence: categories with no spending last month, or null."
    )

    @classmethod
    def from_breakdown(cls, today: date, b: Breakdown) -> Self:
        return cls(
            today=today,
            period_start=b.current.start,
            previous_start=b.previous.start,
            previous_end=b.previous.end,
            total=b.total,
            previous_total=b.previous_total,
            categories=[CategorySpending.from_change(c) for c in b.categories],
            total_label=total_label(b),
            top_label=top_label(b),
            increase_label=increase_label(b),
            new_categories_label=new_categories_label(b),
        )


class SpendingBreakdownTool:
    name: str = "spending_breakdown"
    version: str = "1.0.0"
    description: str = (
        "Show where the user's money went this month, by category, compared with the same "
        "days of last month. Call it for questions like: tiêu vào đâu, nhóm nào tốn nhất, "
        "khoản nào tăng, so với tháng trước, ăn uống/mua sắm tháng này bao nhiêu. "
        "Do NOT call it for: balance, enough money until payday or when money runs out "
        "(use runway); fixed monthly bills or what is due/overdue (use recurring_expenses); "
        "giving up a habit to save (use savings_challenge). Takes no arguments. Amounts are whole "
        "dong (VND) and include fixed bills. Every number, total and percentage is already "
        "computed: copy totalLabel, topLabel, increaseLabel, newCategoriesLabel or a "
        "category's line word for word, pick only what the question needs, and change "
        "nothing except adding ** around an amount. Never compute a sum or a percentage."
    )
    input_model: type[SpendingBreakdownInput] = SpendingBreakdownInput
    output_model: type[SpendingBreakdownOutput] = SpendingBreakdownOutput
    risk: Risk = "read"

    async def run(self, ctx: ToolContext, data: SpendingBreakdownInput) -> SpendingBreakdownOutput:
        return SpendingBreakdownOutput.from_breakdown(ctx.today, await load_breakdown(ctx))


TOOL = SpendingBreakdownTool()

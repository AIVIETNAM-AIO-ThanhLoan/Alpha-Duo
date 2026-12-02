from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.application.tools import Risk, ToolContext
from app.domain.models import Cycle, RecurringExpense
from app.domain.schedule import DuePayment
from app.modules.recurring_expenses.handler import Overview, load_overview

# Index matches date.weekday(): Monday = 0.
WEEKDAY_NAMES = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]


class _CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)


class RecurringExpensesInput(BaseModel):
    """No arguments: the list always comes from the user's own account."""

    model_config = ConfigDict(extra="forbid")


# No record ids here: the model never needs them, and ids in its input only invite it to
# repeat them or pass them back. The app's own API keeps recurId for editing.


class MonthlyExpense(_CamelModel):
    name: str
    amount: int
    due_day: int
    category: str


class WeeklyExpense(_CamelModel):
    name: str
    amount: int
    weekday: str
    category: str


class Payment(_CamelModel):
    name: str
    due_date: date
    amount: int

    @classmethod
    def from_due(cls, p: DuePayment) -> Self:
        return cls(name=p.name, due_date=p.due_date, amount=p.amount)


class RecurringExpensesOutput(_CamelModel):
    today: date
    monthly: list[MonthlyExpense]
    weekly: list[WeeklyExpense]
    monthly_total: int
    once: list[Payment] = Field(
        description="One-off payments due today or later, on dueDate; amounts in whole dong."
    )
    upcoming: list[Payment]
    upcoming_total: int
    overdue: list[Payment]


def _monthly(e: RecurringExpense) -> MonthlyExpense:
    assert e.due_day is not None  # RecurringExpense validates monthly due_day
    return MonthlyExpense(name=e.name, amount=e.amount, due_day=e.due_day, category=e.category)


def _weekly(e: RecurringExpense) -> WeeklyExpense:
    assert e.due_weekday is not None  # RecurringExpense validates weekly due_weekday
    return WeeklyExpense(
        name=e.name,
        amount=e.amount,
        weekday=WEEKDAY_NAMES[e.due_weekday],
        category=e.category,
    )


def _output(today: date, o: Overview) -> RecurringExpensesOutput:
    return RecurringExpensesOutput(
        today=today,
        monthly=[_monthly(e) for e in o.active if e.cycle is Cycle.MONTHLY],
        weekly=[_weekly(e) for e in o.active if e.cycle is Cycle.WEEKLY],
        monthly_total=o.monthly_total,
        once=[
            Payment(name=e.name, due_date=e.due_date, amount=e.amount)
            for e in o.active
            if e.cycle is Cycle.ONCE and e.due_date and e.due_date >= today
        ],
        upcoming=[Payment.from_due(p) for p in o.upcoming],
        upcoming_total=sum(p.amount for p in o.upcoming),
        overdue=[Payment.from_due(p) for p in o.overdue],
    )


class RecurringExpensesTool:
    name: str = "recurring_expenses"
    version: str = "1.1.0"
    description: str = (
        "List the user's fixed recurring expenses and what is due. Call it for questions "
        "about fixed or monthly bills, what must be paid this week or tomorrow, when a bill "
        "is due, the biggest fixed expense, the monthly fixed total, or forgotten/overdue "
        "payments. Takes no arguments. Amounts are whole dong (VND). monthlyTotal sums "
        "monthly expenses only; weekly expenses are listed separately and must not be "
        "converted. once lists one-off payments, not part of monthlyTotal. "
        "upcoming covers the next 7 days starting tomorrow, with upcomingTotal. "
        "overdue lists unpaid payments whose due date has passed. Use today to tell which "
        "dueDate is tomorrow. This tool cannot add, edit or pay anything."
    )
    input_model: type[RecurringExpensesInput] = RecurringExpensesInput
    output_model: type[RecurringExpensesOutput] = RecurringExpensesOutput
    risk: Risk = "read"

    async def run(self, ctx: ToolContext, data: RecurringExpensesInput) -> RecurringExpensesOutput:
        return _output(ctx.today, await load_overview(ctx))


TOOL = RecurringExpensesTool()

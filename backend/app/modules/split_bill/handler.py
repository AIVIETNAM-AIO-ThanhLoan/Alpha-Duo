from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.application.tools import ReminderSuggestion, ToolError
from app.domain.models import ExpenseKind
from app.domain.recurring import InvalidDueDateError, check_due_date

Payer = Literal["me", "someone_else"]
DEFAULT_LABEL = "chia tiền nhóm"


@dataclass(frozen=True, slots=True)
class Split:
    total: int
    people: int
    payer: Payer
    label: str
    settle_on: date

    @property
    def share(self) -> int:
        """Each person's part, rounded down; the payer absorbs the remainder."""
        return self.total // self.people

    @property
    def remainder(self) -> int:
        return self.total - self.share * self.people

    @property
    def others(self) -> int:
        return self.people - 1

    @property
    def to_collect(self) -> int:
        """What the user gets back when they paid; 0 when someone else paid."""
        return self.share * self.others if self.payer == "me" else 0

    @property
    def to_pay(self) -> int:
        """What the user owes when someone else paid; 0 when they paid themselves."""
        return self.share if self.payer == "someone_else" else 0

    def suggestion(self) -> ReminderSuggestion:
        if self.payer == "me":
            name, amount, kind = f"Đòi tiền {self.label}", self.to_collect, ExpenseKind.COLLECT
        else:
            name, amount, kind = f"Trả tiền {self.label}", self.to_pay, ExpenseKind.PAY
        return ReminderSuggestion(name, amount, self.settle_on, kind)


def make_split(
    total: int, people: int, payer: Payer, label: str | None, settle_on: date | None, today: date
) -> Split:
    """Raises ToolError for a date the reminder API would refuse, so the AI can fix it."""
    when = settle_on or today + timedelta(days=1)
    try:
        check_due_date(when, today)
    except InvalidDueDateError as exc:
        raise ToolError("settleOn must be today or later (and within 5 years)") from exc
    if total < people:
        raise ToolError("total is smaller than the number of people")
    return Split(total, people, payer, (label or "").strip() or DEFAULT_LABEL, when)

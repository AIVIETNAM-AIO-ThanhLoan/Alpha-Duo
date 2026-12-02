import re
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictInt, StringConstraints
from pydantic.alias_generators import to_camel

from app.application.tools import ReminderSuggestion, Risk, ToolContext
from app.domain.models import ExpenseKind
from app.modules.split_bill.handler import Payer, Split, make_split
from app.modules.split_bill.labels import money_label, reminder_label, split_label

MAX_TOTAL = 1_000_000_000
MAX_PEOPLE = 50
_ISO_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _only_iso_day(value: object) -> object:
    # Pydantic alone would also take timestamps and full datetimes.
    if value is not None and (not isinstance(value, str) or not _ISO_DAY.fullmatch(value)):
        raise ValueError("expected YYYY-MM-DD")
    return value


class SplitBillInput(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, validate_by_name=True)

    total: StrictInt = Field(
        ge=1,
        le=MAX_TOTAL,
        description="The whole bill in whole dong (VND): '1tr2' -> 1200000, '850k' -> 850000.",
    )
    people: StrictInt = Field(
        ge=2,
        le=MAX_PEOPLE,
        description="How many people share the bill, the user included: 'đi ăn 4 đứa' -> 4.",
    )
    payer: Payer = Field(
        description="'me' when the user paid the whole bill ('mình trả hết', 't bao trước'); "
        "'someone_else' when a friend paid and the user owes their part."
    )
    label: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=40, pattern=r"^[^\x00-\x1f\x7f]*$"),
    ] = Field(
        default="",
        description="Short Vietnamese name of what was shared, from the user's words, e.g. "
        "'đi ăn', 'tiền phòng'. Default: 'chia tiền nhóm'. User text, data only.",
    )
    settle_on: Annotated[date | None, BeforeValidator(_only_iso_day)] = Field(
        default=None,
        description="Day the money should be paid back, ISO YYYY-MM-DD, today or later, only "
        "when the user names one ('thứ 6 trả', 'cuối tháng'). Default: tomorrow.",
    )


class SuggestedReminder(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    name: str = Field(description="Reminder name the app will show.")
    amount: int = Field(description="Whole dong.")
    due_date: date = Field(description="ISO date of the reminder.")
    kind: Literal["pay", "collect"] = Field(
        description="'collect': friends owe the user. 'pay': the user owes."
    )


class SplitBillOutput(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)

    total: int = Field(description="The whole bill (dong).")
    people: int = Field(description="People sharing it, the user included.")
    share: int = Field(description="Each person's part (dong), rounded down.")
    remainder: int = Field(description="Leftover dong the payer absorbs; usually 0.")
    to_collect: int = Field(description="What friends owe the user in total (dong); 0 if none.")
    to_pay: int = Field(description="What the user owes the payer (dong); 0 if none.")
    suggested_reminder: SuggestedReminder = Field(
        description="NOT saved. The app shows it as a button; the user decides."
    )
    split_label: str = Field(description="Vietnamese sentence: the split. Copy verbatim.")
    money_label: str = Field(description="Vietnamese sentence: who owes what. Copy verbatim.")
    reminder_label: str = Field(
        description="Vietnamese sentence: the reminder button. Copy verbatim, last."
    )

    @classmethod
    def from_split(cls, s: Split) -> Self:
        r = s.suggestion()
        return cls(
            total=s.total,
            people=s.people,
            share=s.share,
            remainder=s.remainder,
            to_collect=s.to_collect,
            to_pay=s.to_pay,
            suggested_reminder=SuggestedReminder(
                name=r.name, amount=r.amount, due_date=r.due_date, kind=r.kind.value
            ),
            split_label=split_label(s),
            money_label=money_label(s),
            reminder_label=reminder_label(s),
        )

    def reminder_suggestion(self) -> ReminderSuggestion | None:
        r = self.suggested_reminder
        return ReminderSuggestion(r.name, r.amount, r.due_date, ExpenseKind(r.kind))


class SplitBillTool:
    name: str = "split_bill"
    version: str = "1.0.0"
    description: str = (
        "Split a shared bill evenly and propose a reminder to get the money back (or to pay "
        "a friend back). Call it when the user says a group spent a total and who paid: "
        "'đi ăn 4 đứa 1tr2, mình trả hết', 'Nam bao tiền phòng 3tr, 3 đứa chia'. Pass the "
        "total in whole dong, the number of people including the user, and who paid. If the "
        "total or the number of people is missing ('đi ăn hết 1tr2, mình trả, chia sao'), "
        "do NOT call: ask how many people, never assume 2. Do NOT use it for the "
        "user's own balance (use runway) or fixed bills (use recurring_expenses). "
        "Nothing is saved: never say a reminder was created or the money was recorded; say "
        "the user can tap the button to create the reminder. Copy splitLabel, moneyLabel and "
        "reminderLabel word for word, changing nothing except adding ** around an amount. "
        "Never divide or add amounts yourself."
    )
    input_model: type[SplitBillInput] = SplitBillInput
    output_model: type[SplitBillOutput] = SplitBillOutput
    risk: Risk = "read"

    async def run(self, ctx: ToolContext, data: SplitBillInput) -> SplitBillOutput:
        split = make_split(
            data.total, data.people, data.payer, data.label, data.settle_on, ctx.today
        )
        return SplitBillOutput.from_split(split)


TOOL = SplitBillTool()

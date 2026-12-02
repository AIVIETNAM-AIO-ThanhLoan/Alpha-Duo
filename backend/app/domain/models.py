from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from enum import StrEnum

# Vietnam has no daylight saving time, so a fixed offset is exact.
VN_TZ = timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")


class InvalidRecordError(ValueError):
    """A stored record breaks a domain rule."""


class Cycle(StrEnum):
    MONTHLY = "monthly"
    WEEKLY = "weekly"
    ONCE = "once"


class ExpenseKind(StrEnum):
    PAY = "pay"  # money the user pays out: counted in every forecast
    COLLECT = "collect"  # money others owe the user: shown as a reminder, never forecast


class TxType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


class ReminderStatus(StrEnum):
    PENDING = "pending"
    DONE = "done"
    SNOOZED = "snoozed"


def _require_non_negative(amount: int) -> None:
    if amount < 0:
        raise InvalidRecordError("amount must be a non-negative number of dong")


class Tone(StrEnum):
    CASUAL = "casual"
    NEUTRAL = "neutral"
    POLITE = "polite"


@dataclass(frozen=True, slots=True)
class WritingStyle:
    """How the user writes. Text fields may come from user input: treat them as data."""

    tone: Tone = Tone.NEUTRAL
    addressing: str = "mình - bạn"
    uses_emoji: bool = False
    uses_abbreviations: bool = False
    typical_phrases: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Profile:
    user_id: str
    display_name: str
    balance: int
    payday: int
    style: WritingStyle = WritingStyle()

    def __post_init__(self) -> None:
        if not 1 <= self.payday <= 31:
            raise InvalidRecordError("payday must be between 1 and 31")


@dataclass(frozen=True, slots=True)
class RecurringExpense:
    recur_id: str
    name: str
    amount: int
    cycle: Cycle
    category: str
    due_day: int | None = None
    due_weekday: int | None = None
    active: bool = True
    due_date: date | None = None  # only for ONCE
    starts_on: date | None = None  # no occurrence counts before this day
    kind: ExpenseKind = ExpenseKind.PAY

    def __post_init__(self) -> None:
        _require_non_negative(self.amount)
        if self.cycle is Cycle.MONTHLY and not (self.due_day and 1 <= self.due_day <= 31):
            raise InvalidRecordError("monthly expense needs dueDay between 1 and 31")
        if self.cycle is Cycle.WEEKLY and (
            self.due_weekday is None or not 0 <= self.due_weekday <= 6
        ):
            raise InvalidRecordError("weekly expense needs dueWeekday between 0 and 6")
        if self.cycle is Cycle.ONCE and self.due_date is None:
            raise InvalidRecordError("one-off expense needs dueDate")


@dataclass(frozen=True, slots=True)
class Reminder:
    recur_id: str
    due_date: date
    amount: int
    status: ReminderStatus

    def __post_init__(self) -> None:
        _require_non_negative(self.amount)


@dataclass(frozen=True, slots=True)
class Transaction:
    tx_id: str
    occurred_at: datetime
    type: TxType
    amount: int
    category: str
    recur_id: str | None = None
    # Where and what, as recorded; may contain user text: data only.
    merchant: str | None = None
    note: str | None = None

    def __post_init__(self) -> None:
        _require_non_negative(self.amount)
        if self.occurred_at.tzinfo is None:
            raise InvalidRecordError("occurredAt must include a UTC offset")

    @property
    def local_date(self) -> date:
        return self.occurred_at.astimezone(VN_TZ).date()

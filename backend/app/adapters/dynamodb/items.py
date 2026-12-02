"""Convert ViBan items (docs/data-model.md) into domain objects.

boto3 returns numbers as Decimal; seed JSON has plain ints. Both are accepted.
"""

from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal

from app.domain.challenge import Challenge, ChallengeDay, ChallengeStatus, DayResult
from app.domain.models import (
    Cycle,
    ExpenseKind,
    InvalidRecordError,
    Profile,
    RecurringExpense,
    Reminder,
    ReminderStatus,
    Tone,
    Transaction,
    TxType,
    WritingStyle,
)

Item = Mapping[str, object]


def _int(item: Item, key: str) -> int:
    value = item[key]
    if isinstance(value, bool) or not isinstance(value, int | Decimal):
        raise InvalidRecordError(f"{key} must be a number")
    if isinstance(value, Decimal) and value != value.to_integral_value():
        raise InvalidRecordError(f"{key} must be a whole number")
    return int(value)


def _optional_int(item: Item, key: str) -> int | None:
    return _int(item, key) if key in item else None


def _str(item: Item, key: str) -> str:
    value = item[key]
    if not isinstance(value, str):
        raise InvalidRecordError(f"{key} must be a string")
    return value


def _optional_str(item: Item, key: str) -> str | None:
    return _str(item, key) if key in item else None


def _optional_date(item: Item, key: str) -> date | None:
    return date.fromisoformat(_str(item, key)) if key in item else None


def _bool(item: Item, key: str) -> bool:
    value = item.get(key, False)
    if not isinstance(value, bool):
        raise InvalidRecordError(f"{key} must be a boolean")
    return value


def _phrases(item: Item) -> tuple[str, ...]:
    value = item.get("typicalPhrases", [])
    if not isinstance(value, list) or not all(isinstance(p, str) for p in value):
        raise InvalidRecordError("typicalPhrases must be a list of strings")
    return tuple(value)


def _style(item: Item) -> WritingStyle:
    raw = item.get("writingStyle")
    if raw is None:
        return WritingStyle()
    if not isinstance(raw, Mapping):
        raise InvalidRecordError("writingStyle must be a map")
    return WritingStyle(
        tone=Tone(_str(raw, "tone")),
        addressing=_str(raw, "addressing"),
        uses_emoji=_bool(raw, "usesEmoji"),
        uses_abbreviations=_bool(raw, "usesAbbreviations"),
        typical_phrases=_phrases(raw),
    )


def profile_from_item(user_id: str, item: Item) -> Profile:
    return Profile(
        user_id=user_id,
        display_name=_str(item, "displayName"),
        balance=_int(item, "balance"),
        payday=_int(item, "payday"),
        style=_style(item),
    )


def recurring_from_item(item: Item) -> RecurringExpense:
    return RecurringExpense(
        recur_id=_str(item, "recurId"),
        name=_str(item, "name"),
        amount=_int(item, "amount"),
        cycle=Cycle(_str(item, "cycle")),
        category=_str(item, "category"),
        due_day=_optional_int(item, "dueDay"),
        due_weekday=_optional_int(item, "dueWeekday"),
        active=item.get("active", True) is True,
        due_date=_optional_date(item, "dueDate"),
        starts_on=_optional_date(item, "startsOn"),
        # Optional attribute: records written before it existed are things to pay.
        kind=ExpenseKind(_optional_str(item, "kind") or ExpenseKind.PAY),
    )


def schedule_attributes(e: RecurringExpense) -> dict[str, str | int]:
    """The attributes that say when an expense is due; unset ones are left out."""
    values: dict[str, str | int | None] = {
        "dueDay": e.due_day,
        "dueWeekday": e.due_weekday,
        "dueDate": e.due_date.isoformat() if e.due_date else None,
        "startsOn": e.starts_on.isoformat() if e.starts_on else None,
    }
    return {k: v for k, v in values.items() if v is not None}


def reminder_from_item(item: Item) -> Reminder:
    return Reminder(
        recur_id=_str(item, "recurId"),
        due_date=date.fromisoformat(_str(item, "dueDate")),
        amount=_int(item, "amount"),
        status=ReminderStatus(_str(item, "status")),
    )


def transaction_from_item(item: Item) -> Transaction:
    return Transaction(
        tx_id=_str(item, "txId"),
        occurred_at=datetime.fromisoformat(_str(item, "occurredAt")),
        type=TxType(_str(item, "type")),
        amount=_int(item, "amount"),
        category=_str(item, "category"),
        recur_id=_optional_str(item, "recurId"),
        merchant=_optional_str(item, "merchant"),
        note=_optional_str(item, "note"),
    )


def challenge_from_item(item: Item) -> Challenge:
    return Challenge(
        challenge_id=_str(item, "challengeId"),
        title=_str(item, "title"),
        keyword=_str(item, "keyword"),
        daily_amount=_int(item, "dailyAmount"),
        target_days=_optional_int(item, "targetDays"),
        start_date=date.fromisoformat(_str(item, "startDate")),
        status=ChallengeStatus(_str(item, "status")),
        rescues_left=_int(item, "rescuesLeft"),
        created_at=datetime.fromisoformat(_str(item, "createdAt")),
    )


def challenge_day_from_item(item: Item) -> ChallengeDay:
    return ChallengeDay(date.fromisoformat(_str(item, "day")), DayResult(_str(item, "result")))

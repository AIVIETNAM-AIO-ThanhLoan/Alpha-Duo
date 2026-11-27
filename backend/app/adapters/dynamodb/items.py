"""Convert ViBan items (docs/data-model.md) into domain objects.

boto3 returns numbers as Decimal; seed JSON has plain ints. Both are accepted.
"""

from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal

from app.domain.models import (
    Cycle,
    InvalidRecordError,
    Profile,
    RecurringExpense,
    Reminder,
    ReminderStatus,
    Transaction,
    TxType,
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


def profile_from_item(user_id: str, item: Item) -> Profile:
    return Profile(
        user_id=user_id,
        display_name=_str(item, "displayName"),
        balance=_int(item, "balance"),
        payday=_int(item, "payday"),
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
    )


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
    )

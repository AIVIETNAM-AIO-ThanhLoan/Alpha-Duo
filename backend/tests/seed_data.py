"""Load the shared sample data (scripts/seed-data.json) as domain objects for tests."""

import json
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

from app.adapters.dynamodb.items import (
    profile_from_item,
    recurring_from_item,
    reminder_from_item,
    transaction_from_item,
)
from app.domain.models import Profile, RecurringExpense, Reminder, Transaction

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"


@dataclass(frozen=True)
class SeedUser:
    profile: Profile
    expenses: list[RecurringExpense]
    reminders: list[Reminder]
    transactions: list[Transaction]


@cache
def _items() -> list[dict[str, object]]:
    items: list[dict[str, object]] = json.loads(
        (SCRIPTS_DIR / "seed-data.json").read_text(encoding="utf-8")
    )
    return items


# Any: the expectations file is free-form JSON that tests index into directly.
@cache
def expectations() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(
        (SCRIPTS_DIR / "seed-expectations.json").read_text(encoding="utf-8")
    )
    return data


def seed_today() -> date:
    return date.fromisoformat(expectations()["today"])


def seed_user(user_id: str) -> SeedUser:
    mine = [i for i in _items() if i["PK"] == f"USER#{user_id}"]

    def of(entity: str) -> list[dict[str, object]]:
        return [i for i in mine if i["entityType"] == entity]

    return SeedUser(
        profile=profile_from_item(user_id, of("PROFILE")[0]),
        expenses=[recurring_from_item(i) for i in of("RECUR")],
        reminders=[reminder_from_item(i) for i in of("REMIND")],
        transactions=[transaction_from_item(i) for i in of("TX")],
    )
